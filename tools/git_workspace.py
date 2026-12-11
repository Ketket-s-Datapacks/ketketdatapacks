"""Local Git operations shared by the Release Manager CLI and future clients."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from release_source import GITHUB, IDENTIFIER, ReleaseError


OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
BRANCH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._/-]{0,190}")
SECRET = re.compile(
    rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{25,}|"
    rb"(?:AKIA|ASIA)[A-Z0-9]{16}|sk-(?:proj-)?[A-Za-z0-9_-]{24,}|"
    rb"[A-Za-z0-9_-]{23,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{25,})\b"
    rb"|-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"
)
SENSITIVE_ENV = ("GH_TOKEN", "GITHUB_TOKEN", "MODRINTH_TOKEN", "CURSEFORGE_API_KEY",
                 "CURSEFORGE_UPLOAD_TOKEN", "CFC_PAT", "DISCORD_TOKEN", "OPENAI_API_KEY")


def issue(code, message):
    return {"code": code, "message": message}


def token(payload):
    signed = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(signed).hexdigest()


def authorize(args, payload):
    expected = token(payload)
    if args.apply and args.authorize != expected:
        raise ReleaseError("git_authorization_required", "Use the authorization digest from the exact reviewed dry-run.")
    return expected


def branch_name(name):
    if (not isinstance(name, str) or not BRANCH.fullmatch(name) or ".." in name or "//" in name
            or name.startswith("refs/") or any(not p or p.startswith(".") or p.endswith((".", ".lock"))
                                              for p in name.split("/"))):
        raise ReleaseError("invalid_branch", "Select an explicit branch name without a ref prefix.")
    return name


def text(data):
    return data.decode("utf-8", "replace").strip() if data else None


@dataclass(frozen=True)
class Scope:
    slug: str
    repository: str
    path: Path
    local_only: bool = False


def resolve(registry, slug, *, allow_development=False):
    if slug == "portal":
        organization = registry.data.get("organization")
        if not isinstance(organization, str) or not IDENTIFIER.fullmatch(organization.lower()):
            raise ReleaseError("invalid_registry", "Set the portal organization in projects.json.")
        return Scope(slug, f"{organization}/ketketdatapacks", registry.portal)
    if allow_development and slug not in registry.entries:
        from project_local import local_project

        p = local_project(registry, slug)
    else:
        p = registry.resolve(slug)
    return Scope(slug, f"{p.organization}/{p.repository}", p.checkout, p.local_development)


class Checkout:
    def __init__(self, scope, *, validate_origin=True, network_protocols="https:ssh"):
        self.scope = scope
        self.path = scope.path
        self.network_protocols = network_protocols
        if not self.path.is_dir() or not (self.path / ".git").exists():
            raise ReleaseError("missing_checkout", "The active repository checkout is missing.")
        actual = text(self.call("rev-parse", "--show-toplevel", optional=True))
        if not actual or Path(actual).resolve() != self.path.resolve():
            raise ReleaseError("invalid_checkout", "The checkout must be the root of the registered repository.")
        if validate_origin:
            self.verify_origin()

    def verify_origin(self):
        for options in ((), ("--push",)):
            urls = text(self.call("remote", "get-url", *options, "--all", "origin", optional=True))
            match = GITHUB.fullmatch(urls or "")
            if not match or "/".join(match.groups()).removesuffix(".git").casefold() != self.scope.repository.casefold():
                raise ReleaseError("wrong_checkout", "Both effective origin URLs must identify the registered repository.")

    def call(self, *args, network=False, optional=False, input_data=None):
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_LITERAL_PATHSPECS="1",
                   GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=self.network_protocols if network else "")
        try:
            proc = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "-C", str(self.path), *args],
                env=env, input=input_data, capture_output=True, timeout=120,
            )
        except FileNotFoundError:
            raise ReleaseError("git_missing", "Git is unavailable.") from None
        except subprocess.TimeoutExpired:
            raise ReleaseError("git_timeout", "Git timed out. Check the repository state before retrying.") from None
        if proc.returncode:
            if optional:
                return None
            raise ReleaseError("git_command_failed", f"Git {args[0]} failed. Inspect the checkout or remote state.") from None
        return proc.stdout

    def ref(self, name):
        return text(self.call("rev-parse", "--verify", "--end-of-options", name + "^{commit}", optional=True))

    def branch(self):
        return text(self.call("symbolic-ref", "--short", "-q", "HEAD", optional=True))

    def upstream(self, branch):
        if not branch:
            return None
        tracking = text(self.call("for-each-ref", "--format=%(upstream)", f"refs/heads/{branch}"))
        prefix = "refs/remotes/origin/"
        return tracking[len(prefix):] if tracking and tracking.startswith(prefix) else None

    def ensure_idle(self):
        for attr in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge", "sequencer"):
            path = text(self.call("rev-parse", "--path-format=absolute", "--git-path", attr))
            if Path(path).exists():
                raise ReleaseError("git_operation_in_progress", "Finish the current Git operation before writing history.")

    def remote_heads(self):
        rows = self.call("ls-remote", "--heads", "origin", network=True)
        return {ref.removeprefix("refs/heads/"): oid
                for oid, ref in (row.split("\t", 1) for row in rows.decode("ascii").splitlines())}

    def changes(self):
        raw = self.call("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames")
        tracked, untracked = [], []
        for row in raw.split(b"\0"):
            if row.startswith(b"?? "):
                untracked.append(row[3:].decode("utf-8", "replace"))
            elif row:
                tracked.append({"index": chr(row[0]), "worktree": chr(row[1]),
                                "path": row[3:].decode("utf-8", "replace")})
        return {"clean": not raw, "changes": tracked, "untracked": untracked}

    def relation(self, local, remote):
        counts = self.call("rev-list", "--left-right", "--count", f"{local}...{remote}", optional=True) if local and remote else None
        if counts is None:
            return {"ahead": None, "behind": None, "relationship": "unknown"}
        ahead, behind = map(int, counts.split())
        state = "diverged" if ahead and behind else "ahead" if ahead else "behind" if behind else "equal"
        return {"ahead": ahead, "behind": behind, "relationship": state}


def local_status(repo, remote_heads=None):
    branch = repo.branch()
    upstream = repo.upstream(branch)
    local = repo.ref("HEAD")
    tracked = upstream or branch
    cached = repo.ref("refs/remotes/origin/" + tracked) if tracked else None
    remote = remote_heads.get(tracked) if remote_heads is not None else cached
    return {"project": repo.scope.slug, "repository": repo.scope.repository, "branch": branch,
            "local_commit": local, "remote_commit": remote, "cached_remote_commit": cached,
            "remote_evidence": "live" if remote_heads is not None else "cached",
            "upstream_branch": upstream, **repo.relation(local, remote), **repo.changes()}


def synchronize(repo, args, expected=None):
    before = local_status(repo, repo.remote_heads())
    if expected and any(before[k] != expected[k] for k in before):
        raise ReleaseError("sync_scope_changed", "The Git branch, target or working state changed after approval.")
    upstream = before["upstream_branch"]
    if not upstream or not before["remote_commit"]:
        return before | {"status": "blocked", "blockers": [issue("upstream_missing", "Select a branch tracking an existing origin branch.")]}
    branch_name(upstream)
    if not args.dry_run:
        repo.call("fetch", "--no-tags", "--no-prune", "--no-prune-tags", "--no-write-fetch-head",
                  "--no-recurse-submodules", "origin",
                  f"refs/heads/{upstream}:refs/remotes/origin/{upstream}", network=True)
        before = local_status(repo) | {"remote_evidence": "fetched"}
        if expected and before["remote_commit"] != expected["remote_commit"]:
            raise ReleaseError("sync_scope_changed", "The fetched branch advanced. Review a new sync scope.")
        if before["upstream_branch"] != upstream:
            raise ReleaseError("checkout_changed", "The current upstream changed during fetch.")
    if args.fetch_only:
        return before | {"status": "would_fetch" if args.dry_run else "fetched"}
    relation = before["relationship"]
    if not before["clean"]:
        return before | {"status": "skipped", "blockers": [issue("dirty_checkout", "Review local edits before fast-forwarding.")]}
    if relation in ("diverged", "unknown"):
        return before | {"status": "blocked", "blockers": [issue("branch_" + relation, "Resolve ancestry before fast-forwarding.")]}
    if relation != "behind":
        return before | {"status": "up_to_date" if relation == "equal" else "local_ahead"}
    if args.dry_run:
        return before | {"status": "would_fast_forward"}
    if (repo.ref("HEAD") != before["local_commit"] or repo.branch() != before["branch"] or not repo.changes()["clean"]):
        raise ReleaseError("checkout_changed", "The checkout changed before fast-forward.")
    repo.ensure_idle()
    repo.call("merge", "--ff-only", "--no-edit", "--no-autostash", before["remote_commit"])
    return local_status(repo) | {"status": "fast_forwarded", "remote_evidence": "fetched"}


def allowed_path(value):
    parts = value.split("/")
    if (not value or "\\" in value or ":" in value or any(p in ("", ".", "..") or any(ord(c) < 32 for c in p)
                                                           for p in parts)):
        raise ReleaseError("unsafe_git_path", "Choose exact repository-relative file paths.")
    names = {p.casefold() for p in parts}
    if (names & {".git", ".local", ".media", "archives", "versions", ".jar_versions", "upload",
                 "node_modules", "__pycache__", ".runtime"}
            or any(p == ".env" or p.startswith(".env.") for p in names)
            or PurePosixPath(value).suffix.lower() in (".jar", ".zip", ".7z", ".rar", ".pem", ".pfx", ".key")):
        raise ReleaseError("unwanted_git_path", "The selection includes a local, credential or generated artifact path.")


def check_content(data):
    known = [os.environ.get(key, "").encode("utf-8") for key in SENSITIVE_ENV]
    portal = Path(__file__).resolve().parents[1]
    if (portal / ".local/platform-credentials.dpapi").exists():
        from publish_platforms import local_credentials

        known.extend(value.encode("utf-8") for value in local_credentials(portal).values())
    if SECRET.search(data) or any(len(value) >= 16 and value in data for value in known):
        raise ReleaseError("possible_secret", "The selection matches a credential pattern. Inspect it locally.")
    if data.startswith((b"PK\x03\x04", b"7z\xbc\xaf", b"Rar!")):
        raise ReleaseError("archive_content", "The selection contains a packaged archive.")


def commit_selection(repo, paths):
    state = repo.changes()
    selected = {entry["path"]: entry for entry in state["changes"]}
    if any("U" in (entry["index"], entry["worktree"]) or
           entry["index"] + entry["worktree"] in ("AA", "DD") for entry in state["changes"]):
        raise ReleaseError("unmerged_checkout", "Resolve repository conflicts first.")
    selected.update({path: {"index": " ", "worktree": "?"} for path in state["untracked"]})
    snapshot = []
    for name in sorted(set(paths)):
        allowed_path(name)
        path = repo.path / name
        if name not in selected or path.is_symlink() or path.resolve() != path or path.is_dir():
            raise ReleaseError("ineligible_git_file", "Select a changed, regular file or tracked file deletion.")
        entry = selected[name]
        if entry["index"] != " " and entry["worktree"] != " ":
            raise ReleaseError("partially_staged_file", "A selected file has both staged and unstaged changes.")
        data = path.read_bytes() if path.is_file() else None
        if data is not None:
            check_content(data)
        snapshot.append({"path": name, "sha256": None if data is None else hashlib.sha256(data).hexdigest()})
    return snapshot


def commit_files(repo, args):
    branch = branch_name(args.branch)
    if repo.branch() != branch:
        raise ReleaseError("checkout_branch_mismatch", "Check out the requested branch before committing.")
    repo.ensure_idle()
    if not args.message.strip():
        raise ReleaseError("empty_commit_message", "Provide a non-empty commit message.")
    check_content(args.message.encode("utf-8"))
    scope = {"operation": "commit", "repository": repo.scope.repository, "branch": branch, "base": repo.ref("HEAD"),
             "files": commit_selection(repo, args.file), "message_sha256": token(args.message)}
    approval = authorize(args, scope)
    if not args.apply:
        return scope | {"status": "preview", "authorization": approval, "next_action": "review_commit_selection"}
    if (repo.branch() != branch or repo.ref("HEAD") != scope["base"]
            or commit_selection(repo, args.file) != scope["files"]):
        raise ReleaseError("checkout_changed", "Files or branch changed after review.")
    names = [item["path"] for item in scope["files"]]
    repo.call("add", "--", *names)
    for name in names:
        staged = repo.call("show", ":" + name, optional=True)
        if staged is not None:
            check_content(staged)
    repo.call("commit", "--only", "-F", "-", "--", *names, input_data=args.message.encode("utf-8"))
    return scope | {"status": "committed", "commit": repo.ref("HEAD"), "next_action": "preview_push"}


def outgoing(repo, head, known):
    revs = repo.call("rev-list", "--reverse", head, "--not", *sorted(known)).decode("ascii").splitlines()
    if len(revs) > 250:
        raise ReleaseError("outgoing_scope_large", "Review the outgoing history in smaller branch scopes.")
    for commit in revs:
        check_content(repo.call("cat-file", "commit", commit))
        # Separate diff for each parent. Only additions/modifications can introduce unsafe files.
        raw = repo.call("diff-tree", "--root", "-m", "-r", "--raw", "--no-commit-id", "--no-renames", "-z", commit)
        records = raw.split(b"\0")
        for meta, pathname in zip(records[::2], records[1::2]):
            _, mode, _, blob, state = meta.split()
            if state == b"D":
                continue
            path = pathname.decode("utf-8")
            allowed_path(path)
            if mode not in (b"100644", b"100755"):
                raise ReleaseError("unsupported_git_entry", "The outgoing commit adds a symbolic link or gitlink.")
            check_content(repo.call("cat-file", "blob", blob.decode("ascii")))
    return revs


def push_branch(repo, github, args):
    source = branch_name(args.branch)
    target = branch_name(args.to or source)
    desc = github.repository(repo.scope.repository)
    bootstrap = getattr(args, "bootstrap", False)
    if target == desc["default_branch"] and not bootstrap:
        raise ReleaseError("push_to_default_branch", "Push a review branch and merge through its pull request.")
    head = repo.ref("refs/heads/" + source)
    if not head:
        raise ReleaseError("missing_ref", "The selected local review branch does not exist.")
    heads = repo.remote_heads()
    if bootstrap:
        from publish_platforms import Platforms

        workflow = repo.call("show", f"{head}:.github/workflows/verify.yml", optional=True)
        descriptor = repo.call("show", f"{head}:.ketket-project.json", optional=True)
        if (target != "main" or source != target or desc["default_branch"] != target or desc.get("private") is not True
                or repo.call("ls-remote", "origin", network=True) or not descriptor or not workflow
                or not Platforms.verification_workflow(workflow.decode("utf-8"))):
            raise ReleaseError("bootstrap_scope_invalid", "Bootstrap requires a verified generated commit and an empty private main.")
        try:
            data = json.loads(descriptor)
        except ValueError:
            raise ReleaseError("bootstrap_scope_invalid", "The committed project descriptor is invalid.") from None
        if (not isinstance(data, dict) or data.get("schema_version") != 1
                or data.get("registered") is not True or data.get("slug") != repo.scope.slug
                or f"{data.get('organization')}/{data.get('repository')}" != repo.scope.repository):
            raise ReleaseError("bootstrap_scope_invalid", "The generated commit does not identify this repository.")
    remote = heads.get(target)
    if remote and repo.relation(head, remote)["relationship"] not in ("equal", "ahead"):
        raise ReleaseError("non_fast_forward", "Fetch and review the destination branch before pushing.")
    known = {oid for oid in heads.values() if repo.ref(oid)}
    base = heads.get(desc["default_branch"])
    if not bootstrap and (not base or base not in known):
        raise ReleaseError("push_base_unavailable", "Fetch the remote default branch before validating push scope.")
    commits = outgoing(repo, head, known)
    # When a commit is already public on a different branch, still validate the review delta against the default branch.
    outgoing(repo, head, {base, remote} & known)
    scope = {"operation": "push", "repository": repo.scope.repository, "source_branch": source,
             "target_branch": target, "head": head, "remote_head": remote, "default_head": base, "commits": commits}
    if bootstrap:
        scope["bootstrap"] = True
    approval = authorize(args, scope)
    if not args.apply:
        return scope | {"status": "preview", "authorization": approval, "next_action": "review_push_scope"}
    if remote != head:
        if bootstrap and repo.call("ls-remote", "origin", network=True):
            raise ReleaseError("bootstrap_scope_invalid", "The remote is no longer empty.")
        repo.call("-c", "remote.origin.mirror=false", "push", "--no-follow-tags", "--recurse-submodules=no",
                  "origin", f"{head}:refs/heads/{target}", network=True)
        if bootstrap:
            repo.call("branch", "--set-upstream-to=origin/main", "main")
    if repo.remote_heads().get(target) != head:
        raise ReleaseError("push_unconfirmed", "Check the destination SHA before trying again.")
    return scope | {"status": "pushed" if remote != head else "up_to_date", "next_action": "verify_and_protect_main" if bootstrap else "preview_pull_request"}
