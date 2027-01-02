"""Limit the logs of real daemons of mise with the settings of the dotfiles and with disk-guard."""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from dotfiles import REPOSITORY

SCRIPT = REPOSITORY / "linux/dot-config/docker-compose/local-dev/disk-guard"
SETTINGS = REPOSITORY / "home/dot-config/pitchfork/config.toml"
CONFIG = REPOSITORY / "home/dot-config/mise/config.devcontainer.toml"
KEPT = tomllib.loads(SETTINGS.read_text())["settings"]["logs"]["line_retention"]
MB = 10**6


@unittest.skipUnless(sys.platform == "linux", "disk-guard reads /proc and cgroups")
class DaemonLogs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir="/tmp")  # short enough for the supervisor's socket
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": str(self.home),
                    "MISE_CEILING_PATHS": str(self.home), "PITCHFORK_INTERVAL": "1s"}

    def command(self, *args, **env):
        ended = subprocess.run(args, env=self.env | env, cwd=self.home, text=True, capture_output=True, timeout=10)
        self.assertEqual(ended.returncode, 0, ended.stdout + ended.stderr)
        return ended.stdout

    def start(self, **daemons):
        config = self.home / ".config/mise/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text("[settings]\nexperimental = true\n" + "".join(
            f'[daemons.{name}]\nrun = {json.dumps(run)}\ndir = "~"\nauto = ["start"]\nready_delay = 1\n'
            for name, run in daemons.items()))
        self.addCleanup(self.command, "pitchfork", "supervisor", "stop")
        self.command("mise", "hook-env", "--shell-pid", str(os.getpid()), "-s", "bash", "--force")
        for name in daemons:
            self.addCleanup(self.command, "pitchfork", "stop", name)
            self.command("pitchfork", "start", name)

    def lines(self, name):
        return self.command("pitchfork", "logs", name, "--raw").splitlines()

    def wait(self, reached):
        while not reached():  # the runner ends a test over its budget
            time.sleep(0.1)

    def load_guard(self):
        loader = importlib.machinery.SourceFileLoader("disk_guard", str(SCRIPT))
        guard = importlib.util.module_from_spec(importlib.util.spec_from_loader("disk_guard", loader))
        environment = mock.patch.dict(os.environ, self.env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        with mock.patch.object(sys, "dont_write_bytecode", True), mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            loader.exec_module(guard)
        guard.TMP, guard.CGROUP = self.home / "tmp", self.home / "cgroup"
        guard.AGENTS = guard.TMP / "agents"
        guard.AGENTS.mkdir(parents=True)
        guard.LOGS_FULL = 20 * MB
        self.reports = self.home / "reports"
        guard.PAGER = self.home / "pager"
        guard.PAGER.write_text(f"#!/bin/sh\necho \"$2 $3\" >> '{self.reports}'\n")
        guard.PAGER.chmod(0o755)
        return guard

    def tick(self, module, guard, log):
        with mock.patch.object(module, "used", lambda: 50), redirect_stdout(log):
            guard.tick()
            if guard.trimming:
                guard.trimming.exception(timeout=15)  # waits

    def test_a_daemon_that_floods_its_log_loses_it_and_goes_on(self):
        self.start(quiet="echo kept; exec sleep 60", loud="exec yes 'WARNING: a line of the usual length'")
        module, log = self.load_guard(), StringIO()
        guard = module.Guard()
        for _ in range(2):  # the pages freed by the first time are no longer counted
            self.wait(lambda: module.logged() > module.LOGS_FULL)
            self.tick(module, guard, log)
            self.assertLess(module.logged(), module.LOGS_FULL)
        self.assertEqual(log.getvalue().count("event=logs-cleared daemon="), 2, log.getvalue())
        self.assertEqual(log.getvalue().count("/loud'"), 2, log.getvalue())
        self.assertEqual(self.reports.read_text(), 2 * "LogsFlooded loud\n")
        self.assertEqual(self.lines("quiet"), ["kept"])
        self.assertIn("running", self.command("pitchfork", "status", "loud"))

    def test_without_room_for_the_deletion_the_guard_reports_and_waits_a_minute(self):
        self.start(loud="yes 'WARNING: a line of the usual length' | head -n 300000; exec sleep 60")
        module, log = self.load_guard(), StringIO()
        self.wait(lambda: module.logged() > module.LOGS_FULL)
        guard, clock = module.Guard(), time.time()
        room = SimpleNamespace(free=2.5 * module.logged())  # SQLite can need nearly that much
        with mock.patch.object(module.shutil, "disk_usage", lambda _: room), \
                mock.patch.object(module.time, "time", lambda: clock):
            for later in (0, 10, 59, 11):
                clock += later
                self.tick(module, guard, log)
        self.assertEqual(log.getvalue().count("event=logs-not-cleared"), 2, log.getvalue())
        self.assertNotIn("event=logs-cleared", log.getvalue())
        self.assertEqual(self.reports.read_text(), 2 * "LogsNotCleared pitchfork\n")
        self.assertGreater(module.logged(), module.LOGS_FULL)

    def test_a_supervisor_keeps_the_newest_lines_of_any_daemon(self):
        source = self.home / "checkout"
        source.mkdir()
        target = self.home / ".config/pitchfork/config.toml"
        (source / "pitchfork.toml").write_bytes(SETTINGS.read_bytes())
        reload = tomllib.loads(CONFIG.read_text())["history"]["reload"]["~/.config/pitchfork/config.toml"]
        (source / "config.toml").write_text(
            '[dotfiles]\n"~/.config/pitchfork/config.toml" = { source = "pitchfork.toml", mode = "copy" }\n'
            f'[history.reload]\n"~/.config/pitchfork/config.toml" = {json.dumps(reload)}\n')
        self.start(any=f"seq {KEPT + 500}; exec sleep 60")
        self.wait(lambda: self.lines("any")[-1:] == [str(KEPT + 500)])
        self.command("mise", "dot", "apply", "--yes", str(target), MISE_CONFIG_DIR=str(source))
        # The reload writes the file too. A difference would count as an edit made on the machine.
        self.assertEqual(target.read_bytes(), SETTINGS.read_bytes())
        # The first look at the logs comes with the start of the supervisor, the next an hour later.
        self.command("pitchfork", "stop", "any")
        self.command("pitchfork", "supervisor", "stop")
        self.command("pitchfork", "supervisor", "start")
        self.wait(lambda: len(self.lines("any")) <= KEPT)
        lines = self.lines("any")
        self.assertEqual((len(lines), lines[0], lines[-1]), (KEPT, "501", str(KEPT + 500)))


if __name__ == "__main__":
    from runner import main
    main()
