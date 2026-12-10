"""Git Manager fixtures use disposable Git repositories and a mocked GitHub session."""

from pathlib import Path
import json
import os
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import test_release_core as core
from git_github import describe_pr, merge_requests
from git_workspace import Checkout, Scope, commit_files, push_branch, synchronize
from release_source import Registry, ReleaseError


class GitWorkspaceTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="ketket-git-fixture-")
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name).resolve()
        self.bare = self.path / "remote.git"
        self.work = self.path / "work"
        self.other = self.path / "other"
        self.work.mkdir()
        self.git(self.path, "init", "-q", "--bare", "--initial-branch=main", str(self.bare))
        self.git(self.work, "init", "-q", "--initial-branch=main")
        self.identity(self.work)
        (self.work / "base.txt").write_text("base\n")
        self.git(self.work, "add", "base.txt")
        self.git(self.work, "commit", "-qm", "Initial")
        self.git(self.work, "remote", "add", "origin", str(self.bare))
        self.git(self.work, "push", "-u", "origin", "main")
        self.git(self.path, "clone", "-q", str(self.bare), str(self.other))
        self.identity(self.other)
        self.repo = Checkout(Scope("fixture", "test/fixture", self.work), validate_origin=False, network_protocols="file")

    def git(self, cwd, *args):
        env = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                            "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0"}
        return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True,
                              text=True, encoding="utf-8").stdout.strip()

    def identity(self, cwd):
        for key, value in (("user.name", "Fixture"), ("user.email", "fixture@example.invalid"),
                           ("core.autocrlf", "false")):
            self.git(cwd, "config", key, value)

    def remote_edit(self):
        (self.other / "base.txt").write_text("remote\n")
        self.git(self.other, "commit", "-qam", "Remote edit")
        self.git(self.other, "push", "origin", "main")

    def test_dry_run_and_dirty_fast_forward_preserve_changes(self):
        self.remote_edit()
        prior = self.repo.ref("HEAD")
        args = SimpleNamespace(dry_run=True, fetch_only=False)
        self.assertEqual(synchronize(self.repo, args)["relationship"], "unknown")
        self.assertEqual(self.repo.ref("refs/remotes/origin/main"), prior)
        (self.work / "base.txt").write_text("local edit\n")
        (self.work / "untracked.txt").write_text("local untracked\n")
        args.dry_run = False
        state = synchronize(self.repo, args)
        self.assertEqual(state["status"], "skipped")
        self.assertIn("untracked.txt", state["untracked"])
        self.assertNotEqual(self.repo.ref("refs/remotes/origin/main"), prior)
        self.assertEqual(self.repo.ref("HEAD"), prior)
        self.assertEqual((self.work / "base.txt").read_text(), "local edit\n")

    def test_fast_forward_and_divergence(self):
        self.remote_edit()
        args = SimpleNamespace(dry_run=False, fetch_only=False)
        self.assertEqual(synchronize(self.repo, args)["status"], "fast_forwarded")
        self.assertEqual((self.work / "base.txt").read_text(), "remote\n")
        (self.other / "remote.txt").write_text("other")
        self.git(self.other, "add", "remote.txt")
        self.git(self.other, "commit", "-qm", "Other remote edit")
        self.git(self.other, "push", "origin", "main")
        (self.work / "local.txt").write_text("local")
        self.git(self.work, "add", "local.txt")
        self.git(self.work, "commit", "-qm", "Retain local commit")
        before = self.repo.ref("HEAD")
        result = synchronize(self.repo, args)
        self.assertEqual((result["ahead"], result["behind"], result["relationship"]), (1, 1, "diverged"))
        self.assertEqual(self.repo.ref("HEAD"), before)

    def test_commit_selection_approval_and_ignored_binary(self):
        (self.work / "selected.txt").write_text("selected")
        (self.work / "other.txt").write_text("other")
        self.git(self.work, "add", "other.txt")
        args = SimpleNamespace(branch="main", file=["selected.txt"], message="Selected edit", apply=False, authorize=None)
        plan = commit_files(self.repo, args)
        (self.work / "selected.txt").write_text("changed after review")
        args.apply, args.authorize = True, plan["authorization"]
        with self.assertRaisesRegex(ReleaseError, "exact reviewed dry-run"):
            commit_files(self.repo, args)
        args.apply = False
        args.authorize = commit_files(self.repo, args)["authorization"]
        args.apply = True
        commit_files(self.repo, args)
        self.assertEqual(self.git(self.work, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"), "selected.txt")
        self.assertEqual(self.git(self.work, "diff", "--cached", "--name-only"), "other.txt")
        (self.work / "drop.jar").write_bytes(b"archive")
        args.file, args.apply = ["drop.jar"], False
        with self.assertRaisesRegex(ReleaseError, "generated artifact"):
            commit_files(self.repo, args)

    def test_push_is_exact_non_tag_and_checks_intermediate_objects(self):
        self.git(self.work, "checkout", "-qb", "review")
        (self.work / "data.txt").write_text("review")
        self.git(self.work, "add", "data.txt")
        self.git(self.work, "commit", "-qm", "Reviewed change")
        self.git(self.work, "tag", "-a", "v1.0", "-m", "Local product tag")
        github = Mock()
        github.repository.return_value = {"default_branch": "main"}
        args = SimpleNamespace(branch="review", to=None, apply=False, authorize=None)
        plan = push_branch(self.repo, github, args)
        self.assertEqual(plan["commits"], [self.repo.ref("HEAD")])
        self.assertNotIn("review", self.repo.remote_heads())
        args.apply = True
        args.authorize = plan["authorization"]
        self.assertEqual(push_branch(self.repo, github, args)["status"], "pushed")
        self.assertFalse(self.git(self.path, "--git-dir", str(self.bare), "tag"))
        bad = self.work / "data.txt"
        bad.write_text("ghp_" + "e" * 36)
        self.git(self.work, "commit", "-qam", "Temporary material")
        bad.write_text("restored")
        self.git(self.work, "commit", "-qam", "Remove fixture material")
        args.apply = False
        with self.assertRaisesRegex(ReleaseError, "credential pattern"):
            push_branch(self.repo, github, args)


class GitHubManagerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = core.CoreTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.registry = Registry(self.fixture.portal)
        self.github = Mock()
        self.head = "c" * 40
        self.protection = {"required_checks": ["verify"], "minimum_reviews": 0, "code_owner_review": False,
                           "last_push_approval": False}
        self.github.protection.return_value = self.protection
        self.github.merge.return_value = {"merged": True, "sha": "d" * 40}
        self.github.repository.return_value = {"allow_auto_merge": True}
        self.github.head_locked.return_value = False
        self.args = SimpleNamespace(git_command="merge", project="example", number=2, head=self.head,
                                    batch_file=None, base="main", method="merge", apply=False, authorize=None)

    def pr(self, number=2, **overrides):
        return {"number": number, "headRefOid": self.head, "baseRefName": "main", "headRefName": "review",
                "state": "OPEN", "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN", "reviewDecision": "",
                "isDraft": False, "url": "https://github.com/test/example/pull/2", "title": "Fixture", "id": "PR_test",
                "statusCheckRollup": [{"name": "verify", "conclusion": "SUCCESS", "status": "COMPLETED"}]} | overrides

    def test_ci_conflict_and_protection_are_reported(self):
        for pr, code in (
            (self.pr(statusCheckRollup=[{"name": "verify", "conclusion": "FAILURE"}]), "ci_failed"),
            (self.pr(statusCheckRollup=[]), "ci_pending"),
            (self.pr(mergeable="CONFLICTING", mergeStateStatus="DIRTY"), "merge_conflict"),
            (self.pr(mergeStateStatus="BLOCKED", reviewDecision="REVIEW_REQUIRED"), "review_required"),
        ):
            info = describe_pr(self.github, "test/example", pr)
            self.assertFalse(info["can_merge"])
            self.assertIn(code, {b["code"] for b in info["blockers"]})

    def test_merge_without_authority_and_changed_commit(self):
        self.github.pr.return_value = self.pr()
        self.args.apply = True
        with self.assertRaisesRegex(ReleaseError, "exact reviewed dry-run"):
            merge_requests(self.registry, self.github, self.args)
        self.github.pr.assert_not_called()
        self.args.apply = False
        plan = merge_requests(self.registry, self.github, self.args)
        self.args.apply, self.args.authorize = True, plan["authorization"]
        self.github.pr.return_value = self.pr(headRefOid="e" * 40)
        result = merge_requests(self.registry, self.github, self.args)
        self.assertEqual(result["blockers"][0]["code"], "pr_scope_changed")
        self.github.merge.assert_not_called()

    def test_batch_runs_only_the_eligible_exact_pr(self):
        batch = self.fixture.root / "selected.json"
        batch.write_text(json.dumps([{"project": "example", "number": n, "head": self.head} for n in (2, 3, 4)]))
        self.args.project = self.args.number = self.args.head = self.args.base = None
        self.args.batch_file = batch
        self.github.pr.side_effect = lambda _, n: {
            2: self.pr(2, statusCheckRollup=[{"name": "verify", "conclusion": "FAILURE"}]),
            3: self.pr(3), 4: self.pr(4, state="MERGED"),
        }[n]
        plan = merge_requests(self.registry, self.github, self.args)
        self.args.apply, self.args.authorize = True, plan["authorization"]
        result = merge_requests(self.registry, self.github, self.args)
        self.assertEqual([item["status"] for item in result["rows"]], ["blocked", "merged", "already_merged"])
        self.github.merge.assert_called_once_with("Ketket-s-Datapacks/datapack-example", 3, self.head, "merge")

    def test_native_auto_merge_requires_frozen_pr_head(self):
        self.args.git_command = "auto-merge"
        self.github.pr.return_value = self.pr(mergeStateStatus="BLOCKED",
                                             statusCheckRollup=[{"name": "verify", "status": "IN_PROGRESS"}])
        plan = merge_requests(self.registry, self.github, self.args)
        self.assertEqual(plan["rows"][0]["status"], "blocked")
        self.args.apply, self.args.authorize = True, plan["authorization"]
        merge_requests(self.registry, self.github, self.args)
        self.github.auto.assert_not_called()
        self.github.head_locked.return_value = True
        self.github.auto.return_value = {"state": "OPEN", "autoMergeRequest": {"enabledAt": "now"}}
        result = merge_requests(self.registry, self.github, self.args)
        self.assertEqual(result["rows"][0]["status"], "github_auto_merge_enabled")
        self.github.auto.assert_called_once_with("PR_test", self.head, "merge")
