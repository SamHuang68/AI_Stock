"""Targeted unit tests for Wave 1 Track C (Ops & Repo Hygiene)."""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent
GO_SH = REPO_ROOT / "scripts" / "go.sh"
GITIGNORE = REPO_ROOT / ".gitignore"
START_WAVEDECK_PS1 = REPO_ROOT / "wavedeck" / "start_wavedeck.ps1"


def _find_powershell() -> str:
    """Return an available PowerShell executable path on Windows."""
    for candidate in ("pwsh", "powershell"):
        found = shutil.which(candidate)
        if found:
            return found
    raise RuntimeError("Neither pwsh nor powershell was found on PATH.")


class TestWave1OpsHygiene(unittest.TestCase):
    """Verify scripts/go.sh safety, .gitignore entries, and WaveDeck log rotation."""

    def test_go_sh_safety_contract(self) -> None:
        """go.sh must not block main, auto-stash, or blindly kill port listeners."""
        text = GO_SH.read_text(encoding="utf-8")

        # Must not run destructive/surprising git stash automatically.
        self.assertNotIn("git stash", text)

        # Must not blindly kill port listeners via fuser / lsof.
        self.assertIsNone(re.search(r"\bfuser\b", text))
        self.assertIsNone(re.search(r"\blsof\b", text))
        self.assertIsNone(re.search(r"\bkill\s+\$?\{?PIDS\}?", text))

        # Must refuse safely when port is occupied (matching go.ps1 ST-PORT-GUARD).
        self.assertIn("ST-PORT-GUARD", text)

        # is_legacy_branch must not classify main as a legacy branch.
        legacy_fn = re.search(
            r"is_legacy_branch\s*\(\)\s*\{(?P<body>.*?)\}",
            text,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(legacy_fn, "is_legacy_branch function missing in scripts/go.sh")
        body = legacy_fn.group("body")
        self.assertIsNone(
            re.search(r"(^|[\s|])main([\s|)]|$)", body),
            f"main must not be listed in is_legacy_branch: {body!r}",
        )

        # Check bash syntax when bash is available.
        bash = shutil.which("bash")
        if bash:
            proc = subprocess.run(
                [bash, "-n", str(GO_SH)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"bash -n scripts/go.sh failed: {proc.stderr or proc.stdout}",
            )

    def test_gitignore_ignores_update_jobs_sqlite_files(self) -> None:
        """git check-ignore must match data/update_jobs.sqlite3 and its WAL/SHM sidecars."""
        self.assertTrue(GITIGNORE.is_file())
        targets = [
            "data/update_jobs.sqlite3",
            "data/update_jobs.sqlite3-shm",
            "data/update_jobs.sqlite3-wal",
        ]
        # 發布候選版本由 git archive 匯出，沒有 .git；在暫存的 Git 目錄核對同一份 .gitignore，兩種環境都能驗證。
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copyfile(GITIGNORE, Path(tmp) / ".gitignore")

            def git(*args: str) -> subprocess.CompletedProcess:
                return subprocess.run(
                    ["git", "-c", "core.excludesFile=", "-c", "init.templateDir=", *args],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    check=False,
                )

            created = git("init", "-q")
            self.assertEqual(created.returncode, 0, created.stderr)
            for rel_path in targets:
                proc = git("check-ignore", "--no-index", "-v", rel_path)
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"Expected {rel_path} to be ignored by .gitignore; stderr={proc.stderr!r}",
                )

    def test_start_wavedeck_ps1_parses_cleanly_via_ast(self) -> None:
        """wavedeck/start_wavedeck.ps1 must have zero PowerShell AST parse errors."""
        ps_exe = _find_powershell()
        script = (
            "$tokens = $null; $errors = $null; "
            "$null = [System.Management.Automation.Language.Parser]::ParseFile("
            "$env:TARGET_PS1, [ref]$tokens, [ref]$errors); "
            "if ($errors.Count -gt 0) { "
            "$errors | ForEach-Object { Write-Error $_.Message }; exit 1 "
            "}"
        )
        env = os.environ.copy()
        env["TARGET_PS1"] = str(START_WAVEDECK_PS1)
        proc = subprocess.run(
            [ps_exe, "-NoProfile", "-Command", script],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"PowerShell AST parse failed: {proc.stderr or proc.stdout}",
        )

    def test_start_wavedeck_log_rotation_keeps_newest_20_and_preserves_other_files(
        self,
    ) -> None:
        """Invoke-WaveDeckLogRotation keeps newest 20 launcher-*.log and ignores locked files."""
        ps_exe = _find_powershell()
        with tempfile.TemporaryDirectory(prefix="wavedeck_rot_") as tmp_dir:
            logs_dir = Path(tmp_dir)
            base_mtime = 1_700_000_000

            # Create 25 launcher-*.log files with strictly increasing timestamps.
            expected_kept: set[str] = set()
            expected_deleted: set[str] = set()
            for idx in range(25):
                name = f"launcher-{idx:02d}-stdout.log"
                path = logs_dir / name
                path.write_text(f"log {idx}\n", encoding="utf-8")
                mtime = base_mtime + idx * 60
                os.utime(path, (mtime, mtime))
                if idx >= 5:
                    expected_kept.add(name)
                else:
                    expected_deleted.add(name)

            # Create unrelated files and a subdirectory that must remain untouched.
            unrelated_file = logs_dir / "other.log"
            unrelated_file.write_text("keep me\n", encoding="utf-8")
            unrelated_dir = logs_dir / "launcher-subdir.log"
            unrelated_dir.mkdir()

            # Hold an exclusive lock on the oldest launcher log to ensure rotation does not fail.
            locked_log = logs_dir / "launcher-00-stdout.log"
            ps_script = (
                ". $env:TARGET_PS1; "
                "$stream = [System.IO.File]::Open("
                "$env:LOCKED_LOG, "
                "[System.IO.FileMode]::Open, "
                "[System.IO.FileAccess]::ReadWrite, "
                "[System.IO.FileShare]::None"
                "); "
                "try { "
                "Invoke-WaveDeckLogRotation -LogsDir $env:LOGS_DIR -KeepCount 20 "
                "} finally { "
                "$stream.Dispose() "
                "}"
            )
            env = os.environ.copy()
            env["TARGET_PS1"] = str(START_WAVEDECK_PS1)
            env["LOGS_DIR"] = str(logs_dir)
            env["LOCKED_LOG"] = str(locked_log)

            proc = subprocess.run(
                [ps_exe, "-NoProfile", "-Command", ps_script],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Invoke-WaveDeckLogRotation failed: {proc.stderr or proc.stdout}",
            )

            remaining_launcher_logs = {
                p.name for p in logs_dir.iterdir() if p.is_file() and p.name.startswith("launcher-")
            }
            # Newest 20 must remain; on Windows, the locked oldest file cannot be deleted.
            self.assertTrue(expected_kept.issubset(remaining_launcher_logs))
            if os.name == "nt":
                self.assertIn(locked_log.name, remaining_launcher_logs)
            for deleted_name in expected_deleted - {locked_log.name}:
                self.assertNotIn(deleted_name, remaining_launcher_logs)

            # Unrelated file and subdirectory must remain untouched.
            self.assertTrue(unrelated_file.is_file())
            self.assertTrue(unrelated_dir.is_dir())


if __name__ == "__main__":
    unittest.main()
