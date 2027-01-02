"""A disk guard with folders, processes and cgroups of its own, for the suites that test it."""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "linux/dot-config/docker-compose/local-dev/disk-guard"
FIRST, SECOND = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
MB = 10**6


@unittest.skipUnless(sys.platform == "linux", "disk-guard reads /proc and cgroups")
class GuardCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        loader = importlib.machinery.SourceFileLoader("disk_guard", str(SCRIPT))
        self.guard = importlib.util.module_from_spec(importlib.util.spec_from_loader("disk_guard", loader))
        # Whatever the guard finds from the home is this test's own: a path it gains later too.
        self.home = self.root / "home"
        with (mock.patch.object(sys, "dont_write_bytecode", True), mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]),
              mock.patch.dict(os.environ, HOME=str(self.home)), mock.patch.dict(sys.modules)):
            sys.modules.pop("disk_guard_use", None)
            loader.exec_module(self.guard)
            self.use = sys.modules["disk_guard_use"]
        self.tmp, self.cgroup = self.root / "tmp", self.root / "cgroup"
        self.guard.TMP, self.guard.AGENTS, self.guard.CGROUP = self.tmp, self.tmp / "agents", self.cgroup
        # The processes of this test alone. Its clock started in 1970, so that none of them starts beside a file.
        self.proc = self.guard.PROC = self.use.PROC = self.root / "proc"
        self.proc.mkdir()
        (self.proc / "net").symlink_to("/proc/net")
        (self.proc / "stat").write_text("btime 0\n")
        self.show(os.getpid())
        for name, value in vars(self.guard).items():
            if name.isupper() and isinstance(value, Path):
                self.assertTrue(value.is_relative_to(self.root), f"{name} is not of this test: {value}")
        for folder in (self.tmp / "agents", self.cgroup / "cmd", self.guard.STATE):
            folder.mkdir(parents=True)
        self.log = StringIO()
        self.reports = self.pager()

    def pager(self):
        """A pager in the home, and what reads the reports it got."""
        reports = self.root / "reports"
        self.guard.PAGER.parent.mkdir(parents=True)
        self.guard.PAGER.write_text(f"#!/bin/sh\n(IFS='|'; echo \"$*\") >> '{reports}'\n")
        self.guard.PAGER.chmod(0o755)
        return lambda: reports.read_text().splitlines() if reports.exists() else []

    def show(self, pid):
        (self.proc / str(pid)).symlink_to(f"/proc/{pid}")

    def tree(self, name, size=5000):
        folder = self.tmp / name
        (folder / "sub").mkdir(parents=True)
        (folder / "sub/file").write_text("x" * size)
        return folder

    def start(self, *args, **options):
        process = subprocess.Popen(args, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, **options)
        self.addCleanup(process.communicate)
        self.addCleanup(process.kill)
        self.show(process.pid)
        return process

    def clean(self, hours_later, unused=24, **options):
        now = time.time() + hours_later * 3600
        with mock.patch.object(self.guard.time, "time", lambda: now), redirect_stdout(self.log):
            self.guard.clean(unused * 3600, **options)
