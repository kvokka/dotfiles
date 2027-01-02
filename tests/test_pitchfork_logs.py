"""Read a real mise daemon's logs in the sandbox of a session."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

import sandbox
from dotfiles import run_isolated


@sandbox.needs_sandbox
class PitchforkLogs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.project = self.home / "proj/work/o/sample"
        self.project.mkdir(parents=True)
        self.state = self.home / ".local/state/pitchfork"
        self.state.mkdir(parents=True)
        short = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(short.cleanup)
        alias = Path(short.name) / "state"
        alias.symlink_to(self.state)
        self.env = {"HOME": folder.name, "PATH": os.environ["PATH"], "SHELL": "/bin/bash", "MISE_CEILING_PATHS": folder.name,
                    "XDG_RUNTIME_DIR": short.name, "PITCHFORK_STATE_DIR": str(alias)}
        sandbox.install(self.home)

    def start_pitchfork(self):
        config = self.home / ".config/mise/config.toml"
        config.parent.mkdir()
        config.write_text('[settings]\nexperimental = true\n[daemons.sample]\nrun = "echo sample-ready; exec sleep 60"\n'
                          'dir = "~"\nauto = ["start"]\nready_delay = 1\n')
        self.addCleanup(self.control, "pitchfork", "supervisor", "stop")
        self.addCleanup(self.control, "pitchfork", "stop", "sample")
        self.control("mise", "hook-env", "--shell-pid", str(os.getpid()), "-s", "bash", "--force")
        self.control("pitchfork", "start", "sample")

    def control(self, *args):
        return run_isolated(args, cwd=self.home, env=self.env, timeout=6, check=True).stdout

    def session(self, *args, coder=False):
        return sandbox.run(self.home, *args, coder=coder, cwd=self.project, env=self.env)

    def test_logs_are_read_only_and_the_owner_keeps_control(self):
        self.start_pitchfork()
        logs = ("pitchfork", "logs", "sample", "--raw", "-n", "1")
        self.assertEqual(self.control(*logs), "sample-ready\n")
        result = self.session(*logs)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "sample-ready\n", ""))
        clear = self.session(*logs, "--clear")
        self.assertNotEqual(clear.returncode, 0)
        self.assertIn("readonly", clear.stderr)
        self.assertEqual(self.control(*logs), "sample-ready\n")
        # The CLI would retry for seconds.
        connect = "import socket, sys; socket.socket(socket.AF_UNIX).connect(sys.argv[1])"
        socket = Path(self.env["PITCHFORK_STATE_DIR"]) / "sock/main.sock"
        self.assertTrue(socket.exists())
        self.assertIn("PermissionError", self.session(sys.executable, "-c", connect, socket).stderr)
        self.assertIn("Status: running", self.control("pitchfork", "status", "sample"))
        registry = self.home / ".config/pitchfork/registry.toml"
        for path in (registry, self.state / "logs/logs.db"):
            self.assertIn("Read-only file system", self.session("sh", "-c", 'echo x >> "$1"', "test", path).stderr)
        self.assertIn("Permission denied", self.session("cat", self.state / "logs/logs.db", coder=True).stderr)
        denied = self.session(*logs, coder=True)
        self.assertNotIn("sample-ready", denied.stdout + denied.stderr)


if __name__ == "__main__":
    from runner import main
    main()
