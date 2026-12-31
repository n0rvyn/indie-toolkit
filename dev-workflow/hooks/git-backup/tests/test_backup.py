import concurrent.futures
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME))
import backup
import retention
from commands import parse


class Repo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name).resolve()
        self.root = self.tmp / "test repo"
        self.root.mkdir()
        self.base = self.root / ".git/undo-checkout"
        self.run_git("init", "-q")
        self.run_git("config", "core.hooksPath", "/dev/null")
        self.run_git("config", "commit.gpgsign", "false")
        self.run_git("config", "user.email", "test@example.org")
        self.run_git("config", "user.name", "Test")
        (self.root / "a").write_text("original")
        self.run_git("add", "a")
        self.run_git("commit", "-qm", "base")

    def run_git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def cli(self, *args, fail=False):
        p = subprocess.run(
            [str(HOME / "git-backup"), *args],
            cwd=self.root,
            check=False,
            capture_output=True,
        )
        self.assertEqual(p.returncode != 0, fail, p.stderr)
        return p.stdout

    def hook(self, command, deny=False, cwd=None):
        data = json.dumps(
            {
                "tool_name": "Bash",
                "tool_input": {"command": command},
                "cwd": str(cwd or self.root),
            }
        )
        registry = json.loads((HOME.parent / "hooks.json").read_text())
        commands = [
            hook["command"]
            for group in registry["hooks"]["PreToolUse"]
            if group["matcher"] == "Bash"
            for hook in group["hooks"]
            if "git-backup/hook.py" in hook["command"]
        ]
        self.assertEqual(len(commands), 1)
        p = subprocess.run(
            ["/bin/sh", "-c", commands[0]],
            env=dict(os.environ, CLAUDE_PLUGIN_ROOT=str(HOME.parents[1])),
            input=data.encode(),
            check=False,
            capture_output=True,
        )
        self.assertEqual(p.returncode, 2 if deny else 0, p.stderr)
        if p.stdout:
            return Path(
                json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"].split(
                    " ", 2
                )[2]
            )

    def test_reset(self):
        a = self.root / "a"
        a.write_text("staged")
        self.run_git("add", "a")
        a.write_bytes(b"\x00dirty")
        folder = self.hook("git reset --hard")
        self.run_git("reset", "--hard")
        self.assertEqual(a.read_text(), "original")
        self.cli("restore", folder.name, "--", "a", fail=True)
        for layer, expected, opts in [
            ("worktree", b"\x00dirty", []),
            ("index", b"staged", ["--index"]),
        ]:
            out = self.tmp / layer
            self.cli("restore", folder.name, *opts, "--output", str(out), "--", "a")
            self.assertEqual((out / "a").read_bytes(), expected)
        self.assertIn(folder.name.encode(), self.cli("list"))
        self.assertEqual(
            json.loads(self.cli("show", folder.name))["head"],
            self.run_git("rev-parse", "HEAD").decode().strip(),
        )
        self.assertIn(b"bytes", self.cli("status"))

    def test_clean(self):
        names = ["未跟踪 空格", "multi\nline", "dir/sub", "x\tfoo", "-option"]
        for name in names:
            p = self.root / name
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(b"\x00abc")
        (self.root / "link").symlink_to("../outside")
        (self.root / ".git/info/exclude").write_text("keep\n")
        (self.root / "keep").write_text("protected")
        folder = self.hook("git clean -fd")
        self.run_git("clean", "-fd")
        self.assertTrue((self.root / "keep").exists())
        self.cli("restore", folder.name, "--", *names, "link")
        for name in names:
            self.assertEqual((self.root / name).read_bytes(), b"\x00abc")
        self.assertEqual(os.readlink(self.root / "link"), "../outside")
        self.assertFalse((folder / "untracked/keep").exists())

    def test_subdirectory(self):
        sub = self.root / "子 目录"
        sub.mkdir()
        (sub / "f").write_text("save")
        folder = self.hook("git -C '子 目录' clean -fd")
        self.assertEqual((folder / "untracked/子 目录/f").read_text(), "save")
        self.run_git("add", ".")
        self.run_git("commit", "-qm", "add sub")
        (sub / "f").write_text("before")
        folder = self.hook("git restore -- f", cwd=sub)
        self.assertEqual((folder / "worktree/子 目录/f").read_text(), "before")

    def test_target_obstruction(self):
        self.run_git("rm", "a")
        self.run_git("commit", "-qm", "remove")
        (self.root / "a").write_text("untracked")
        folder = self.hook("git reset --hard HEAD~1")
        self.run_git("reset", "--hard", "HEAD~1")
        self.assertEqual((folder / "worktree/a").read_text(), "untracked")

    def test_concurrent(self):
        (self.root / "a").write_text("dirty")
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            folders = list(
                pool.map(self.hook, ["git restore -- a", "git checkout -- a"])
            )
        self.assertEqual(len(set(folders)), 2)
        for folder in folders:
            self.assertEqual((folder / "worktree/a").read_text(), "dirty")

    def test_linked_worktree(self):
        linked = self.tmp / "linked"
        self.run_git("worktree", "add", "--detach", str(linked), "HEAD")
        (linked / "a").write_text("other")
        folder = self.hook("git restore a", cwd=linked)
        self.assertEqual((folder / "worktree/a").read_text(), "other")
        self.assertFalse(self.base.exists())

    def test_retention(self):
        (self.root / "a").write_text("dirty")
        folder = self.hook("git restore .")
        old = self.base / "20200101-000000"
        old.mkdir()
        now = time.time()
        with (
            mock.patch.object(retention, "LIMIT", 1),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            retention.maintain(self.base, now + retention.WEEK - 5)
            self.assertIn("1 GB", err.getvalue())
        self.assertTrue(folder.exists())
        retention.maintain(self.base, now + retention.WEEK)
        self.assertFalse(folder.exists())
        self.assertTrue(old.exists())

    def test_failure(self):
        (self.root / "a").write_text("dirty")
        for error in (OSError(28, "disk full"), TimeoutError()):
            with (
                mock.patch.object(backup, "copy_item", side_effect=error),
                self.assertRaises(OSError),
            ):
                backup.snapshot(parse("git restore .", self.root), "git restore .")
        self.assertEqual(list(retention.snapshots(self.base)), [])
        folder = self.hook("git restore .")
        (folder / "worktree/a").write_text("corrupt")
        self.cli(
            "restore", folder.name, "--output", str(self.tmp / "out"), "a", fail=True
        )
        self.assertFalse((self.tmp / "out/a").exists())

    def test_scope(self):
        for cmd in [
            "git clean -fdx",
            "git clean -fffd",
            "git restore . && git clean -fd",
            "git reset --hard badref",
        ]:
            self.hook(cmd, deny=True)
        for cmd in [
            'git commit -m "restore stuff"',
            "git status",
            "git checkout -b new-branch",
            'git commit -m "docs: git restore; git reset --hard"',
            'echo "git clean -fd" && git status',
            "git checkout -q HEAD",
            "git clean -nd",
            "git restore a",
        ]:
            self.assertIsNone(self.hook(cmd))
        self.assertFalse(self.base.exists())

    def test_restore_quoted(self):
        name = "中文 & text.txt"
        file = self.root / name
        file.write_text("initial")
        self.run_git("add", name)
        self.run_git("commit", "-qm", "base")
        for verb in ("checkout", "restore"):
            file.write_text("changed")
            folder = self.hook(f'git {verb} -- "{name}"')
            self.run_git(verb, "--", name)
            self.assertEqual(file.read_text(), "initial")
            self.assertEqual((folder / "worktree" / name).read_text(), "changed")
        self.assertEqual(len(list(retention.snapshots(self.base))), 2)

    def test_save_only(self):
        (self.root / "a").write_text("saved")
        path = Path(os.fsdecode(self.cli("save", "git reset --hard")).strip())
        self.assertEqual((path / "worktree/a").read_text(), "saved")
        self.assertEqual((self.root / "a").read_text(), "saved")

    def test_deleted_and_cancelled(self):
        a = self.root / "a"
        a.write_text("staged")
        self.run_git("add", "a")
        a.write_text("original")
        folder = self.hook("git restore --staged a")
        self.assertEqual((folder / "index/a").read_text(), "staged")
        a.unlink()
        folder = self.hook("git reset --hard")
        self.assertEqual(retention.manifest(folder)["items"]["a"]["type"], "absent")

    def test_timeout(self):
        # Execute the same parent/worker boundary with an unresponsive Git.
        script = self.tmp / "git"
        script.write_text("#!/bin/sh\nexec sleep 20\n")
        script.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=str(self.tmp) + ":" + os.environ["PATH"]):
            start = time.monotonic()
            self.hook("git reset --hard", deny=True)
            self.assertLess(time.monotonic() - start, 10)

    def test_untrusted_storage(self):
        self.base.symlink_to(self.tmp)
        self.hook("git clean -fd", deny=True)

    def test_ignore_flag(self):
        self.run_git("update-index", "--assume-unchanged", "a")
        self.hook("git reset --hard", deny=True)


if __name__ == "__main__":
    unittest.main()
