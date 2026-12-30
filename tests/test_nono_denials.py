"""Run nono-denials on the lines of a bpftrace that is played here. The kernel's side needs a real one."""

import os
import runpy
import subprocess
import sys
import tempfile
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
E 2
E 1
-
D 3 77 4 999:1 tool with spaces
N 3 name with spaces
E 3
"""


class NonoDenials(unittest.TestCase):
    def test_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            sudo = home / "bin/sudo"
            sudo.parent.mkdir()
            above = "".join(f"N 4 {name}\n" for name in reversed(home.parts[1:]))  # `pwd -P` in ~/proj
            report = f"{REPORT}D 4 41 8 999:1 zsh\n{above}E 4\n"
            sudo.write_text(f"#!/bin/sh\ncat <<'END'\n{report}END\n")
            sudo.chmod(0o755)
            state = home / ".local/state/nono-denials"
            (state / "sessions").mkdir(parents=True)
            (state / "sessions/commands").write_text(
                f"41\tclaude\told\t/x\n42\tcodex\ttwo\t/work\n41\tclaude\tone\t{home}/proj\n"
            )
            env = {"HOME": str(home), "PATH": f"{sudo.parent}:{os.environ['PATH']}"}
            ended = subprocess.run([sys.executable, SCRIPT], env=env, timeout=20)
            self.assertNotEqual(ended.returncode, 0)  # the daemon is started again when bpftrace ends
            lines = [line.split(None, 2)[2].split("  ") for line in (state / "denials.log").read_text().splitlines()]
            self.assertEqual([[part.strip() for part in line if part.strip()] for line in lines], [
                ["codex", "zsh", "create in", "/folder", "(in /work, session two)"],
                ["claude", "python3", "read", "/.secret/key", "(in ~/proj, session one)"],
                ["-", "tool with spaces", "read", "/name with spaces", "(in -, session -)"],
            ])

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
