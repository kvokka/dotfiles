"""Deploy the guard into a private home with a real pitchfork supervisor and an empty substitute for /tmp."""

import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "linux/dot-config/docker-compose/local-dev/disk-guard"
CONFIG = ROOT / "home/dot-config/mise/config.devcontainer.toml"


@unittest.skipUnless(sys.platform == "linux", "disk-guard reads /proc and cgroups")
class Deployment(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir="/tmp")  # short enough for the supervisor's socket
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": str(self.home)}
        self.tmp = self.home / "tmp"
        self.tmp.mkdir()
        self.script = self.home / ".config/docker-compose/local-dev/disk-guard"
        self.script.parent.mkdir(parents=True)
        # None of the other processes here counts, and no start of one falls on that of a file.
        proc = self.home / "proc"
        proc.mkdir()
        (proc / "net").symlink_to("/proc/net")
        (proc / "stat").write_text("btime 0\n")
        self.code, self.module = SCRIPT.read_text(), SCRIPT.with_name("disk_guard_use.py").read_text()
        self.code = self.place(self.code, "TMP", "/tmp", self.tmp)
        self.code = self.place(self.code, "CGROUP", "/sys/fs/cgroup", self.home / "cgroup")
        self.module = self.place(self.module, "PROC", "/proc", proc)

    def place(self, code, name, original, path):
        assignment = f'{name} = Path("{original}")\n'
        self.assertEqual(code.count(assignment), 1)
        return code.replace(assignment, f"{name} = Path({str(path)!r})\n")

    def command(self, *args, include_stderr=False, **env):
        ended = subprocess.run(args, env=self.env | env, cwd=self.home, text=True, capture_output=True, timeout=10)
        self.assertEqual(ended.returncode, 0, ended.stdout + ended.stderr)
        return ended.stdout + ended.stderr if include_stderr else ended.stdout

    def test_dry_run_from_the_command_line(self):
        self.script.write_text(self.code)
        self.script.with_name("disk_guard_use.py").write_text(self.module)
        old = self.tmp / "old"
        old.mkdir()
        (old / "file").write_bytes(bytes(2 * 10**6))  # less than 1 MB would wait for a day
        self.assertIn(str(old), self.command(sys.executable, self.script, "--dry-run", "0"))
        self.assertTrue(old.exists())
        self.assertFalse((self.home / ".local/state/disk-guard").exists())

    def test_apply_reloads_the_running_guard_and_keeps_its_last_sweep(self):
        config = tomllib.loads(CONFIG.read_text())
        target = "~/.config/docker-compose/local-dev/disk-guard"
        beside = ".config/docker-compose/local-dev/disk_guard_use.py"
        run = config["daemons"]["disk-guard"]["run"]
        installed = self.home / ".config/mise"
        installed.mkdir()
        (installed / "config.toml").write_text(
            f'[settings]\nexperimental = true\n[daemons.disk-guard]\nrun = "{run}"\ndir = "~"\nauto = ["start"]\nready_delay = 1\n')
        # dotfiles-apply reads the new configuration from the checkout, even on the first upgrade.
        source = self.home / "checkout"
        source.mkdir()
        reloads = config.get("history", {}).get("reload", {})
        (source / "config.devcontainer.toml").write_text(
            f'[dotfiles]\n"{target}" = {{ source = "guard", mode = "copy" }}\n'
            f'"~/{beside}" = {{ source = "module", mode = "copy" }}\n[history.reload]\n'
            + "".join(f'{json.dumps(key)} = {json.dumps(value)}\n' for key, value in reloads.items()))
        guard = source / "guard"
        guard.write_text(self.code)
        guard.chmod(0o755)
        module = source / "module"
        module.write_text(self.module)
        state = self.home / ".local/state/disk-guard"
        state.mkdir(parents=True)
        # The old daemon logged the sweep but kept its clock only in memory.
        self.script.write_text("""#!/bin/sh
echo "severity=info event=cleaned what='/tmp'"
echo "severity=info event=cleaned what='npm'"
exec sleep 60
""")
        self.script.chmod(0o755)
        self.addCleanup(self.command, "pitchfork", "supervisor", "stop")
        self.addCleanup(self.command, "pitchfork", "stop", "disk-guard")
        self.command("mise", "hook-env", "--shell-pid", str(os.getpid()), "-s", "bash", "--force")
        self.command("pitchfork", "start", "disk-guard")

        def pid():
            return json.loads(self.command("pitchfork", "status", "disk-guard", "--json"))["pid"]

        def deploy():
            return self.command("mise", "dot", "apply", "--yes", str(self.script), str(self.home / beside), include_stderr=True,
                                MISE_CONFIG_DIR=str(source), MISE_ENV="devcontainer")

        before = pid()
        deploy()
        after = pid()
        self.assertTrue(after and after != before, "the old daemon still runs")
        self.assertTrue((state / "sessions").is_dir())
        logs = self.command("pitchfork", "logs", "disk-guard", "--raw")
        self.assertEqual(logs.count("event=cleaned what='/tmp'"), 1, logs)
        deploy()
        self.assertEqual(pid(), after)

        module.write_text(self.module + "\n# next deployment\n")
        deploy()
        self.assertNotEqual(pid(), after, "the old module still runs")

        # A sweep due at startup belongs in the daemon log alone.
        (state / "cleaned").write_text("0")
        guard.write_text(self.code + "\n# next deployment\n")
        output = deploy()
        logs = self.command("pitchfork", "logs", "disk-guard", "--raw")
        self.assertEqual(logs.count("event=cleaned what='/tmp'"), 2, logs)
        self.assertNotIn("event=cleaned", output)
        self.assertNotIn("pitchfork:", output)


if __name__ == "__main__":
    from runner import main
    main()
