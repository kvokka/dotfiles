"""What disk-guard keeps because a running program needs it, with real processes and reads, and what it still removes."""

import os
import subprocess
import sys
import time
from contextlib import redirect_stdout
from unittest import mock

import sandbox
from disk_guard import FIRST, MB, SECOND, GuardCase

IDLE = "import sys; sys.stdin.read()"


class InUse(GuardCase):
    def fake(self, pid, started=0, cmdline=""):
        """A process of another user as the guard sees it: its arguments and its start, seconds after the boot."""
        process = self.proc / str(pid)
        (process / "fd").mkdir(parents=True)
        (process / "cmdline").write_text(cmdline)
        (process / "stat").write_text(f"{pid} (a) b) S {' '.join('0' * 18)} {started * os.sysconf('SC_CLK_TCK')} 0\n")
        for name in ("maps", "environ"):
            (process / name).touch()
            (process / name).chmod(0)
        (process / "fd").chmod(0)
        return process

    def left(self, *trees):
        return [tree.name for tree in trees if tree.exists()]

    def test_what_the_environment_of_a_process_names_stays_until_it_ends(self):
        # The proxy of the agents closes its certificate after writing it and hands the path to its clients.
        named = [self.tree(name) for name in ("ca.pem", "first", "with space", "last", "option", "json", "say 'hi'")]
        other = self.tree("ca")  # the start of a name alone is no use
        client = self.start(sys.executable, "-c", IDLE, env={
            "SSL_CERT_FILE": str(named[0]), "TOKEN": "synthetic-secret",
            "SEARCH": f"/usr/bin:{named[1]}/bin:{named[2]}/lib:{named[3]}", "FLAGS": f"-O2 -I{named[4]}/include",
            "SETTINGS": f'{{"folder":"{named[5]}"}}', "ODD": str(named[6]),
        })
        self.clean(25)
        self.assertEqual(self.left(*named, other), [tree.name for tree in named])
        client.communicate()
        self.clean(25)
        self.assertEqual(self.left(*named), [])
        self.assertNotIn("synthetic-secret", self.log.getvalue())

    def test_a_process_that_hides_its_files_still_shows_its_arguments(self):
        named, unknown = self.tree("named"), self.tree("unknown")
        self.fake(1, cmdline=f"daemon\0--config={named}/sub/file\0")
        self.clean(25)
        self.assertEqual(self.left(named, unknown), ["named"])

    @sandbox.needs_sandbox
    def test_an_agent_in_its_sandbox_hides_nothing_from_the_guard(self):
        named, works, unused = (self.tree(name) for name in ("named", "works", "unused"))
        launcher = sandbox.install(self.home)
        agent = self.start(launcher, sys.executable, "-c", f"print('ready', flush=True); {IDLE}", cwd=works,
                           env={"HOME": str(self.home), "PATH": os.environ["PATH"], "SSL_CERT_FILE": str(named / "sub/file")})
        self.assertEqual(agent.stdout.readline(), "ready\n")
        self.clean(25)
        self.assertEqual(self.left(named, works, unused), ["named", "works"])

    def test_what_a_running_process_made_at_its_start_stays(self):
        # Only its memory knows the path, and it may hide everything else.
        tree = self.tree("made")
        boot = int(time.time()) - 10**9
        (self.proc / "stat").write_text(f"btime {boot}\n")
        born = int(subprocess.check_output(["stat", "--format=%W", tree])) - boot
        for pid, started in ((1, born - 120), (2, born + 30)):
            self.fake(pid, started)
        self.clean(25, dry_run=True)
        self.assertIn(f"path='{tree}'", self.log.getvalue(), "one started long before it, one after it")
        owner = self.fake(3, born - 30)
        self.clean(25)
        self.assertTrue(tree.exists())
        owner.rename(self.proc / "ended")
        self.clean(25)
        self.assertFalse(tree.exists())

    def test_under_pressure_a_read_the_kernel_kept_to_itself_counts(self):
        # With `relatime` the kernel records the first read after a change and then none for a day.
        read, left = self.tree("read", 2 * MB), self.tree("left", 2 * MB)
        files = [tree / "sub/file" for tree in (read, left)]
        files[0].chmod(0o640)
        time.sleep(0.05)
        for file in files:
            file.read_bytes()
        before = [file.stat() for file in files]
        self.clean(4, unused=3, dry_run=True)
        self.assertEqual([file.stat().st_ctime_ns for file in files], [info.st_ctime_ns for info in before])
        self.clean(4, unused=3)
        self.assertEqual(self.left(read, left), ["read", "left"], "nobody can tell yet")
        self.assertIn("watched='2'", self.log.getvalue())
        self.assertEqual([(file.stat().st_mode, file.stat().st_mtime_ns) for file in files],
                         [(info.st_mode, info.st_mtime_ns) for info in before])
        time.sleep(0.05)
        files[0].read_bytes()
        self.clean(4, unused=3)
        self.assertEqual(self.left(read, left), ["read"])

    def test_without_pressure_a_file_waits_a_day_longer_after_a_read(self):
        tree = self.tree("read")
        file = tree / "sub/file"
        info = file.stat()
        os.utime(file, ns=(time.time_ns() + 10**9, info.st_mtime_ns))
        changed = file.stat().st_ctime_ns
        self.clean(47)
        self.assertEqual(file.stat().st_ctime_ns, changed, "it needs no change, as the kernel records the next read")
        self.clean(49)
        self.assertFalse(tree.exists())

    def test_what_gives_no_room_waits_its_day_even_under_pressure(self):
        small, big = self.tree("small"), self.tree("big", 2 * MB)
        self.clean(4, unused=3)
        self.assertEqual(self.left(small, big), ["small"])
        self.clean(25, unused=3)
        self.assertFalse(small.exists())

    def test_the_folder_of_a_session_stays_while_its_agent_runs(self):
        running, ended = (self.tree(f"claude-1/project/{session}") for session in (FIRST, SECOND))
        agent = self.start(sys.executable, "-c", IDLE, f"--resume={FIRST}")
        self.clean(25)
        self.assertEqual(self.left(running, ended), [FIRST])
        agent.communicate()
        self.clean(25)
        self.assertFalse(running.exists())

    def test_a_cache_from_which_a_program_runs_is_not_pruned(self):
        for tool in ("pnpm", "aube"):
            (self.home / ".local/share" / tool).mkdir(parents=True)
        for name in ("uv", "bun", "mise"):
            stub = self.root / name
            stub.write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.root}/calls"\n')
            stub.chmod(0o755)
        # Each shell has the programs of pnpm on its PATH. That is no use of the store.
        self.start(sys.executable, "-c", IDLE, str(self.home / ".cache/uv/archive-v0/a/bin/server"),
                   env={"PATH": f"{self.home}/.local/share/pnpm:/usr/bin"})
        self.start(sys.executable, "-c", IDLE, str(self.home / ".cache/aube/virtual-store/v1/b/index.js"))
        with mock.patch.dict(os.environ, PATH=f"{self.root}:/usr/bin:/bin"), redirect_stdout(self.log):
            self.guard.prune()
        self.assertEqual((self.root / "calls").read_text().splitlines(), [
            "bun pm cache prune", "mise latest --installed pnpm", "mise exec pnpm@latest -- pnpm store prune",
            "mise latest --installed aube"])
        self.assertEqual(self.log.getvalue().count("event=prune-postponed"), 3)


if __name__ == "__main__":
    from runner import main
    main()
