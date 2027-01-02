"""Run cg-cmd in a home of its own, without the cgroup tree and with a stand-in for it."""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from dotfiles import kill, run_isolated

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "linux/dot-config/docker-compose/local-dev/cg-cmd"
TREE = "root=/sys/fs/cgroup/cmd\n"
SESSION = "11111111-1111-4111-8111-111111111111"


@unittest.skipUnless(sys.platform == "linux", "cg-cmd is Linux only")
class CgCmd(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "proj/work/sample"
        self.project.mkdir(parents=True)
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "SHELL": "/bin/bash"}
        code = SCRIPT.read_text()
        self.assertEqual(code.count(TREE), 1)
        agents = tempfile.TemporaryDirectory()
        self.addCleanup(agents.cleanup)
        self.agents = Path(agents.name)
        code = code.replace("/tmp/agents/", f"{self.agents}/")
        self.scripts = {}
        # Plain folders take the writes of the tree. The kernel's files are missing, so its report on stderr is void.
        (self.home / "tree").mkdir()
        for name, root in {"no tree": self.home / "none/cmd", "tree": self.home / "tree"}.items():
            script = self.home / f"cg-cmd {name}"
            script.write_text(code.replace(TREE, f"root='{root}'\n"))
            script.chmod(0o755)
            self.scripts[name] = script

    def run_in(self, script, command, stdin="", **env):
        return run_isolated([script, command], cwd=self.project, env=self.env | env, input=stdin, timeout=10)

    def test_command_arrives_whole(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                result = self.run_in(script, """printf '%s|' 'a  b' "it's" "\\$HOME"; cat; exit 7""", stdin="piped")
                self.assertEqual((result.stdout, result.returncode), ("a  b|it's|$HOME|piped", 7), result.stderr)

    def test_background_process_outlives_its_command_and_can_be_stopped(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                pid = int(self.run_in(script, "sleep 60 > /dev/null 2>&1 & echo $!").stdout)
                os.kill(pid, 0)
                self.assertEqual(self.run_in(script, f"kill {pid}").returncode, 0)

    def test_term_reaches_the_command(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                ready = self.project / "ready"
                child = subprocess.Popen(
                    [script, "trap 'echo stopped; exit 3' TERM; : > ready; while :; do sleep 0.1; done"],
                    cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                    start_new_session=True,
                )
                self.addCleanup(kill, child)
                deadline = time.monotonic() + 5
                while not ready.exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                child.send_signal(signal.SIGTERM)
                self.assertEqual((child.communicate(timeout=5)[0], child.returncode), ("stopped\n", 3))
                ready.unlink()

    def test_codex_command_gets_the_newest_installed_browser(self):
        shutil.copytree(REPO / "home/dot-config/mise", self.home / ".config/mise")
        # Load the installed environment without installing the owner's other tools.
        self.env.update(AGENT_CONTEXT="session", CODEX_TOOL_CALL_ID="sample", RUNNER_VERSION="1",
                        MISE_AUTO_INSTALL="false", MISE_OFFLINE="1", MISE_CEILING_PATHS=str(self.home))

        def install(path, answer, mode=0o755):
            browser = self.home / path
            browser.parent.mkdir(parents=True)
            browser.write_text(f"#!/bin/sh\necho {answer}\n")
            browser.chmod(mode)

        def started():
            result = self.run_in(self.scripts["no tree"], '"$HYPERFRAMES_BROWSER_PATH"')
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip()

        install(".agent-browser/browsers/chrome-100.0/chrome", "chrome")
        self.assertEqual(started(), "chrome")
        platform = {"aarch64": "linux-arm64", "x86_64": "linux64"}[os.uname().machine]
        for version, mode in (("100.9", 0o755), ("100.10", 0o755), ("100.11", 0o644)):
            install(f".t3/tools/chrome-headless-shell/{platform}/{version}/chrome-headless-shell", version, mode)
        self.assertEqual(started(), "100.10")

    def test_session_has_a_temporary_folder_of_its_own(self):
        own = str(self.agents / SESSION)
        for name, script in self.scripts.items():
            with self.subTest(name):
                def tmpdir(**env):
                    return self.run_in(script, 'echo "$TMPDIR"', **env).stdout.strip()
                self.assertEqual(tmpdir(CLAUDE_CODE_SESSION_ID=SESSION), own)
                self.assertEqual(tmpdir(CODEX_THREAD_ID=SESSION), own)
                made = self.run_in(script, "mktemp -d", CLAUDE_CODE_SESSION_ID=SESSION)
                self.assertEqual(Path(made.stdout.strip()).parent, Path(own), made.stderr)
                for env in ({}, {"CLAUDE_CODE_SESSION_ID": "../escape"},
                            {"CLAUDE_CODE_SESSION_ID": SESSION, "CLAUDE_PLUGIN_ROOT": "/plugin"}):
                    self.assertNotIn(str(self.agents), tmpdir(**env))
        self.assertEqual([path.name for path in self.agents.iterdir()], [SESSION])

    def test_disk_guard_finds_the_session_and_its_reason_is_reported(self):
        script = self.scripts["tree"]
        killed = self.home / ".local/state/disk-guard/killed"
        killed.mkdir(parents=True)
        # The command plays disk-guard: it leaves the reason under the name of its own cgroup.
        play = f"cd '{self.home}/tree' && echo * && echo 'the disk is full' > ~/.local/state/disk-guard/killed/$(echo *); exit 137"
        result = self.run_in(script, play, CLAUDE_CODE_SESSION_ID=SESSION)
        self.assertRegex(result.stdout, rf"^\d+-\d+-{SESSION}\n$")
        self.assertIn("cg-cmd: this command was killed: the disk is full\n", result.stderr)
        self.assertEqual(result.returncode, 137)
        self.assertEqual(list(killed.iterdir()), [])


if __name__ == "__main__":
    from runner import main
    main()
