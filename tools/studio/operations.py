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
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from git_workspace import token
from release_source import ReleaseError
from release_zip import Runs, file_digest
from studio.commands import operation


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
                                    cwd=self.portal, capture_output=True, timeout=660 if args[0] == "runtime" else 180, stdin=subprocess.DEVNULL,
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
        from publish_platforms import local_credentials

        try:
            local = tuple(local_credentials(self.portal).values())
        except ReleaseError:
            local = ()
        return scrub(data, self.hidden + local)


def failure(code, message, *, status=1):
    return {"ok": False, "exit_code": status, "error": {"code": code, "message": message}}


class Jobs:
    def __init__(self, cli, announce=print):
        self.cli, self.announce = cli, announce
        self.items, self.approvals = OrderedDict(), {}
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.lock = Lock()
        self.stopping = False
        self.remote = None
        self.connections = {}
        self.changed = lambda: None

    def submit(self, owner, operation_name, task, fingerprint=None):
        with self.lock:
            if self.stopping:
                raise ApiError(409, "studio_stopping", "Wait for Studio to reopen before starting an operation.")
            for item in self.items.values():
                review = self.approvals.get(item.get("output", {}).get("review"))
                pending = item["state"] in ("queued", "running") or (
                    item["state"] == "awaiting_approval" and review and review[-1] > monotonic())
                if fingerprint and pending and item["owner"] == owner and item["fingerprint"] == fingerprint:
                    return {"id": item["id"], "state": item["state"], "reused": True}
            if sum(item["state"] in ("queued", "running") for item in self.items.values()) >= 8:
                raise ApiError(429, "queue_full", "Wait for a running operation to finish.")
            if len(self.items) >= 48:
                finished = next(k for k, v in self.items.items() if v["state"] not in ("queued", "running"))
                self.items.pop(finished)
            job_id = secrets.token_hex(16)
            item = {"id": job_id, "owner": owner, "operation": operation_name, "state": "queued", "at": now(),
                    "fingerprint": fingerprint}
            self.items[job_id] = item
        self.pool.submit(self.work, item, task)
        return {"id": job_id, "state": "queued"}

    def work(self, item, task):
        with self.lock:
            item["state"] = "running"
        try:
            data, state = task()
        except ReleaseError as exc:
            data, state = failure(exc.code, str(exc)), "blocked"
        except Exception:
            data, state = failure("operation_failed", "Inspect local Manager state before retrying."), "failed"
        with self.lock:
            item.update(state=state, output=self.cli.public(data))

    def get(self, owner, job_id):
        with self.lock:
            item = self.items.get(job_id)
            if not item or item["owner"] != owner:
                raise ApiError(404, "unknown_job", "This session does not own that job.")
            return {k: v for k, v in item.items() if k not in ("owner", "fingerprint")}

    def activity(self, owner=None):
        with self.lock:
            keys = ("id", "operation", "state", "at", "output") if owner else ("operation", "state", "at")
            return [{k: v[k] for k in keys if k in v} for v in reversed(self.items.values())
                    if not owner or v["owner"] == owner][:20]

    def call(self, args, payload=""):
        if "{input}" not in args:
            return self.cli.run(args)
        with TemporaryDirectory(prefix="ketket-studio-") as directory:
            file = Path(directory) / "input.txt"
            file.write_bytes(payload.encode("utf-8"))
            raw = self.cli.run(tuple(str(file) if part == "{input}" else part for part in args))
            return redact_path(raw, str(file))

    def run_scope(self, run_id):
        from release_flow import artifact_path
        from studio.inventory import release_summary

        runs = Runs(self.cli.portal)
        run = runs.load(run_id)
        artifacts = []
        for item in run.get("artifacts", []):
            path = artifact_path(runs, run, item["name"])
            actual = file_digest(path) if path.is_file() else None
            artifacts.append({"artifact": item["name"], "sha256": item["sha256"],
                              "local_sha256": actual, "runtime": item.get("runtime_status")})
        flow = run.get("orchestration", {})
        return {"run_id": run_id, "project": run["project_slug"], "version": run["product_version"],
                "commit": flow.get("pinned_commit") or run["source_commit"], "tag": "v" + run["product_version"],
                "targets": flow.get("required", run.get("configured_targets")), "artifacts": artifacts,
                "record": release_summary(run), "record_sha256": token(run)}

    def inspect_command(self, name, command):
        bound = self.run_scope(command.run_id) if command.run_id else None
        data = self.call(command.preview, command.input_data)
        if bound:
            data = data | {"scope": bound}
        if bound and not bound.get("record", {}).get("stages"):
            if name == "release.resume":
                return data | failure("legacy_run_no_local_resume", "Use publication resume for this legacy run.")
            if name == "release.publish" and "--announce" in command.apply:
                return data | failure("legacy_discord_unavailable", "Discord requires an orchestrated release run.")
        if name == "release.publish" and data.get("ok"):
            result = data.get("result", {})
            if not any(row.get("may_write") or row.get("publication_status") in
                       ("verified", "pending_moderation", "uploaded", "unknown")
                       for row in result.get("rows", [])):
                return data | failure("publication_blocked", "Review the publication preflight blockers.")
            if any(a["sha256"] and a["local_sha256"] != a["sha256"] for a in bound["artifacts"]):
                return data | failure("artifact_scope_changed", "The local artifact does not match the tracked SHA-256.")
        return data

    def start(self, owner, name, command):
        def task():
            data = self.inspect_command(name, command)
            if not command.mutation:
                if name == "git.refresh":
                    rows = data.get("result", {}).get("rows", [])
                    if rows:
                        self.remote = self.cli.public({"at": now(), "rows": rows})
                    data = data | {"result": {"repositories": len(rows)}}
                elif name == "release.status" and "result" in data:
                    from studio.inventory import release_summary
                    data["result"] = release_summary(data["result"])
                elif name == "settings.check" and data.get("result"):
                    self.connections[data["result"]["service"]] = data["result"] | {"at": now()}
                return data, outcome(data)
            result = data.get("result", {})
            digest = result.get("authorization")
            # The only exception is an existing run whose recoverable blockers are
            # an expected part of the state shown before a local resume.
            if (name in ("release.resume", "release.verify") and result.get("run_id")
                    and data.get("error", {}).get("code") != "legacy_run_no_local_resume"):
                data = {k: v for k, v in data.items() if k != "error"} | {"ok": True, "exit_code": 0}
            allows_partial = name == "git.sync" and any(r.get("status") == "would_fast_forward"
                                                         for r in result.get("rows", []))
            if (outcome(data) != "completed" and not allows_partial
                    or command.authority == "digest" and not isinstance(digest, str)):
                return data, "blocked"
            revision = token(review_scope(data))
            review = secrets.token_hex(16)
            expires = monotonic() + 300
            with self.lock:
                self.approvals = {k: v for k, v in self.approvals.items() if v[-1] > monotonic()}
                if len(self.approvals) >= 24:
                    return failure("review_limit", "Wait for an outstanding approval to expire."), "blocked"
                self.approvals[review] = (owner, name, command, digest, revision, expires)
            return data | {"review": review, "review_reference": review[:8], "expires_in": 300,
                           "confirmation_phrase": command.phrase}, "awaiting_approval"

        return self.submit(owner, name, task, token([name, command.__dict__]))

    def confirm(self, owner, review, code):
        with self.lock:
            record = self.approvals.get(review)
            if not record or record[0] != owner or record[-1] <= monotonic():
                raise ApiError(409, "approval_expired", "Open a new preview for this operation.")
            if not hmac.compare_digest(code.encode(), record[2].phrase.encode()):
                raise ApiError(403, "confirmation_invalid", "Enter the displayed confirmation phrase.")
            self.approvals.pop(review)
        _, name, command, digest, revision, _ = record

        def task():
            current = self.inspect_command(name, command)
            if token(review_scope(current)) != revision:
                return failure("approval_scope_changed", "The Manager scope changed. Review a fresh preview."), "blocked"
            args = command.apply + (("--authorize", digest) if command.authority == "digest" else ())
            plan = current.get("result", {})
            if name == "project.create" and plan.get("file_hashes"):
                args += ("--expected-scope", token(plan["file_hashes"]))
            elif name == "project.register":
                args += ("--expected-scope", token([plan["runtime_fingerprint"], plan["descriptor_fingerprint"]]))
            elif name in ("release.prepare", "release.build"):
                args += ("--expected-head", plan["source_commit"])
            run_record = (current.get("scope") or {}).get("record", {})
            if name == "release.publish" and not (run_record.get("stages") or run_record.get("publications")):
                args = ("publish", *args[1:])
            try:
                data = self.call(args, command.input_data)
            finally:
                self.changed()
            possible_uncertainty = {"github_timeout", "git_timeout", "push_unconfirmed", "merge_unconfirmed",
                                    "remote_tag_unconfirmed", "remote_repository_unconfirmed"}
            codes = {data.get("error", {}).get("code")}
            codes.update(e.get("code") for e in data.get("result", {}).get("blockers", []))
            if data.get("exit_code") == 124 or possible_uncertainty & codes:
                return data, "uncertain"
            if name == "release.publish" and isinstance(data.get("result"), dict):
                status = outcome(data)
                rows = data["result"].get("publications", {})
                states = {r.get("publication_status") for r in (rows.values() if isinstance(rows, dict) else rows)}
                if "unknown" in states:
                    return data, "uncertain"
                if "pending_moderation" in states:
                    return data, "pending_moderation"
                if "verified" in states and states != {"verified"}:
                    return data, "partial"
                return data, status
            return data, "uncertain" if data.get("exit_code") == 124 else outcome(data)

        return self.submit(owner, name, task, token([name, command.__dict__]))


def redact_path(value, path):
    if isinstance(value, dict):
        return {k: redact_path(v, path) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_path(v, path) for v in value]
    return value.replace(path, "Studio input") if isinstance(value, str) else value


def review_scope(data):
    return {"result": data.get("result", {}), "scope": data.get("scope"),
            "error": data.get("error") if "scope" not in data else None}


def outcome(data):
    result = data.get("result", {})
    status = result.get("status")
    if status in ("blocked", "unknown", "uncertain", "awaiting_moderation", "pending_moderation", "pending_review", "partial", "failed", "passed"):
        return status
    if not data.get("ok") or data.get("exit_code"):
        changed = {"merged", "github_auto_merge_enabled", "fast_forwarded", "fetched", "deployed", "adopted", "rolled_back"}
        if any(row.get("status") in changed for row in result.get("rows", [])):
            return "partial"
        return "failed"
    return "completed"
