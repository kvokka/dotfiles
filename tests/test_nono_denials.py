"""Run nono-denials on the lines of a bpftrace that is played here. The kernel's side needs a real one."""

import os
import runpy
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "linux/dot-config/docker-compose/local-dev/nono-denials"
# Two refusals whose lines arrive mixed, the line of a minute, and one of a process cg-cmd does not know.
REPORT = """\
D 1 41 4 999:1 python3
N 1 key
D 2 42 100 999:1 zsh
N 2 folder
N 1 .secret
E 2 -13 1
E 1 -13 2
-
D 3 77 4 999:1 tool with spaces
N 3 name with spaces
E 3 -13 1
"""


class NonoDenials(unittest.TestCase):
    def replay(self, home, report):
        sudo = home / "sudo"
        sudo.write_text(f"#!/bin/sh\ncat <<'END'\n{report}END\n")
        sudo.chmod(0o755)
        ended = subprocess.run([sys.executable, SCRIPT], timeout=5, capture_output=True,
                               env={"HOME": str(home), "PATH": f"{home}:{os.environ['PATH']}"})
        # The daemon exits nonzero so pitchfork restarts it when the observer ends.
        self.assertEqual((ended.returncode, ended.stderr), (1, b""))
        return (home / ".local/state/nono-denials/denials.log").read_text().splitlines()

    def test_runtime_probes_leave_other_refusals_and_keep_the_active_inode(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            state = home / ".local/state/nono-denials"
            state.mkdir(parents=True)
            log = state / "denials.log"
            previous = b"x" * ((5 << 20) + 1)
            log.write_bytes(previous)
            inode = log.stat().st_ino
            events = [
                ("bun", 8, "/"), ("bun", 8, "/home"), ("bun", 8, home), ("bun", 8, home / ".t3"),
                ("zsh", 8, home / ".t3"), ("libuv-worker", 8, home / ".t3/userdata"),
                ("node-MainThread", 256, "/proc/123"), ("node-MainThread", 2, "/proc/123/comm"),
                ("ng", 4, "/sys/fs/cgroup/container/sample/cpu.max"),
                ("bun", 8, home / ".ssh"), ("ls", 8, home), ("zsh", 4, home / ".t3"),
                ("bun", 8, home / ".t3/userdata"), ("bun", 4, home / ".t3"), ("ls", 8, home / ".t3"),
                ("node-MainThread", 2, "/proc/123/other"), ("python", 2, "/proc/123/comm"),
                ("ng", 4, "/sys/fs/cgroup/container/sample/memory.max"),
            ]
            report = ""
            for i, (program, access, path) in enumerate(events):
                report += f"D {i} 99 {access:x} 999:1 {program}\n"
                report += "".join(f"N {i} {name}\n" for name in reversed(Path(path).parts[1:]))
                report += f"E {i} -13 {len(Path(path).parts) - 1}\n"
            paths = [line.partition("  (in ")[0].split()[-1] for line in self.replay(home, report)]
            self.assertEqual(paths, ["~/.ssh", "~", "~/.t3", "~/.t3/userdata", "~/.t3", "~/.t3",
                                     "/proc/123/other", "/proc/123/comm",
                                     "/sys/fs/cgroup/container/sample/memory.max"])
            self.assertEqual(log.stat().st_ino, inode)
            self.assertEqual((state / "denials.log.1").read_bytes(), previous)

    def test_deploy_restarts_only_the_running_collector(self):
        config = SCRIPT.parents[4] / "home/dot-config/mise/config.devcontainer.toml"
        target = "~/.config/docker-compose/local-dev/nono-denials"
        reload = tomllib.loads(config.read_text())["history"]["reload"][target]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            deployed = home / target[2:]
            deployed.parent.mkdir(parents=True)
            deployed.write_bytes(SCRIPT.read_bytes())
            deployed.chmod(0o755)
            (home / ".local/state/nono-denials").mkdir(parents=True)
            pitchfork = home / "pitchfork"
            pitchfork.write_text("""#!/bin/sh
case "$*" in
  'list --project --status running --json') echo "$RUNNING";;
  'restart --quiet test/nono-denials') echo restarted;;
  *) exit 2;;
esac
""")
            pitchfork.chmod(0o755)
            for running, expected in [('[]', ''), ('[{"id":"test/nono-denials","name":"nono-denials"}]', 'restarted')]:
                result = subprocess.run(["sh", "-c", reload], timeout=5, capture_output=True, text=True,
                                        env={"HOME": tmp, "PATH": f"{home}:{os.environ['PATH']}", "RUNNING": running})
                self.assertEqual((result.returncode, result.stdout.strip()), (0, expected), result.stderr)

    def test_only_complete_permission_failures_reach_the_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            # The same thread can open an existing pipe with O_CREAT, then fail a real create.
            # Another thread of the same session interleaves a read. A lost path component
            # must never turn the remaining names into a plausible but unrelated path.
            report = """D 11 41 100 999:1 python3
N 11 fd
N 11 11
N 11 proc
D 12 41 4 999:1 python3
N 12 private
E 11 5 3
D 11 41 100 999:1 python3
N 11 protected
E 12 -13 1
E 11 -1 1
D 11 41 2000 999:1 mv
N 11 destination
E 11 -18 1
D 11 41 4 999:1 cat
N 11 missing
E 11 -2 1
D 12 41 4 999:1 cat
N 12 incomplete
E 12 -13 2
D 11 41 4 999:1 cat
N 11 unconfirmed
E 11
"""
            lines = self.replay(Path(tmp), report)
            self.assertEqual([line.split("  (in ")[0].split()[-1] for line in lines],
                             ["/private", "/protected", "/destination"])

    def test_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            above = "".join(f"N 4 {name}\n" for name in reversed(home.parts[1:]))  # `pwd -P` in ~/proj
            report = f"{REPORT}D 4 41 8 999:1 zsh\n{above}E 4 -13 {len(home.parts) - 1}\n"
            state = home / ".local/state/nono-denials"
            (state / "sessions").mkdir(parents=True)
            (state / "sessions/commands").write_text(
                f"41\tclaude\told\t/x\n42\tcodex\ttwo\t/work\n41\tclaude\tone\t{home}/proj\n"
            )
            lines = [line.split(None, 2)[2].split("  ") for line in self.replay(home, report)]
            self.assertEqual([[part.strip() for part in line if part.strip()] for line in lines], [
                ["codex", "zsh", "create in", "/folder", "(in /work, session two)"],
                ["claude", "python3", "read", "/.secret/key", "(in ~/proj, session one)"],
                ["-", "tool with spaces", "read", "/name with spaces", "(in -, session -)"],
            ])

    def test_only_claudes_repeated_writes_to_its_own_zero_filter_are_quiet(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            sessions = home / ".local/state/nono-denials/sessions"
            sessions.mkdir(parents=True)
            (sessions / "commands").write_text(
                "41\tclaude\tprotected\t/work\tcore=0\n42\tclaude\tother\t/work\n43\tcodex\tthird\t/work\n"
            )
            report = ""
            for n, (pid, target, program) in enumerate([
                (41, 41, "zsh"), (41, 41, "claude"), (41, 99, "zsh"), (41, 41, "other"),
                (42, 42, "zsh"), (43, 43, "zsh"), (44, 44, "zsh"),
            ]):
                report += f"D {n} {pid} 2 999:1 {program}\nN {n} coredump_filter\nN {n} {target}\nN {n} proc\nE {n} -13 3\n"
            lines = self.replay(home, report)
            self.assertEqual([line.split("session ")[-1] for line in lines],
                             ["protected)", "protected)", "other)", "third)", "-)"])
            self.assertIn("/proc/99/coredump_filter", lines[0])
            self.assertIn("other", lines[1])

    def test_path_is_the_one_of_the_container(self):
        seen_here = runpy.run_path(str(SCRIPT))["seen_here"]
        table = [("0:1", "/volumes/data/sub", "/srv/sub"), ("0:1", "/volumes/data", "/srv"), ("0:2", "/", "/")]
        for device, path, here in (
            ("0:1", "volumes/data/a/b", "/srv/a/b"),
            ("0:1", "volumes/data/sub/b", "/srv/sub/b"),
            ("0:1", "volumes/data", "/srv"),
            ("0:1", "volumes/database", "/volumes/database"),
            ("0:2", "etc/x", "/etc/x"),
        ):
            self.assertEqual(seen_here(device, path.split("/")[::-1], table), here)


if __name__ == "__main__":
    from runner import main
    main()
