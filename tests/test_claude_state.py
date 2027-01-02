"""Run Claude's local configuration writer under both session profiles, without signing in."""

import concurrent.futures
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from dotfiles import REPOSITORY, run_isolated

LINUX = REPOSITORY / "linux/dot-config"


@unittest.skipUnless(sys.platform == "linux", "Landlock is Linux only")
class ClaudeState(unittest.TestCase):
    def setUp(self):
        # Outside /tmp, which the profiles open for writing.
        folder = tempfile.TemporaryDirectory(dir=REPOSITORY)
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.project = self.home / "proj/work/o/sample"
        self.project.mkdir(parents=True)
        self.launcher = self.home / ".config/docker-compose/local-dev/cg-cmd"
        self.launcher.parent.mkdir(parents=True)
        shutil.copy(LINUX / "docker-compose/local-dev/cg-cmd", self.launcher)
        profiles = self.home / ".config/nono/profiles"
        shutil.copytree(LINUX / "nono/profiles", profiles)
        # The real client normally lives in the user's tools directory.
        profile = profiles / "agent-cmd.json"
        profile.write_text(profile.read_text().replace('"read_file": [', f'"read_file": ["{shutil.which("claude")}",'))
        self.env = {"HOME": folder.name, "PATH": os.environ["PATH"], "SHELL": "/bin/bash",
                    "NONO_NO_UPDATE_CHECK": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
        self.old = self.home / ".claude.json"
        self.state = self.home / ".claude/.claude.json"

    def session(self, *args, coder=False):
        return run_isolated([self.launcher, "--session", *args], cwd=self.project, timeout=6,
                            env=self.env | ({"NONO_PROFILE": "agent-cmd"} if coder else {}))

    def save(self, name, coder=False):
        # A local entry changes the user file deterministically. No server starts.
        result = self.session("claude", "mcp", "add", "--scope", "user", name, "--", "echo", "sample", coder=coder)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_first_run_can_save_without_home_write_access(self):
        self.save("first", coder=True)
        self.assertIn("first", json.loads(self.state.read_text())["mcpServers"])
        self.assertFalse(self.old.exists())
        denied = self.session("sh", "-c", 'echo x > "$HOME/unrelated"')
        self.assertIn("Permission denied", denied.stderr)
        self.assertFalse((self.home / "unrelated").exists())

    def test_both_profiles_share_the_import_and_keep_the_original(self):
        original = json.dumps({"numStartups": 42, "sample": "x" * 100000})
        self.old.write_text(original)
        self.save("chat")
        self.assertEqual(self.old.read_text(), original)
        self.assertEqual(self.state.stat().st_mode & 0o077, 0)
        self.save("coder", coder=True)
        saved = json.loads(self.state.read_text())
        self.assertEqual(saved["numStartups"], 42)
        self.assertEqual(set(saved["mcpServers"]), {"chat", "coder"})
        self.assertEqual(self.old.read_text(), original)
        denied = self.session("sh", "-c", 'echo x >> "$HOME/.claude.json"')
        self.assertIn("Permission denied", denied.stderr)
        self.assertEqual(self.old.read_text(), original)

    def test_parallel_launchers_see_the_complete_private_copy(self):
        # Stand in for the client to inspect the file before Claude can replace it.
        client = self.home / ".local/bin/claude"
        client.parent.mkdir(parents=True)
        client.write_text('#!/bin/sh\ncat "$CLAUDE_CONFIG_DIR/.claude.json"\n')
        client.chmod(0o755)
        original = json.dumps({"sample": "a" * 100000})
        self.old.write_text(original)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            launches = [pool.submit(self.session, client, coder=bool(i % 2)) for i in range(8)]
            for launch in launches:
                result = launch.result()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, original)
        self.assertEqual(self.state.stat().st_mode & 0o077, 0)
        self.assertEqual(list(self.state.parent.glob(".claude.json.*")), [])

    def test_import_refuses_a_link(self):
        source = self.project / "sample"
        source.write_text("{}")
        self.old.symlink_to(source)
        result = self.session("claude", "--version")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot import", result.stderr)
        self.assertFalse(self.state.exists())

    def test_existing_config_takes_precedence(self):
        self.state.parent.mkdir()
        legacy = self.state.with_name(".config.json")
        legacy.write_text('{"numStartups": 9}')
        self.old.write_text('{"numStartups": 17}')
        self.save("existing")
        self.assertEqual(json.loads(legacy.read_text())["numStartups"], 9)
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    from runner import main
    main()
