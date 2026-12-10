"""Git Manager command routing."""

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from git_github import GitHub, create_pr, describe_pr, merge_requests
from git_workspace import Checkout, authorize, commit_files, issue, local_status, push_branch, resolve, synchronize
from release_source import ReleaseError


def selected(registry, args):
    explicit = getattr(args, "select", [])
    if sum(map(bool, (args.all, args.project, explicit))) != 1:
        raise ReleaseError("usage", "Choose a repository, an explicit list, or --all.")
    return ["portal", *sorted(registry.entries)] if args.all else sorted(set(explicit or [args.project]))


def repository_rows(registry, github, args):
    slugs = selected(registry, args)

    def inspect(slug):
        try:
            scope = resolve(registry, slug, allow_development=args.git_command == "status" and not args.all)
            repo = Checkout(scope, validate_origin=not scope.local_only)
            if args.git_command == "sync":
                return synchronize(repo, args)
            local = args.local or scope.local_only
            row = local_status(repo, None if local else repo.remote_heads())
            if not local:
                try:
                    details = github.repository(scope.repository)
                    row["default_branch"] = details["default_branch"]
                    branch = row["upstream_branch"] or details["default_branch"]
                    row["protection"] = github.protection(scope.repository, branch)
                    row["pull_requests"] = [describe_pr(
                        github, scope.repository, pr, row["protection"] if pr["baseRefName"] == branch else None)
                        for pr in github.pulls(scope.repository)]
                except ReleaseError as exc:
                    row["blockers"] = [exc.as_dict()]
            return row | {"status": "blocked" if row.get("blockers") else "inspected"}
        except (OSError, ReleaseError) as exc:
            error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("git_io_error", "The selected repository could not be read.")
            return {"project": slug, "status": "blocked", "blockers": [error]}

    with ThreadPoolExecutor(max_workers=min(4, len(slugs))) as pool:
        rows = list(pool.map(inspect, slugs))
    return {"rows": rows, "dry_run": args.git_command == "status" or args.dry_run,
            "blockers": [error for row in rows for error in row.get("blockers", [])]}


def execute(registry, args, github=None):
    github = github if github is not None else GitHub()
    command = args.git_command
    if command == "sync" and (args.dry_run or getattr(args, "apply", False)):
        preview_args = SimpleNamespace(**(vars(args) | {"dry_run": True}))
        result = repository_rows(registry, github, preview_args)
        scope = {"operation": "sync", "fetch_only": args.fetch_only, "rows": result["rows"]}
        digest = authorize(SimpleNamespace(apply=getattr(args, "apply", False), authorize=getattr(args, "authorize", None)), scope)
        if not getattr(args, "apply", False):
            return result | {"authorization": digest, "next_action": "review_sync_scope"}
        rows = []
        for planned in result["rows"]:
            if planned["status"] not in ("would_fetch", "would_fast_forward"):
                rows.append(planned)
                continue
            try:
                repo = Checkout(resolve(registry, planned["project"]))
                rows.append(synchronize(repo, args, expected=planned))
            except (ReleaseError, OSError) as exc:
                error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("git_io_error", "Could not finish the selected sync.")
                rows.append(planned | {"status": "blocked", "blockers": [error]})
        return {"rows": rows, "blockers": [e for row in rows for e in row.get("blockers", [])],
                "next_action": "review_sync_results"}
    if command in ("status", "sync"):
        return repository_rows(registry, github, args)
    if command in ("merge", "auto-merge"):
        return merge_requests(registry, github, args)
    scope = resolve(registry, args.project, allow_development=command == "commit")
    if command == "pr":
        return create_pr(github, scope, args)
    repo = Checkout(scope, validate_origin=not scope.local_only)
    if command == "commit":
        return commit_files(repo, args)
    return push_branch(repo, github, args)
