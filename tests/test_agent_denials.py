"""Run agent-denials on the lines of a bpftrace that is played here. The kernel's side needs a real one."""

import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from dotfiles import REPOSITORY, kill

SOURCE = REPOSITORY / "linux/dot-config/docker-compose/local-dev"
SESSION = "11111111-1111-4111-8111-111111111111"


@unittest.skipUnless(sys.platform == "linux", "the collector reads /proc")
class AgentDenials(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        local = self.home / ".config/docker-compose/local-dev"
        local.mkdir(parents=True)
        for name in ("agent-denials", "sandbox.toml"):
            (local / name).write_bytes((SOURCE / name).read_bytes())
        self.script = local / "agent-denials"
        self.state = self.home / ".local/state/agent-sandbox"
        # What agent-sandbox leaves for a hidden folder.
        self.mask = self.state / "hidden" / str(self.home / ".secrets").replace("/", "%")
        self.mask.mkdir(parents=True)
        self.tools = self.home / ".local/bin"
        self.tools.mkdir(parents=True)

    def event(self, thread, action, inode, group, *chain):
        lines = [f"D {thread} {action} {inode} {group}", *(f"A {thread} {pid} {comm}" for pid, comm in chain), f"E {thread}"]
        return "\n".join(lines) + "\n"

    def replay(self, report):
        sudo = self.home / "sudo"
        sudo.write_text(f"#!/bin/sh\ncat <<'END'\n{report}END\n")
        sudo.chmod(0o755)
        ended = subprocess.run([sys.executable, self.script], timeout=5, capture_output=True,
                               env={"HOME": str(self.home), "PATH": f"{self.home}:{os.environ['PATH']}"})
        # The daemon exits nonzero so pitchfork restarts it when the observer ends.
        self.assertEqual((ended.returncode, ended.stderr), (1, b""))
        log = self.state / "denials.log"
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)
        return [re.split("  +", line)[1:] for line in log.read_text().splitlines()]

    def process(self, *args, **env):
        process = subprocess.Popen(["sh", "-c", "sleep 60; :", *args], env={"PATH": os.environ["PATH"]} | env, start_new_session=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(kill, process)
        return process.pid

    def test_each_attempt_names_the_provider_and_the_session(self):
        hidden, tools = self.mask.stat().st_ino, self.tools.stat().st_ino
        gone = 2**22 + 1  # above the highest pid
        command, main = f"5-6-{SESSION}", "main"
        client, orphan = self.process(T3CODE_THREAD_ID="thread"), self.process(CODEX_THREAD_ID=SESSION)
        terminal, other = self.process(T3CODE_THREAD_ID="thread"), self.process()
        personal = self.process()
        sessions = self.home / ".claude/sessions"
        sessions.mkdir(parents=True)
        (sessions / f"{personal}.json").write_text(json.dumps({"pid": personal, "sessionId": SESSION}))
        report = "".join((
            self.event(1, "open", hidden, command, (gone, "cat"), (gone, "bash"), (client, "claude"), (1, "tini")),
            self.event(2, "write", tools, command, (gone, "tool with spaces"), (client, "codex"), (1, "tini")),
            # A native tool of the client.
            self.event(3, "open", hidden, main, (client, "claude"), (1, "tini")),
            self.event(4, "open", hidden, main, (other, "codex"), (1, "tini")),
            self.event(9, "open", hidden, main, (personal, "claude"), (1, "tini")),
            # Its client has ended.
            self.event(5, "open", hidden, main, (orphan, "sleep"), (1, "tini")),
            self.event(6, "open", hidden, command, (gone, "sleep"), (1, "tini")),
            self.event(7, "open", hidden, main, (terminal, "sleep"), (1, "tini")),
            self.event(8, "open", hidden, main, (gone + 1, "sleep"), (1, "tini")),
        ))
        secrets, session = "~/.secrets", f"(session {SESSION})"
        self.assertEqual(self.replay(report), [
            ["claude", "cat", "open", secrets, session],
            ["codex", "tool with spaces", "write", "~/.local/bin", session],
            ["claude", "claude", "open", secrets, "(T3 thread thread)"],
            ["codex", "codex", "open", secrets, f"(client PID {other})"],
            ["claude", "claude", "open", secrets, session],
            ["codex", "sleep", "open", secrets, session],
            ["unknown", "sleep", "open", secrets, session],
            ["terminal", "sleep", "open", secrets, "(T3 thread thread)"],
            ["unknown", "sleep", "open", secrets, f"(PID {gone + 1})"],
        ])

    def test_the_shell_hook_of_mise_stays_out_and_a_restart_does_not(self):
        hook, restart = self.process("pitchfork", "project", "enter", "."), self.process("pitchfork", "restart", "t3")
        supervisor = self.process("pitchfork", "supervisor", "run")
        chains = ([(hook, "pitchfork")], [(supervisor, "pitchfork"), (hook, "pitchfork")], [(restart, "pitchfork")])
        report = "".join(self.event(n, "open", self.mask.stat().st_ino, "main", *chain, (1, "tini"))
                         for n, chain in enumerate(chains))
        self.assertEqual([line[-1] for line in self.replay(report)], [f"(PID {restart})"])

    def test_repeats_other_files_and_lost_lines_stay_out(self):
        hidden = self.mask.stat().st_ino
        unrelated = self.home.stat().st_ino
        one, two = (self.event(thread, "open", hidden, "main", (pid, "cat"), (1, "tini")) for thread, pid in ((1, 41), (2, 42)))
        # The lines of two threads arrive mixed.
        mixed = "\n".join(line for pair in zip(one.splitlines(), two.splitlines()) for line in pair) + "\n"
        report = mixed + one + self.event(3, "write", unrelated, "main", (43, "cat"), (1, "tini")) + "A 9 1 lost\nE 9\n"
        self.assertEqual([line[-1] for line in self.replay(report)], ["(PID 41)", "(PID 42)"])

    def test_a_full_log_is_set_aside(self):
        log = self.state / "denials.log"
        log.touch(mode=0o600)
        log.write_bytes(b"x" * ((5 << 20) + 1))
        lines = self.replay(self.event(1, "open", self.mask.stat().st_ino, "main", (41, "cat")))
        self.assertEqual(len(lines), 1)
        self.assertEqual((self.state / "denials.log.1").stat().st_size, (5 << 20) + 1)

    def test_deploy_restarts_only_the_running_collector(self):
        config = tomllib.loads((REPOSITORY / "home/dot-config/mise/config.devcontainer.toml").read_text())
        target = "~/.config/docker-compose/local-dev/agent-denials"
        self.assertIn("agent-denials", config["daemons"])
        self.script.chmod(0o755)
        pitchfork = self.home / "pitchfork"
        pitchfork.write_text("""#!/bin/sh
case "$*" in
  'list --project --status running --json') echo "$RUNNING";;
  'restart --quiet test/agent-denials') echo restarted;;
  *) exit 2;;
esac
""")
        pitchfork.chmod(0o755)
        for running, expected in [('[]', ''), ('[{"id":"test/agent-denials","name":"agent-denials"}]', 'restarted')]:
            result = subprocess.run(["sh", "-c", config["history"]["reload"][target]], timeout=5, capture_output=True, text=True,
                                    env={"HOME": str(self.home), "PATH": f"{self.home}:{os.environ['PATH']}", "RUNNING": running})
            self.assertEqual((result.returncode, result.stdout.strip()), (0, expected), result.stderr)


if __name__ == "__main__":
    from runner import main
    main()
