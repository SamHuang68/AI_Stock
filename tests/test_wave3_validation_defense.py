#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 3 Track C targeted tests for validation and release defense hardening."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import private_web_release as release  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "wave3_change_validation",
    ROOT / "tools" / "codex" / "變更驗證.py",
)
engine = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(engine)


def _write(path: Path, content: str) -> None:
    """Create parent directories and write UTF-8 text to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _init_git_repo(repo: Path, hooks_dir: Path) -> None:
    """Initialize an isolated Git fixture repository with deterministic config."""
    repo.mkdir(parents=True, exist_ok=True)
    hooks_dir.mkdir(parents=True, exist_ok=True)
    for args in (
        ("init", "-q"),
        ("config", "user.email", "wave3-fixture@example.com"),
        ("config", "user.name", "Wave3 Fixture"),
        ("config", "core.autocrlf", "false"),
        ("config", "commit.gpgsign", "false"),
        ("config", "core.hooksPath", str(hooks_dir)),
    ):
        subprocess.check_output(
            ["git", *args],
            cwd=repo,
            stderr=subprocess.DEVNULL,
        )


def _git(repo: Path, *args: str) -> str:
    """Run a Git command in ``repo`` and return stripped UTF-8 stdout."""
    return subprocess.check_output(
        ["git", *args],
        cwd=repo,
        stderr=subprocess.DEVNULL,
    ).decode("utf-8").strip()


class SyntaxConsumerDefenseTests(unittest.TestCase):
    """Verify AST consumer checks reject syntax-only coverage for tested modules."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "repo"
        self.evidence = self.base / "evidence"
        _init_git_repo(self.root, self.base / "empty-hooks")
        self.env = patch.dict(
            os.environ,
            {"VALIDATION_BASE": "", "GITHUB_REPOSITORY": ""},
        )
        self.env.start()
        self.addCleanup(self.env.stop)

        _write(self.root / "server" / "tested_mod.py", "VALUE = 1\n")
        _write(self.root / "scripts" / "runpy_mod.py", "FLAG = 1\n")
        _write(self.root / "server" / "untested_mod.py", "ALONE = 1\n")
        _write(
            self.root / "tests" / "test_tested_mod.py",
            (
                "import unittest\n"
                "import tested_mod\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertIsNotNone(tested_mod)\n"
            ),
        )
        _write(
            self.root / "tests" / "test_runpy_mod.py",
            (
                "import runpy\n"
                "import unittest\n"
                "from pathlib import Path\n"
                "class T(unittest.TestCase):\n"
                "    def test_runpy(self):\n"
                "        ns = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts' / 'runpy_mod.py'))\n"
                "        self.assertIn('FLAG', ns)\n"
            ),
        )
        _git(self.root, "add", "--", ".")
        _git(self.root, "commit", "-qm", "base")
        self.base_commit = _git(self.root, "rev-parse", "HEAD")
        self.plan_path = self.root / "plan.json"

    def _save_plan(self, cases: list[dict]) -> dict:
        plan = {
            "schemaVersion": 1,
            "scope": "targeted",
            "project": "wave3-fixture",
            "baseCommit": self.base_commit,
            "documentation": [],
            "cases": cases,
        }
        _write(self.plan_path, json.dumps(plan, ensure_ascii=False))
        return plan

    def test_rejects_syntax_only_when_import_consumer_exists(self) -> None:
        _write(self.root / "server" / "tested_mod.py", "VALUE = 2\n")
        plan = self._save_plan(
            [
                {
                    "id": "syntax-only-server",
                    "reason": "only syntax check on tested module",
                    "kind": "syntax",
                    "targets": ["server/tested_mod.py"],
                    "changes": ["server/tested_mod.py"],
                    "inputs": ["server/tested_mod.py"],
                    "timeoutSeconds": 30,
                }
            ]
        )
        violations = engine.check_syntax_only_consumers(
            self.root,
            plan,
            ["server/tested_mod.py"],
        )
        self.assertEqual(
            violations,
            {"server/tested_mod.py": ["tests/test_tested_mod.py"]},
        )
        with self.assertRaisesRegex(ValueError, "不可僅以 syntax 驗證"):
            engine.read_plan(self.root, self.plan_path)

    def test_rejects_syntax_only_when_runpy_consumer_exists(self) -> None:
        _write(self.root / "scripts" / "runpy_mod.py", "FLAG = 2\n")
        plan = self._save_plan(
            [
                {
                    "id": "syntax-only-script",
                    "reason": "only syntax check on runpy-tested script",
                    "kind": "syntax",
                    "targets": ["scripts/runpy_mod.py"],
                    "changes": ["scripts/runpy_mod.py"],
                    "inputs": ["scripts/runpy_mod.py"],
                    "timeoutSeconds": 30,
                }
            ]
        )
        violations = engine.check_syntax_only_consumers(
            self.root,
            plan,
            ["scripts/runpy_mod.py"],
        )
        self.assertEqual(
            violations,
            {"scripts/runpy_mod.py": ["tests/test_runpy_mod.py"]},
        )
        with self.assertRaisesRegex(ValueError, "runpy_mod.py"):
            engine.read_plan(self.root, self.plan_path)

    def test_allows_real_unittest_coverage_and_untested_syntax(self) -> None:
        _write(self.root / "server" / "tested_mod.py", "VALUE = 3\n")
        _write(self.root / "server" / "untested_mod.py", "ALONE = 2\n")
        self._save_plan(
            [
                {
                    "id": "real-unittest",
                    "reason": "run real unittest consumer",
                    "kind": "unittest",
                    "targets": ["tests.test_runpy_mod"],
                    "changes": ["server/tested_mod.py"],
                    "inputs": [
                        "server/tested_mod.py",
                        "tests/test_runpy_mod.py",
                    ],
                    "timeoutSeconds": 30,
                },
                {
                    "id": "syntax-untested",
                    "reason": "no direct test consumer exists",
                    "kind": "syntax",
                    "targets": ["server/untested_mod.py"],
                    "changes": ["server/untested_mod.py"],
                    "inputs": ["server/untested_mod.py"],
                    "timeoutSeconds": 30,
                },
            ]
        )
        parsed = engine.read_plan(self.root, self.plan_path)
        self.assertEqual(len(parsed["cases"]), 2)


