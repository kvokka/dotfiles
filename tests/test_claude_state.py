"""Deploy Claude's state and write it with the bare client and both Landlock profiles."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from dotfiles import Dotfiles, REPOSITORY, run_isolated


@unittest.skipUnless(sys.platform == "linux", "The Linux bootstrap configures Claude")
class ClaudeState(unittest.TestCase):
    def setUp(self):
        # Outside /tmp, which the profiles open for writing.
        folder = tempfile.TemporaryDirectory(dir=REPOSITORY)
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.project = self.home / "proj/work/o/sample"
        self.project.mkdir(parents=True)
        self.dot = Dotfiles(self.home)
        self.dot.env["MISE_CEILING_PATHS"] = folder.name
        self.launcher = self.home / ".config/docker-compose/local-dev/cg-cmd"
        self.env = {"HOME": folder.name, "PATH": os.environ["PATH"], "SHELL": "/bin/bash",
                    "NONO_NO_UPDATE_CHECK": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
        self.link = self.home / ".claude.json"
        self.state = self.home / ".claude/.config.json"
        self.previous = self.state.with_name(".claude.json")

    def deploy(self, fails=False):
        result = run_isolated(["mise", "dot", "apply", "--yes", self.launcher, self.home / ".config/nono"],
                              cwd=self.home, env=self.dot.env, timeout=6)
        if fails:
            self.assertNotEqual(result.returncode, 0, result.stderr)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.link.is_symlink())
        self.assertTrue(self.link.samefile(self.state))
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)

    def test_all_clients_write_the_same_file_and_keep_the_link(self):
        self.link.write_text(json.dumps({"numStartups": 42, "sample": "x" * 100000}))
        self.deploy()
        # The real client normally lives in the user's tools directory.
        profile = self.home / ".config/nono/profiles/agent-cmd.json"
        profile.write_text(profile.read_text().replace('"read_file": [', f'"read_file": ["{shutil.which("claude")}",'))
        saved = set()
        for name in ("bare", "chat", "coder", "bare-again"):
            # A local entry changes the user file deterministically. No server starts.
            command = ["claude", "mcp", "add", "--scope", "user", name, "--", "echo", "sample"]
            if name in ("chat", "coder"):
                command = [self.launcher, "--session", *command]
            env = self.env | ({"NONO_PROFILE": "agent-cmd"} if name == "coder" else {})
            result = run_isolated(command, cwd=self.project, timeout=4, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(str(self.state), result.stdout)
            saved.add(name)
            config = json.loads(self.link.read_text())
            self.assertEqual(config["numStartups"], 42)
            self.assertEqual(set(config["mcpServers"]), saved)
            self.assertTrue(self.link.is_symlink() and self.link.samefile(self.state))
        denied = run_isolated([self.launcher, "--session", "sh", "-c", 'echo x > "$HOME/unrelated"'],
                              cwd=self.project, env=self.env, timeout=5)
        self.assertIn("Permission denied", denied.stderr)
        self.assertFalse((self.home / "unrelated").exists())

    def test_fresh_home_and_repeat_deployment(self):
        self.deploy()
        self.assertEqual(json.loads(self.state.read_text()), {})
        self.state.write_text('{"numStartups": 7}')
        inodes = self.link.lstat().st_ino, self.state.stat().st_ino
        self.deploy()
        self.assertEqual((self.link.lstat().st_ino, self.state.stat().st_ino), inodes)
        self.assertEqual(self.link.read_text(), '{"numStartups": 7}')

    def test_existing_state_and_missing_link(self):
        self.state.parent.mkdir()
        self.state.write_text('{"numStartups": 9}')
        self.deploy()
        self.assertEqual(self.link.read_text(), '{"numStartups": 9}')

    def test_matching_copies_converge_on_the_existing_state(self):
        self.state.parent.mkdir()
        for path in (self.link, self.previous, self.state):
            path.write_text('{"numStartups": 3}')
        inode = self.state.stat().st_ino
        self.deploy()
        self.assertEqual(self.state.stat().st_ino, inode)
        self.assertTrue(self.previous.is_symlink() and self.previous.samefile(self.state))
        self.state.write_text('{"numStartups": 4}')
        self.deploy()
        self.assertEqual(self.previous.read_text(), self.link.read_text())

    def test_previous_launcher_copy(self):
        self.previous.parent.mkdir()
        self.previous.write_text('{"numStartups": 8}')
        self.deploy()
        self.assertEqual(self.link.read_text(), '{"numStartups": 8}')
        self.assertTrue(self.previous.samefile(self.state))

    def test_different_copies_stop_before_replacement(self):
        self.state.parent.mkdir()
        self.link.write_text('{"sample":"first"}')
        for other in (self.state, self.previous):
            with self.subTest(path=other):
                other.write_text('{"sample":"second"}')
                error = self.deploy(fails=True)
                self.assertIn("differ", error)
                self.assertNotIn('"sample"', error)
                self.assertFalse(self.link.is_symlink())
                self.assertEqual(self.link.read_text(), '{"sample":"first"}')
                self.assertEqual(other.read_text(), '{"sample":"second"}')
                other.unlink()

    def test_no_redirect_to_another_file_or_directory(self):
        unrelated = self.project / "private"
        unrelated.write_text("private")
        self.link.symlink_to(unrelated)
        self.assertIn("symlink", self.deploy(fails=True))
        self.assertTrue(self.link.samefile(unrelated))
        self.link.unlink()
        self.state.symlink_to(unrelated)
        self.assertIn("symlink", self.deploy(fails=True))
        self.state.unlink()
        self.state.parent.rmdir()
        self.state.parent.symlink_to(self.project)
        self.assertIn("symlink", self.deploy(fails=True))
        self.assertFalse(self.state.exists())
        self.assertEqual(unrelated.read_text(), "private")


if __name__ == "__main__":
    from runner import main
    main()
