"""Allowlisted CLI integration and bounded in-process jobs."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
from threading import Lock
from time import monotonic

from git_workspace import token
from release_source import IDENTIFIER, Registry, ReleaseError
from release_zip import RUN_ID


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# Discard credential-bearing fields and mask known token forms in retained text.
SENSITIVE = re.compile(r"(?:^|_)(?:token|password|secret|authorization|credential|api_key|csrf)(?:$|_)", re.I)
TOKEN = re.compile(
    r"(?i)(?:gh[pousr]_[a-z0-9_]+|github_pat_[a-z0-9_]+|mrp_[a-z0-9_]+|"
    r"(?:bearer[ \t]+|(?:[\w-]*(?:token|password|secret|api[_-]?key))[ \t]*[:=][ \t]*)[^\s,;]+|"
    r"https?://[^/\s]+:[^@/\s]+@[^/\s]+|https?://[^\s]+/api/webhooks/[^\s]+|"
    r"\b[\w-]{20,}\.[\w-]{5,}\.[\w-]{20,}\b)"
)


def scrub(value, secrets_to_hide=()):
    if isinstance(value, dict):
        return {k: scrub(v, secrets_to_hide) for k, v in value.items()
                if not SENSITIVE.search(re.sub(r"(?<=[a-z])([A-Z])", lambda m: "_" + m[0], k).replace("-", "_"))}
    if isinstance(value, list):
        return [scrub(v, secrets_to_hide) for v in value]
    if isinstance(value, str):
        for secret in secrets_to_hide:
            value = value.replace(secret, "[redacted]")
        return TOKEN.sub("[redacted]", value)
    return value


class Cli:
    def __init__(self, portal):
        self.portal = portal
        self.hidden = tuple(sorted({value for name, value in os.environ.items()
                                    if SENSITIVE.search(name) and len(value) >= 8}, key=len, reverse=True))

    def run(self, args):
        try:
            result = subprocess.run([sys.executable, "-B", str(self.portal / "tools/ketket.py"), *args, "--json"],
                                    cwd=self.portal, capture_output=True, timeout=180, stdin=subprocess.DEVNULL,
                                    env=os.environ | {"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"})
        except subprocess.TimeoutExpired:
            return failure("cli_timeout", "The command timed out. Inspect Manager state before retrying.", status=124)
        except OSError:
            return failure("cli_unavailable", "The local CLI could not start.")
        try:
            data = json.loads(result.stdout)
        except (UnicodeError, ValueError):
            return failure("cli_invalid_json", "The CLI did not return usable JSON.", status=result.returncode or 1)
        if not isinstance(data, dict) or type(data.get("ok")) is not bool:
            return failure("cli_invalid_json", "The CLI did not return the expected envelope.", status=result.returncode or 1)
        return data | {"exit_code": result.returncode}

    def public(self, data):
        return scrub(data, self.hidden)


def failure(code, message, *, status=1):
    return {"ok": False, "exit_code": status, "error": {"code": code, "message": message}}


def operation(registry, name, params):
    """Map a closed JSON contract to argv. No paths, flags or refs come from HTTP."""
    from project_local import local_project

    if not isinstance(name, str) or not isinstance(params, dict):
        raise ApiError(400, "invalid_parameters", "Select an operation and object parameters.")
    if name == "git.refresh" and not params:
        return ("git", "status", "--all"), False
    if name == "release.status" and set(params) == {"run_id"}:
        run_id = params["run_id"]
        if isinstance(run_id, str) and len(run_id) <= 160 and RUN_ID.fullmatch(run_id):
            return ("status", run_id), False
    if name == "deploy.update" and params == {"all": True} and params["all"] is True:
        return ("deploy", "update", "--all"), True
    if name in {"project.validate", "project.activate", "deploy.update"} and set(params) == {"project"}:
        slug = params["project"]
        if not isinstance(slug, str) or len(slug) > 60 or not IDENTIFIER.fullmatch(slug):
            raise ApiError(400, "invalid_project", "Select a valid project slug.")
        if slug not in registry.entries:
            try:
                local_project(registry, slug, registered=name != "project.validate")
            except (OSError, ReleaseError):
                raise ApiError(404, "unknown_project", "The selected project is unavailable.") from None
        prefix, command = name.split(".")
        return (prefix, command, slug), command != "validate"
    raise ApiError(400, "unsupported_operation", "This operation or parameter set is unavailable in Studio.")


class Jobs:
    def __init__(self, cli, announce=print):
        self.cli, self.announce = cli, announce
        self.items, self.approvals = OrderedDict(), {}
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.lock = Lock()
        self.remote = None
        self.changed = lambda: None

    def submit(self, owner, operation_name, task):
        with self.lock:
            if sum(item["state"] in ("queued", "running") for item in self.items.values()) >= 8:
                raise ApiError(429, "queue_full", "Wait for a running operation to finish.")
            if len(self.items) >= 48:
                finished = next(k for k, v in self.items.items() if v["state"] not in ("queued", "running"))
                self.items.pop(finished)
            job_id = secrets.token_hex(16)
            item = {"id": job_id, "owner": owner, "operation": operation_name, "state": "queued", "at": now()}
            self.items[job_id] = item
        self.pool.submit(self.work, item, task)
        return {"id": job_id, "state": "queued"}

    def work(self, item, task):
        with self.lock:
            item["state"] = "running"
        try:
            data, state = task()
        except Exception:
            data, state = failure("operation_failed", "Inspect local Manager state before retrying."), "failed"
        with self.lock:
            item.update(state=state, output=self.cli.public(data))

    def get(self, owner, job_id):
        with self.lock:
            item = self.items.get(job_id)
            if not item or item["owner"] != owner:
                raise ApiError(404, "unknown_job", "This session does not own that job.")
            return {k: v for k, v in item.items() if k != "owner"}

    def activity(self):
        with self.lock:
            return [{k: v[k] for k in ("operation", "state", "at")} for v in reversed(self.items.values())][:10]

    def start(self, owner, name, args, mutation):
        def task():
            if not mutation:
                data = self.cli.run(args)
                if name == "git.refresh":
                    rows = data.get("result", {}).get("rows", [])
                    if rows:
                        self.remote = self.cli.public({"at": now(), "rows": rows})
                    data = {k: v for k, v in data.items() if k != "result"}
                    data["result"] = {"repositories": len(rows)}
                elif name == "release.status" and "result" in data:
                    from studio.inventory import release_summary
                    data["result"] = release_summary(data["result"])
                return data, outcome(data)
            data = self.cli.run((*args, "--dry-run"))
            result = data.get("result", {})
            digest = result.get("authorization")
            if outcome(data) != "completed" or not isinstance(digest, str):
                return data, "failed" if not data.get("ok") else "blocked"
            revision = token(result)
            review = secrets.token_hex(16)
            code = secrets.token_hex(6)
            expires = monotonic() + 300
            with self.lock:
                self.approvals = {k: v for k, v in self.approvals.items() if v[-1] > monotonic()}
                if len(self.approvals) >= 24:
                    return failure("review_limit", "Wait for an outstanding approval to expire."), "blocked"
                self.approvals[review] = (owner, name, args, digest, revision, code, expires)
            self.announce(f"Studio review {review[:8]} ({name}) confirmation code: {code}")
            return data | {"review": review, "review_reference": review[:8], "expires_in": 300}, "awaiting_approval"

        return self.submit(owner, name, task)

    def confirm(self, owner, review, code):
        with self.lock:
            record = self.approvals.get(review)
            if not record or record[0] != owner or record[-1] <= monotonic():
                raise ApiError(409, "approval_expired", "Open a new preview for this operation.")
            if not hmac.compare_digest(code, record[-2]):
                self.approvals.pop(review)
                raise ApiError(403, "confirmation_invalid", "The terminal code was rejected. Open a new preview.")
            self.approvals.pop(review)
        _, name, args, digest, revision, _, _ = record

        def task():
            current = self.cli.run((*args, "--dry-run"))
            result = current.get("result", {})
            if not current.get("ok") or result.get("authorization") != digest or token(result) != revision:
                return failure("approval_scope_changed", "The Manager scope changed. Review a fresh preview."), "blocked"
            try:
                data = self.cli.run((*args, "--apply", "--authorize", digest))
            finally:
                self.changed()
            return data, "uncertain" if data.get("exit_code") == 124 else outcome(data)

        return self.submit(owner, name, task)


def outcome(data):
    result = data.get("result", {})
    status = result.get("status")
    if status in ("blocked", "unknown", "uncertain", "awaiting_moderation", "pending_moderation", "pending_review", "partial", "failed"):
        return status
    if not data.get("ok") or data.get("exit_code"):
        return "failed"
    return "completed"