class RestoreCiReceiptsDefenseTests(unittest.TestCase):
    """Verify restore_ci_receipts filters unrelated branches and prefers passing lineage."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.evidence = Path(self.temp.name) / "evidence"

    def test_ignores_unrelated_branch_failed_receipts_and_selects_matching_passing(self) -> None:
        runs = [
            {
                "id": 101,
                "conclusion": "failure",
                "event": "pull_request",
                "head_branch": "feat/unrelated-pr",
                "head_repository": {"full_name": "SamHuang68/AI_Stock"},
            },
            {
                "id": 102,
                "conclusion": "success",
                "event": "pull_request",
                "head_branch": "feat/another-unrelated",
                "head_repository": {"full_name": "SamHuang68/AI_Stock"},
            },
            {
                "id": 103,
                "conclusion": "failure",
                "event": "push",
                "head_branch": "main",
                "head_repository": {"full_name": "SamHuang68/AI_Stock"},
            },
            {
                "id": 104,
                "conclusion": "success",
                "event": "pull_request",
                "head_branch": "feat/my-pr",
                "head_repository": {"full_name": "SamHuang68/AI_Stock"},
            },
            {
                "id": 105,
                "conclusion": "success",
                "event": "push",
                "head_branch": "main",
                "head_repository": {"full_name": "SamHuang68/AI_Stock"},
            },
        ]
        downloaded_ids: list[str] = []
        valid_fp = "1" * 64

        def fake_check_output(command: list[str], **kwargs: object) -> bytes:
            endpoint = command[2]
            if endpoint.endswith("per_page=20"):
                return json.dumps({"workflow_runs": runs}).encode("utf-8")
            if "/runs/104/artifacts" in endpoint:
                return json.dumps(
                    {"artifacts": [{"name": "驗證證據-Windows", "expired": False}]}
                ).encode("utf-8")
            raise AssertionError(f"Unexpected API lookup: {endpoint}")

        def fake_run(command: list[str], **kwargs: object) -> None:
            run_id = command[3]
            downloaded_ids.append(run_id)
            dest = Path(command[-1])
            dest.mkdir(parents=True, exist_ok=True)
            _write(dest / f"{valid_fp}.json", json.dumps({"status": "passed", "exitCode": 0}))

        env = {
            "GITHUB_REPOSITORY": "SamHuang68/AI_Stock",
            "GH_TOKEN": "fake-token",
            "GITHUB_HEAD_REF": "feat/my-pr",
            "GITHUB_BASE_REF": "main",
        }
        with patch.dict(os.environ, env, clear=False), \
                patch.object(engine.subprocess, "check_output", side_effect=fake_check_output), \
                patch.object(engine.subprocess, "run", side_effect=fake_run):
            engine.restore_ci_receipts(self.evidence, "驗證證據-Windows")

        self.assertEqual(downloaded_ids, ["104"])
        self.assertEqual({p.name for p in self.evidence.iterdir()}, {f"{valid_fp}.json"})

    def test_failed_same_branch_does_not_block_base_branch_passing_receipts(self) -> None:
        runs = [
            {
                "id": 201,
                "conclusion": "failure",
                "event": "pull_request",
                "head_branch": "feat/my-pr",
                "head_repository": {"full_name": "SamHuang68/AI_Stock"},
            },
            {
                "id": 202,
                "conclusion": "success",
                "event": "push",
                "head_branch": "main",
                "head_repository": {"full_name": "SamHuang68/AI_Stock"},
            },
        ]
        downloaded_ids: list[str] = []
        failed_fp = "a" * 64
        base_pass_fp = "b" * 64

        def fake_check_output(command: list[str], **kwargs: object) -> bytes:
            endpoint = command[2]
            if endpoint.endswith("per_page=20"):
                return json.dumps({"workflow_runs": runs}).encode("utf-8")
            return json.dumps(
                {"artifacts": [{"name": "驗證證據-Linux", "expired": False}]}
            ).encode("utf-8")

        def fake_run(command: list[str], **kwargs: object) -> None:
            run_id = command[3]
            downloaded_ids.append(run_id)
            dest = Path(command[-1])
            dest.mkdir(parents=True, exist_ok=True)
            if run_id == "201":
                _write(dest / f"{failed_fp}.json", json.dumps({"status": "failed", "exitCode": 1}))
            elif run_id == "202":
                _write(dest / f"{failed_fp}.json", json.dumps({"status": "passed", "exitCode": 0}))
                _write(dest / f"{base_pass_fp}.json", json.dumps({"status": "passed", "exitCode": 0}))

        env = {
            "GITHUB_REPOSITORY": "SamHuang68/AI_Stock",
            "GH_TOKEN": "fake-token",
            "GITHUB_HEAD_REF": "feat/my-pr",
            "GITHUB_BASE_REF": "main",
        }
        with patch.dict(os.environ, env, clear=False), \
                patch.object(engine.subprocess, "check_output", side_effect=fake_check_output), \
                patch.object(engine.subprocess, "run", side_effect=fake_run):
            engine.restore_ci_receipts(self.evidence, "驗證證據-Linux")

        self.assertEqual(downloaded_ids, ["201", "202"])
        self.assertEqual(
            {p.name for p in self.evidence.iterdir()},
            {f"{failed_fp}.json", f"{base_pass_fp}.json"},
        )
        # Newer same-branch failed receipt is preserved and not overwritten by base-branch receipt.
        self.assertEqual(
            json.loads((self.evidence / f"{failed_fp}.json").read_text(encoding="utf-8"))["status"],
            "failed",
        )


class CumulativeDiffPromoteDefenseTests(unittest.TestCase):
    """Verify promote_release catches uncovered cumulative diffs across multiple PRs."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / "repo"
        self.install_root = self.base / "private" / "install"
        self.install_root.mkdir(parents=True)
        _init_git_repo(self.repo, self.base / "empty-hooks")

        # C0: currently deployed production commit
        _write(self.repo / "server" / "a.py", "A = 1\n")
        _write(self.repo / "server" / "b.py", "B = 1\n")
        _git(self.repo, "add", "--", ".")
        _git(self.repo, "commit", "-qm", "C0 base")
        self.c0 = _git(self.repo, "rev-parse", "HEAD")

        # C1: PR #1 changes server/a.py
        _write(self.repo / "server" / "a.py", "A = 2\n")
        _git(self.repo, "add", "--", "server/a.py")
        _git(self.repo, "commit", "-qm", "C1 PR1")
        self.c1 = _git(self.repo, "rev-parse", "HEAD")

        # C2: PR #2 changes server/b.py
        _write(self.repo / "server" / "b.py", "B = 2\n")
        _git(self.repo, "add", "--", "server/b.py")
        _git(self.repo, "commit", "-qm", "C2 PR2")
        self.c2 = _git(self.repo, "rev-parse", "HEAD")

    def _stage_with_receipt(
        self,
        commit: str,
        base_commit: str,
        changed_files: list[str],
    ) -> str:
        release_id = commit[:12]
        staged = self.install_root / "releases" / release_id
        for relative in release.REQUIRED_RELEASE_FILES:
            _write(staged / relative, "ok")
        _write(staged / "data" / "public_seed.csv", "seed")

        identity = {
            "schemaVersion": 1,
            "runner": "c" * 64,
            "case": "wave3-case",
            "kind": "unittest",
            "targets": ["tests.test_private_web_release"],
            "inputs": {"server/server.py": "d" * 64},
            "environment": {"python": "3.12"},
        }
        fingerprint = hashlib.sha256(
            json.dumps(identity, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        receipt = {
            "schemaVersion": 1,
            "status": "passed",
            "commit": commit,
            "baseCommit": base_commit,
            "tree": "e" * 40,
            "changedFiles": changed_files,
            "cases": [
                {
                    "id": "wave3-case",
                    "decision": "EXECUTED",
                    "fingerprint": fingerprint,
                    "identity": identity,
                    "status": "passed",
                    "commit": commit,
                    "command": ["python", "-m", "unittest", "tests.test_private_web_release"],
                    "inputs": identity["inputs"],
                    "environment": identity["environment"],
                    "exitCode": 0,
                    "evidence": "receipt",
                }
            ],
        }
        receipt_path = staged / release.VALIDATION_RECEIPT_NAME
        _write(receipt_path, json.dumps(receipt, ensure_ascii=False))
        receipt_sha = hashlib.sha256(receipt_path.read_bytes()).hexdigest()

        manifest = {
            "releaseId": release_id,
            "commit": commit,
            "tests": "passed",
            "manifestVersion": 3,
            "validationReceipt": {
                "path": release.VALIDATION_RECEIPT_NAME,
                "sha256": receipt_sha,
            },
            "managedTopLevel": sorted(
                item.name
                for item in staged.iterdir()
                if item.name not in release.PRESERVE_NAMES
            ),
            "contentSha256": release._content_hashes(staged),
            "seedSha256": release._content_hashes(staged / "data", include_runtime=True),
        }
        _write(staged / release.MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False))
        return release_id

    def _install_current(self, commit: str) -> None:
        current = self.install_root / "current"
        _write(current / "server" / "old.py", "OLD = 1\n")
        _write(current / "data" / "personal.db", "keep")
        _write(current / "logs" / "audit.log", "keep")
        manifest = {
            "releaseId": commit[:12],
            "commit": commit,
            "tests": "passed",
            "managedTopLevel": ["server"],
            "contentSha256": release._content_hashes(current),
        }
        _write(current / release.MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False))

    def test_rejects_multi_pr_promotion_with_uncovered_cumulative_files(self) -> None:
        self._install_current(self.c0)
        # Staged C2 only validated C1..C2 (server/b.py), missing PR #1's server/a.py
        release_id = self._stage_with_receipt(
            commit=self.c2,
            base_commit=self.c1,
            changed_files=["server/b.py"],
        )
        with self.assertRaisesRegex(RuntimeError, r"跨提交累積變更.*server/a\.py"):
            release.promote_release(
                self.install_root,
                release_id=release_id,
                approved=True,
                repo_root=self.repo,
            )

    def test_allows_multi_pr_promotion_when_cumulative_files_are_covered(self) -> None:
        self._install_current(self.c0)
        release_id = self._stage_with_receipt(
            commit=self.c2,
            base_commit=self.c0,
            changed_files=["server/a.py", "server/b.py"],
        )
        promoted = release.promote_release(
            self.install_root,
            release_id=release_id,
            approved=True,
            repo_root=self.repo,
        )
        active = release._read_manifest(promoted / release.MANIFEST_NAME)
        self.assertEqual(active["commit"], self.c2)

    def test_allows_promotion_when_changed_files_cover_cumulative_diff_even_with_newer_base(self) -> None:
        self._install_current(self.c0)
        release_id = self._stage_with_receipt(
            commit=self.c2,
            base_commit=self.c1,
            changed_files=["server/a.py", "server/b.py"],
        )
        promoted = release.promote_release(
            self.install_root,
            release_id=release_id,
            approved=True,
            repo_root=self.repo,
        )
        active = release._read_manifest(promoted / release.MANIFEST_NAME)
        self.assertEqual(active["commit"], self.c2)


if __name__ == "__main__":
    unittest.main()
