"""Git Manager command routing."""

from concurrent.futures import ThreadPoolExecutor

from git_github import GitHub, create_pr, describe_pr, merge_requests
from git_workspace import Checkout, commit_files, issue, local_status, push_branch, resolve, synchronize
from release_source import ReleaseError


def selected(registry, args):
    if args.all == bool(args.project):
        raise ReleaseError("usage", "Choose one repository or --all.")
    return ["portal", *sorted(registry.entries)] if args.all else [args.project]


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
