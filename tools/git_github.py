"""GitHub CLI integration with head-bound pull request approval."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import urllib.parse

from git_workspace import OID, authorize, branch_name, check_content, issue, resolve, token
from release_source import ReleaseError


PR_FIELDS = ("number,url,title,state,isDraft,baseRefName,headRefName,headRefOid,mergeable,"
             "mergeStateStatus,reviewDecision,statusCheckRollup,autoMergeRequest,id,isCrossRepository")
FAILURE = {"ACTION_REQUIRED", "CANCELLED", "FAILURE", "STALE", "STARTUP_FAILURE", "TIMED_OUT", "ERROR"}
ACCEPTED = {"SUCCESS", "NEUTRAL", "SKIPPED"}


class GitHub:
    def call(self, *args, payload=None, missing=False):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        try:
            result = subprocess.run(["gh", *args], input=data, capture_output=True, timeout=45)
        except FileNotFoundError:
            raise ReleaseError("gh_missing", "Install GitHub CLI and sign in.") from None
        except subprocess.TimeoutExpired:
            raise ReleaseError("github_timeout", "GitHub timed out. Recheck remote state before retrying.") from None
        if result.returncode:
            match = re.search(rb"HTTP (\d{3})", result.stderr)
            code = match[1].decode("ascii") if match else None
            if missing and code == "404":
                return None
            raise ReleaseError("github_" + (code or "failed"), "GitHub rejected or could not confirm the operation.") from None
        try:
            return json.loads(result.stdout)
        except ValueError:
            raise ReleaseError("github_response_invalid", "GitHub did not return the expected JSON.") from None

    def api(self, path, method="GET", payload=None, missing=False):
        args = ["api", "--hostname", "github.com", "--method", method, path]
        if payload is not None:
            args.extend(("--input", "-"))
        return self.call(*args, payload=payload, missing=missing)

    def repository(self, repository):
        result = self.api(f"repos/{repository}")
        if result.get("full_name", "").casefold() != repository.casefold():
            raise ReleaseError("github_repository_mismatch", "GitHub did not confirm the registered repository.")
        return result

    def branch(self, repository, branch):
        ref = urllib.parse.quote(branch_name(branch), safe="")
        response = self.api(f"repos/{repository}/git/ref/heads/{ref}", missing=True)
        return response["object"]["sha"] if response else None

    def protection(self, repository, branch):
        ref = urllib.parse.quote(branch_name(branch), safe="")
        prefix = f"repos/{repository}"
        desc = self.api(f"{prefix}/branches/{ref}")
        classic = self.api(f"{prefix}/branches/{ref}/protection", missing=True)
        rules = self.api(f"{prefix}/rules/branches/{ref}")
        if not isinstance(rules, list) or desc.get("protected") and classic is None and not rules:
            raise ReleaseError("branch_protection_unconfirmed", "GitHub did not expose the expected branch protection rules.")
        required = (classic or {}).get("required_status_checks") or {}
        reviews = (classic or {}).get("required_pull_request_reviews") or {}
        contexts = set(required.get("contexts", [])) | {c["context"] for c in required.get("checks", [])}
        rule_types = {r["type"] for r in rules}
        for rule in rules:
            params = rule.get("parameters", {})
            if rule["type"] == "required_status_checks":
                contexts.update(c["context"] for c in params.get("required_status_checks", []))
            if rule["type"] == "pull_request":
                reviews = {
                    "required_approving_review_count": max(reviews.get("required_approving_review_count", 0),
                                                           params.get("required_approving_review_count", 0)),
                    "require_code_owner_reviews": reviews.get("require_code_owner_reviews", False) or params.get("require_code_owner_review", False),
                    "require_last_push_approval": reviews.get("require_last_push_approval", False) or params.get("require_last_push_approval", False),
                }
        return {"protected": desc.get("protected", False), "required_checks": sorted(contexts),
                "minimum_reviews": reviews.get("required_approving_review_count", 0),
                "code_owner_review": bool(reviews.get("require_code_owner_reviews")),
                "last_push_approval": bool(reviews.get("require_last_push_approval")),
                "classic_protection": classic is not None, "rule_types": sorted(rule_types)}

    def pr(self, repository, number):
        return self.call("pr", "view", str(number), "--repo", f"github.com/{repository}", "--json", PR_FIELDS)

    def pulls(self, repository):
        response = self.call("api", "--hostname", "github.com", "--method", "GET",
                             f"repos/{repository}/pulls?state=open&per_page=100", "--paginate", "--slurp")
        return [self.pr(repository, row["number"]) for page in response for row in page]

    def create(self, repository, draft):
        return self.api(f"repos/{repository}/pulls", "POST", draft)

    def merge(self, repository, number, head, method):
        return self.api(f"repos/{repository}/pulls/{number}/merge", "PUT",
                        {"sha": head, "merge_method": method})

    def head_locked(self, repository, branch):
        path = f"repos/{repository}/rules/branches/{urllib.parse.quote(branch_name(branch), safe='')}"
        rules = self.api(path)
        by_id = {}
        for rule in rules:
            if (rule["type"] in ("update", "deletion") and rule.get("ruleset_source_type") == "Repository"
                    and type(rule.get("ruleset_id")) is int):
                by_id.setdefault(rule["ruleset_id"], set()).add(rule["type"])
        for rule_id, kinds in by_id.items():
            if kinds == {"update", "deletion"}:
                policy = self.api(f"repos/{repository}/rulesets/{rule_id}")
                if policy.get("enforcement") == "active" and policy.get("bypass_actors") == []:
                    return True
        return False

    def auto(self, node_id, head, method):
        query = ("mutation($id:ID!,$head:GitObjectID!,$method:PullRequestMergeMethod!) { "
                 "enablePullRequestAutoMerge(input:{pullRequestId:$id,expectedHeadOid:$head,mergeMethod:$method})"
                 "{pullRequest{number state autoMergeRequest{enabledAt}}}}")
        response = self.call("api", "--hostname", "github.com", "graphql", "--input", "-",
                             payload={"query": query, "variables": {"id": node_id, "head": head, "method": method.upper()}})
        return response["data"]["enablePullRequestAutoMerge"]["pullRequest"]


def ci_status(pr, protection):
    checks = {}
    for raw in sorted(pr["statusCheckRollup"], key=lambda r: max(r.get(name) or "" for name in
                                                                  ("startedAt", "completedAt", "createdAt"))):
        name = raw.get("name") or raw.get("context")
        if name:
            checks[name] = {"name": name, "workflow": raw.get("workflowName"),
                            "state": raw.get("conclusion") or raw.get("state") or raw.get("status")}
    required = set(protection["required_checks"])
    failed = sorted(k for k, v in checks.items() if v["state"] in FAILURE)
    pending = sorted((required - checks.keys()) | {k for k, v in checks.items()
                                                if v["state"] not in ACCEPTED | FAILURE
                                                or k in required and v["state"] in {"NEUTRAL", "SKIPPED"}})
    return {"checks": list(checks.values()), "failed": failed, "pending": pending}


def describe_pr(github, repository, pr, protection=None):
    protection = protection if protection is not None else github.protection(repository, pr["baseRefName"])
    ci = ci_status(pr, protection)
    blockers = []
    state = pr["mergeStateStatus"]
    if pr["state"] != "OPEN":
        blockers.append(issue("pr_not_open", "The pull request is not open."))
    if pr["isDraft"]:
        blockers.append(issue("pr_is_draft", "Mark the pull request ready for review."))
    if pr["mergeable"] == "CONFLICTING" or state == "DIRTY":
        blockers.append(issue("merge_conflict", "The pull request has a merge conflict."))
    elif pr["mergeable"] != "MERGEABLE":
        blockers.append(issue("mergeability_unknown", "Wait for GitHub to determine mergeability."))
    if pr["reviewDecision"] in ("REVIEW_REQUIRED", "CHANGES_REQUESTED"):
        blockers.append(issue("review_required", "GitHub requires review or changes before merging."))
    if ci["failed"]:
        blockers.append(issue("ci_failed", "One or more checks failed."))
    if ci["pending"]:
        blockers.append(issue("ci_pending", "Wait for the checks or investigate missing required checks."))
    if state not in ("CLEAN", "UNSTABLE"):
        blockers.append(issue("branch_merge_blocked", f"GitHub merge state is {state}."))
    return {"number": pr["number"], "url": pr["url"], "title": pr["title"], "state": pr["state"],
            "base_branch": pr["baseRefName"], "head_branch": pr["headRefName"], "head": pr["headRefOid"],
            "mergeable": pr["mergeable"], "merge_state": state, "review_decision": pr["reviewDecision"],
            "auto_merge": bool(pr.get("autoMergeRequest")), "ci": ci,
            "protection": protection, "blockers": blockers, "can_merge": not blockers}


def create_pr(github, scope, args):
    if args.title is None:
        if args.apply or args.head or args.base or args.body_file:
            raise ReleaseError("usage", "Use --title with --head and --base to plan a PR, or --number to inspect it.")
        if args.number is not None:
            return {"project": scope.slug, "pull_request": describe_pr(
                github, scope.repository, github.pr(scope.repository, args.number))}
        return {"project": scope.slug, "pull_requests": [describe_pr(github, scope.repository, p)
                                                          for p in github.pulls(scope.repository)]}
    if args.number is not None or not args.head or not args.base or not args.title.strip():
        raise ReleaseError("usage", "Creating a PR requires --head, --base and --title.")
    head_branch, base_branch = branch_name(args.head), branch_name(args.base)
    head = github.branch(scope.repository, head_branch)
    base = github.branch(scope.repository, base_branch)
    if not head or not base or head == base or head_branch == base_branch:
        raise ReleaseError("pr_branches_invalid", "Both remote branches must exist with different commits.")
    body = args.body_file.read_text(encoding="utf-8-sig") if args.body_file else ""
    check_content((args.title + "\n" + body).encode("utf-8"))
    approval_scope = {"operation": "pr", "repository": scope.repository, "head_branch": head_branch, "base_branch": base_branch,
                      "head": head, "base": base, "title": args.title, "body_sha256": token(body)}
    approval = authorize(args, approval_scope)
    if not args.apply:
        return approval_scope | {"authorization": approval, "status": "preview", "next_action": "review_pull_request"}
    if github.branch(scope.repository, head_branch) != head:
        raise ReleaseError("pr_head_changed", "The branch changed before PR creation.")
    existing = [p for p in github.pulls(scope.repository) if p["headRefName"] == head_branch and p["baseRefName"] == base_branch
                and not p.get("isCrossRepository")]
    if len(existing) > 1 or existing and existing[0]["headRefOid"] != head:
        raise ReleaseError("pr_head_changed", "The existing PR does not match the approved commit.")
    if existing:
        result = existing[0]
    else:
        created = github.create(scope.repository, {"head": head_branch, "base": base_branch, "title": args.title, "body": body})
        if created["head"]["sha"] != head:
            raise ReleaseError("pr_head_changed", "The created PR head changed. Review it before merging.")
        result = {"number": created["number"], "url": created["html_url"]}
    return approval_scope | {"status": "existing" if existing else "created", "number": result["number"],
                             "url": result["url"], "next_action": "inspect_ci"}


def merge_selection(registry, args):
    if args.batch_file:
        if args.project or args.number or args.head or args.base:
            raise ReleaseError("usage", "Choose the explicit batch file or one project, PR and head.")
        try:
            items = json.loads(args.batch_file.read_text(encoding="utf-8-sig"))
        except ValueError:
            raise ReleaseError("invalid_merge_batch", "Provide a JSON array of project, number, head and optional base.") from None
    else:
        items = [{"project": args.project, "number": args.number, "head": args.head, "base": args.base}]
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ReleaseError("invalid_merge_batch", "Select between one and 100 explicit pull requests.")
    targets = {}
    for entry in items:
        if (not isinstance(entry, dict) or not isinstance(entry.get("project"), str) or
                type(entry.get("number")) is not int or entry["number"] < 1 or
                not isinstance(entry.get("head"), str) or not OID.fullmatch(entry["head"])):
            raise ReleaseError("invalid_merge_scope", "Use a project, positive PR number and full expected head commit.")
        scope = resolve(registry, entry["project"])
        identity = scope.repository, entry["number"]
        if identity in targets:
            raise ReleaseError("duplicate_merge_target", "Select each repository and PR only once.")
        targets[identity] = {"repository": scope.repository, "project": scope.slug, "number": entry["number"],
                             "head": entry["head"], "base": branch_name(entry.get("base") or "main")}
    return [targets[k] for k in sorted(targets)]


def merge_requests(registry, github, args):
    targets = merge_selection(registry, args)
    scope = {"operation": args.git_command, "method": args.method, "targets": targets}
    approval = authorize(args, scope)
    rows = []
    for target in targets:
        repository, number, expected = target["repository"], target["number"], target["head"]
        entry = dict(target)
        try:
            pr = github.pr(repository, number)
            if pr["number"] != number or pr["headRefOid"] != expected or pr["baseRefName"] != target["base"]:
                raise ReleaseError("pr_scope_changed", "Review the new PR head and base before authorizing again.")
            if pr["state"] == "MERGED":
                rows.append(entry | {"status": "already_merged", "url": pr["url"]})
                continue
            details = describe_pr(github, repository, pr)
            entry["pull_request"] = details
            blockers = details["blockers"]
            auto = args.git_command == "auto-merge"
            deferred = auto and bool(blockers) and {e["code"] for e in blockers} <= {"ci_pending", "branch_merge_blocked"}
            if deferred:
                deferred = bool(details["merge_state"] in ("BLOCKED", "UNSTABLE")
                                and set(details["ci"]["pending"]) & set(details["protection"]["required_checks"])
                                and not pr.get("isCrossRepository") and not details["protection"]["minimum_reviews"]
                                and not details["protection"]["code_owner_review"]
                                and not details["protection"]["last_push_approval"]
                                and github.repository(repository).get("allow_auto_merge")
                                and github.head_locked(repository, pr["headRefName"]))
            if blockers and not deferred:
                rows.append(entry | {"status": "blocked", "blockers": blockers})
                continue
            if pr.get("autoMergeRequest"):
                raise ReleaseError("auto_merge_already_enabled", "Review the existing GitHub auto-merge request before applying.")
            if not args.apply:
                rows.append(entry | {"status": "ready_for_github_auto_merge" if deferred else "ready"})
                continue
            if deferred:
                result = github.auto(pr["id"], expected, args.method)
                state = "merged" if result["state"] == "MERGED" else "github_auto_merge_enabled"
                if state != "merged" and not result.get("autoMergeRequest"):
                    raise ReleaseError("merge_unconfirmed", "GitHub did not confirm auto-merge.")
            else:
                result = github.merge(repository, number, expected, args.method)
                if result.get("merged") is not True:
                    raise ReleaseError("merge_unconfirmed", "GitHub did not confirm the merge.")
                state = "merged"
            rows.append(entry | {"status": state, "merge_commit": result.get("sha")})
        except (ReleaseError, OSError) as exc:
            error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("git_io_error", "GitHub scope could not be read.")
            rows.append(entry | {"status": "blocked", "blockers": [error]})
    return scope | {"authorization": approval, "dry_run": not args.apply, "rows": rows,
                    "blockers": [e for row in rows for e in row.get("blockers", [])],
                    "next_action": "review_merge_results" if args.apply else "review_merge_scope"}
