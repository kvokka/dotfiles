"""Read a real mise daemon's logs through the interactive Landlock profile."""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from dotfiles import REPOSITORY, run_isolated

LINUX = REPOSITORY / "linux/dot-config"
LAUNCH = LINUX / "docker-compose/local-dev/cg-cmd"


@unittest.skipUnless(sys.platform == "linux", "Landlock is Linux only")
class PitchforkLogs(unittest.TestCase):
    def setUp(self):
        # The profile grants /tmp. Keep all data outside it and shorten only the supervisor's socket path.
        folder = tempfile.TemporaryDirectory(dir=REPOSITORY)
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
        self.env = {"HOME": folder.name, "PATH": os.environ["PATH"], "SHELL": "/bin/bash",
                    "MISE_CEILING_PATHS": folder.name, "NONO_NO_UPDATE_CHECK": "1", "XDG_RUNTIME_DIR": short.name}
        self.owner = self.env | {"PITCHFORK_STATE_DIR": str(alias)}
        profiles = self.home / ".config/nono/profiles"
        shutil.copytree(LINUX / "nono/profiles", profiles)
        # The installed binary normally lives in the owner's tool directory.
        profile = profiles / "agent-cmd.json"
        profile.write_text(profile.read_text().replace('"read_file": [', f'"read_file": ["{shutil.which("pitchfork")}",'))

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
        return run_isolated(args, cwd=self.home, env=self.owner, timeout=6, check=True).stdout

    def session(self, *args, coder=False):
        env = self.env | ({"NONO_PROFILE": "agent-cmd"} if coder else {})
        return run_isolated([LAUNCH, "--session", *args], cwd=self.project, env=env, timeout=5)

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
        stop = self.session("pitchfork", "stop", "sample")
        self.assertIn("Supervisor is not running", stop.stderr)
        self.assertIn("Status: running", self.control("pitchfork", "status", "sample"))
        registry = self.home / ".config/pitchfork/registry.toml"
        for path in (registry, self.state / "logs/logs.db"):
            self.assertIn("Permission denied", self.session("sh", "-c", 'echo x >> "$1"', "test", path).stderr)
            self.assertIn("Permission denied", self.session("cat", path, coder=True).stderr)
        self.assertIn("Permission denied", self.session("cat", self.state / "state.toml").stderr)
        denied = self.session(*logs, coder=True)
        self.assertNotEqual(denied.returncode, 0)
        self.assertNotIn("sample-ready", denied.stdout)

    def test_redirected_log_directory_and_registry_cannot_grant_other_paths(self):
        for path in (self.state / "logs", self.home / ".config/pitchfork/registry.toml"):
            with self.subTest(path=path):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(self.home if path.name == "logs" else self.home / ".private")
                result = self.session("true")
                path.unlink()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("symlink", result.stderr)


if __name__ == "__main__":
    from runner import main
    main()
