"""Run disk-guard on folders, processes and cgroups of its own. Only the share of the disk in use is played."""

import errno
import importlib.machinery
import importlib.util
import mmap
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "linux/dot-config/docker-compose/local-dev/disk-guard"
FIRST, SECOND = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
MB = 10**6
# Writes the megabytes it is told on stdin, one line at a time, and says when each lot is done.
WRITER = """
import sys
with open(sys.argv[1], "wb") as file:
    for line in sys.stdin:
        file.write(bytes(int(line) * 10**6))
        file.flush()
        print("done", flush=True)
"""


@unittest.skipUnless(sys.platform == "linux", "disk-guard reads /proc and cgroups")
class DiskGuard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        loader = importlib.machinery.SourceFileLoader("disk_guard", str(SCRIPT))
        self.guard = importlib.util.module_from_spec(importlib.util.spec_from_loader("disk_guard", loader))
        # Whatever the guard finds from the home is this test's own: a path it gains later too.
        self.home = self.root / "home"
        with mock.patch.object(sys, "dont_write_bytecode", True), mock.patch.dict(os.environ, HOME=str(self.home)):
            loader.exec_module(self.guard)
        self.tmp, self.cgroup = self.root / "tmp", self.root / "cgroup"
        self.guard.TMP, self.guard.AGENTS, self.guard.CGROUP = self.tmp, self.tmp / "agents", self.cgroup
        for name, value in vars(self.guard).items():
            if name.isupper() and isinstance(value, Path):
                self.assertTrue(value.is_relative_to(self.root), f"{name} is not of this test: {value}")
        for folder in (self.tmp / "agents", self.cgroup / "cmd", self.guard.STATE):
            folder.mkdir(parents=True)
        self.log = StringIO()

    def tree(self, name):
        folder = self.tmp / name
        (folder / "sub").mkdir(parents=True)
        (folder / "sub/file").write_text("x" * 5000)
        return folder

    def start(self, *args, **options):
        process = subprocess.Popen(args, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, **options)
        self.addCleanup(process.communicate)
        self.addCleanup(process.kill)
        return process

    def clean(self, hours_later, unused=24, **options):
        now = time.time() + hours_later * 3600
        with mock.patch.object(self.guard.time, "time", lambda: now), redirect_stdout(self.log):
            self.guard.clean(unused * 3600, **options)

    def test_only_unused_folders_go_and_they_go_whole(self):
        gone = [self.tree(name) for name in ("old", "name with 'spaces'", f"agents/{FIRST}/old", f"claude-1/p/{FIRST}")]
        gone.append(self.tmp / "file")
        gone[-1].touch()
        gone.append(self.tmp / "agents" / SECOND)
        gone[-1].mkdir()
        locked = self.tree("read only")
        (locked / "sub").chmod(0o555)
        locked.chmod(0o555)
        gone.append(locked)
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "kept").touch()
        (self.tmp / "old/link").symlink_to(outside)

        kept = [self.tree(name) for name in ("partly", "cwd", "open", "argument", "in name", "claude-1/bundled-skills/2.0")]
        # TMPDIR of a command that runs, though nothing is in it.
        running = "33333333-3333-4333-8333-333333333333"
        kept.append(self.tmp / "agents" / running)
        kept[-1].mkdir()
        self.command(os.getpid(), f"1-1700000000-{running}")
        read = self.tree("read") / "sub/file"
        soon = time.time() + 7200
        for fresh in (self.tmp / "partly/fresh", self.tree(f"agents/{FIRST}/fresh") / "sub/file"):
            fresh.touch()
            os.utime(fresh, (soon, soon))
            kept.append(fresh)
        os.utime(read, (soon, read.stat().st_mtime))
        kept.append(read)
        idle = "import sys; sys.stdin.read()"
        self.start(sys.executable, "-c", idle, cwd=self.tmp / "cwd/sub")
        self.start(sys.executable, "-c", idle, str(self.tmp / "argument/sub"))
        self.start(sys.executable, "-c", idle, str(self.tmp / "in name/sub"))
        opened = (self.tmp / "open/sub/file").open()
        self.addCleanup(opened.close)
        mapped = self.tree("mapped") / "sub/file"
        with mapped.open("rb") as file:
            self.addCleanup(mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ, trackfd=False).close)
        kept.append(mapped)
        listening = socket.socket(socket.AF_UNIX)
        self.addCleanup(listening.close)
        kept.append(self.tree("socket") / "s")
        listening.bind(str(kept[-1]))

        self.clean(25, dry_run=True)
        self.assertTrue(all(path.exists() for path in gone))
        self.assertIn("event=would-clean", self.log.getvalue())
        self.clean(25)
        self.assertEqual([str(path) for path in gone if path.exists()], [])
        self.assertEqual([str(path) for path in kept if not path.exists()], [])
        for name in ("partly", "cwd", "open", "argument", "in name", "socket"):
            self.assertTrue((self.tmp / name / "sub/file").exists(), name)
        self.assertTrue((outside / "kept").exists())

    def test_listing_links_does_not_keep_a_tree_but_reading_the_model_does(self):
        cache, model, changed = (self.tree(f"agents/{FIRST}/{name}") for name in ("cache", "model", "changed"))
        soon = time.time() + 7200
        for tree in (cache, model, changed):
            link = tree / "link"
            link.symlink_to("sub/file")
            os.utime(link, (soon, soon if tree == changed else link.lstat().st_mtime), follow_symlinks=False)
        data = model / "sub/file"
        os.utime(data, (soon, data.stat().st_mtime))
        self.clean(25)
        self.assertFalse(cache.exists())
        self.assertTrue((model / "link").is_file())
        self.assertTrue((changed / "link").is_file())

    def test_a_folder_taken_up_during_the_cleaning_stays(self):
        first, written, entered = self.tree("a first"), self.tree("b written"), self.tree("c entered")
        remove = self.guard.remove

        def slow(tree):
            remove(tree)
            self.assertEqual(tree, first, "the others are in use by now")
            later = time.time() + 7200
            (written / "sub/new").touch()
            os.utime(written / "sub/new", (later, later))
            self.start(sys.executable, "-c", "import sys; sys.stdin.read()", cwd=entered)
            clock.return_value += 1.1  # the guard looks again after a second
        clock = mock.Mock(return_value=time.monotonic())
        with mock.patch.object(self.guard, "remove", slow), mock.patch.object(self.guard.time, "monotonic", clock):
            self.clean(25)
        self.assertEqual([tree.exists() for tree in (first, written, entered)], [False, True, True])
        self.assertTrue((written / "sub/file").exists() and (entered / "sub/file").exists())

    def test_foreign_files_and_other_file_systems_stay(self):
        tree = self.tree("old")
        with mock.patch.object(self.guard.os, "getuid", lambda: os.stat(tree).st_uid + 1):
            self.clean(25)
        self.assertTrue(tree.exists())
        lstat = os.lstat

        def mounted(path):
            info = lstat(path)
            if str(path) != str(tree):
                return info
            return SimpleNamespace(**{name: getattr(info, name) for name in dir(info) if name.startswith("st_")} | {"st_dev": -1})
        with mock.patch.object(self.guard.os, "lstat", mounted):
            self.clean(25)
        self.assertTrue(tree.exists())

    def test_odd_names_do_not_stop_the_guard(self):
        self.guard.NOTABLE = 5 * MB
        odd = self.tmp / "agents" / FIRST / "two\nlines\t1"
        odd.mkdir(parents=True)
        (odd / "file").write_bytes(os.urandom(8 * MB))
        deep = self.tree("deep")
        folder = os.open(deep, os.O_RDONLY)
        for _ in range(20):  # a path longer than the kernel takes in one call
            os.mkdir("d" * 250, dir_fd=folder)
            folder, above = os.open("d" * 250, os.O_RDONLY, dir_fd=folder), folder
            os.close(above)
        os.close(folder)
        old = self.tree("old")
        self.writer(FIRST)
        guard = self.guard.Guard()
        self.tick(guard, 91)
        self.assertEqual(self.left(), [f"{FIRST}.hold"])
        self.assertIn("two\\nlines", (self.guard.SESSIONS / f"{FIRST}.hold").read_text())
        self.clean(25)
        self.assertTrue(deep.exists() and not old.exists())
        with mock.patch.object(self.guard, "measure", side_effect=ValueError("synthetic")):
            guard.measured = 0
            self.tick(guard, 91)
        self.assertIn("event=failed", self.log.getvalue())

    def test_unpacked_file_with_an_old_date_is_new(self):
        file = self.tree("unpacked") / "sub/file"
        os.utime(file, (0, 0))
        self.clean(0)
        self.assertTrue(file.exists())

    def command(self, pid, name):
        """The cgroup of a command: here plain files take what the kernel would."""
        group = self.cgroup / "cmd" / name
        group.mkdir()
        (group / "cgroup.procs").write_text(f"{pid}\n")
        (group / "cpu.stat").write_text("usage_usec 0\nuser_usec 0\n")
        return group

    def writer(self, session):
        file = self.root / f"written {session or 'terminal'}"
        process = self.start(sys.executable, "-c", WRITER, str(file))
        return process, self.command(process.pid, f"{process.pid}-1700000000" + (f"-{session}" if session else ""))

    @staticmethod
    def write(process, megabytes):
        process.stdin.write(f"{megabytes}\n")
        process.stdin.flush()
        process.stdout.readline()

    def tick(self, guard, level):
        with mock.patch.object(self.guard, "used", lambda: level), redirect_stdout(self.log):
            guard.measured = 0
            guard.tick()
            if guard.measuring:
                guard.measuring.exception(timeout=20)  # waits
                guard.tick()
            if guard.cleaning:
                guard.cleaning.exception(timeout=20)

    def left(self):
        return sorted(path.name for path in self.guard.SESSIONS.iterdir())

    def test_the_session_that_fills_the_disk_is_told_then_held_and_released(self):
        self.guard.NOTABLE = 5 * MB
        big, small = (self.tmp / "agents" / session / "build" for session in (FIRST, SECOND))
        for folder, size in ((big, 8), (small, 2)):
            folder.mkdir(parents=True)
            (folder / "file").write_bytes(os.urandom(size * MB))
        gone = "44444444-4444-4444-8444-444444444444"
        (self.tmp / "agents" / gone).mkdir()
        (self.tmp / "agents" / gone / "file").write_bytes(os.urandom(20 * MB))  # its agent has left
        for session in (FIRST, SECOND):
            self.writer(session)
        guard = self.guard.Guard()
        self.tick(guard, 84.9)
        self.assertEqual(self.left(), [])
        self.tick(guard, 85)
        self.assertEqual(self.left(), [f"{FIRST}.note"])
        note = self.guard.SESSIONS / f"{FIRST}.note"
        self.assertIn("The disk is 85% full", note.read_text())
        self.assertIn(f"{big}/file", note.read_text())
        note.unlink()  # the plugin has shown it
        self.tick(guard, 89.9)
        self.assertEqual(self.left(), [], "one note in ten minutes")
        self.tick(guard, 90)
        self.assertEqual(self.left(), [f"{FIRST}.hold"])
        self.tick(guard, 86)
        self.assertEqual(self.left(), [f"{FIRST}.hold"], "held until there is room again")
        (big / "file").unlink()
        self.tick(guard, 91)
        self.assertEqual(self.left(), [], "it has freed its space")
        (big / "file").write_bytes(os.urandom(8 * MB))
        self.tick(guard, 91)
        self.assertEqual(self.left(), [f"{FIRST}.hold"])
        self.tick(guard, 84)
        self.assertEqual(self.left(), [])

    def test_the_command_that_writes_the_most_is_killed_and_a_terminal_never(self):
        self.guard.WRITES_HELD, self.guard.WRITES_FULL = 5 * MB, 1 * MB
        writers = [self.writer(session) for session in (FIRST, SECOND, None)]
        killed = lambda: [(group / "cgroup.kill").exists() for _, group in writers]
        for (process, _), size in zip(writers, (20, 8, 40)):
            self.write(process, size)
        guard = self.guard.Guard()
        self.tick(guard, 99)
        self.assertEqual(killed(), [False] * 3, "what was written before the guard came is not blamed")
        for (process, _), size in zip(writers, (6, 8, 40)):
            self.write(process, size)
        self.tick(guard, 89.9)
        self.assertEqual(killed(), [False] * 3)
        for (process, _), size in zip(writers, (6, 8, 40)):
            self.write(process, size)
        self.tick(guard, 89.9)
        for (process, _), size in zip(writers, (6, 8, 40)):
            self.write(process, size)
        self.tick(guard, 90)
        self.assertEqual(killed(), [False, True, False])
        group = writers[1][1]
        self.assertEqual((group / "cgroup.kill").read_text(), "1")
        self.assertIn("the disk is 90% full and it wrote 8 MB", (self.guard.KILLED / group.name).read_text())
        (group / "cgroup.kill").unlink()
        for (process, _), size in zip(writers, (20, 20, 40)):
            self.write(process, size)
        self.tick(guard, 89)
        for (process, _), size in zip(writers, (20, 20, 40)):
            self.write(process, size)
        self.tick(guard, 89)
        self.assertEqual(killed(), [False] * 3)
        for (process, _), size in zip(writers, (2, 2, 40)):
            self.write(process, size)
        with mock.patch.object(Path, "write_text", self.full_disk(Path.write_text)):
            self.tick(guard, 95)
        self.assertEqual(killed(), [True, True, False], "no room for the reason saves no command")

    def test_a_deletion_is_no_write_and_shrinking_use_kills_nobody(self):
        self.guard.WRITES_HELD = self.guard.WRITES_FULL = 1
        _, group = self.writer(FIRST)
        guard = self.guard.Guard()
        self.tick(guard, 96)
        read = Path.read_text

        def deleted(path, **options):
            # What the kernel counted for the removal of 40000 files: it wrote metadata, and nobody asked it to.
            return "wchar: 0\nwrite_bytes: 10240000\n" if path.name == "io" else read(path, **options)
        with mock.patch.object(Path, "read_text", deleted):
            self.tick(guard, 97)
        self.assertFalse((group / "cgroup.kill").exists())
        process, group = self.writer(SECOND)
        self.tick(guard, 97.5)
        self.write(process, 2)
        self.tick(guard, 97)
        self.assertFalse((group / "cgroup.kill").exists())

    def test_a_command_that_ends_by_itself_stops_nothing(self):
        self.guard.WRITES_HELD = 1 * MB
        process, group = self.writer(FIRST)
        guard = self.guard.Guard()
        self.tick(guard, 90)
        self.write(process, 2)
        (group / "cgroup.kill").mkdir()  # the kernel refuses the write
        self.tick(guard, 91)
        self.assertEqual(list(self.guard.KILLED.iterdir()), [])

    def test_a_session_answers_for_what_it_wrote_elsewhere(self):
        self.guard.NOTABLE = 5 * MB
        process, _ = self.writer(FIRST)
        guard = self.guard.Guard()
        self.tick(guard, 86)
        self.write(process, 8)
        self.tick(guard, 87)
        self.assertEqual(self.left(), [f"{FIRST}.note"])

    def full_disk(self, write):
        def play(path, text):
            if path.is_relative_to(self.guard.STATE):
                raise OSError(errno.ENOSPC, "No space left on device")
            return write(path, text)
        return play

    def test_little_space_shortens_the_wait(self):
        guard = self.guard.Guard()
        with mock.patch.object(self.guard, "clean") as clean, mock.patch.object(self.guard, "prune") as prune:
            clock = time.time()
            with mock.patch.object(self.guard.time, "time", lambda: clock):
                self.guard.PRUNED.touch()
                self.tick(guard, 50)
                self.assertEqual(clean.call_args.args, (24 * 3600,))
                self.guard.CGROUP = self.root / "no-cgroups"
                clock += 6 * 3600 - 1
                self.tick(guard, 50)
                self.assertEqual(clean.call_count, 1)
                clock += 1
                self.tick(guard, 50)
                self.assertEqual(clean.call_count, 2)
                self.assertEqual(clean.call_args.args, (24 * 3600,))
                clock += 3600
                self.tick(guard, 79.9)
                self.assertEqual(clean.call_count, 2)
                self.tick(guard, 80)
                self.assertEqual(clean.call_args.args, (3 * 3600,))
                self.tick(guard, 80)
                self.assertEqual(clean.call_count, 3)
                prune.assert_not_called()

    def test_caches_are_pruned_once_a_week_and_only_in_quiet(self):
        guard = self.guard.Guard()
        clock = time.time()
        with (mock.patch.object(self.guard.time, "time", lambda: clock), mock.patch.object(self.guard, "clean"),
              mock.patch.object(self.guard, "installing", lambda: installs), mock.patch.object(self.guard, "prune") as prune):
            installs = False
            self.tick(guard, 50)
            self.tick(guard, 50)
            prune.assert_not_called()  # a command came a moment ago
            clock, installs = clock + 1860, True
            self.tick(guard, 50)
            prune.assert_not_called()
            installs = False
            self.tick(guard, 50)
            prune.assert_called_once()
            self.guard.PRUNED.touch()
            guard.cleaned = clock = clock + 86400
            self.tick(guard, 50)
            prune.assert_called_once()

    def test_a_command_at_work_is_no_quiet(self):
        _, group = self.writer(FIRST)
        guard = self.guard.Guard()
        clock = time.time()
        guard.writers(clock)
        clock += 1860
        guard.writers(clock)
        self.assertTrue(guard.quiet(clock), "an idle server disturbs nobody")
        (group / "cpu.stat").write_text("usage_usec 9000000\n")
        guard.writers(clock)
        self.assertFalse(guard.quiet(clock))

    def prune(self, mise='[ "$*" != "latest --installed pnpm" ] || echo 12.0.1'):
        """Prune with stand-ins for the managers and return what they were called with."""
        for name, ending in (("uv", "exit 1"), ("bun", ""), ("mise", mise)):
            stub = self.root / name
            stub.write_text(f'#!/bin/sh\necho "$0 $*" >> "{self.root}/calls"\n{ending}\n')
            stub.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f"{self.root}:/usr/bin:/bin"), redirect_stdout(self.log):
            self.guard.prune()
        return (self.root / "calls").read_text().replace(f"{self.root}/", "").splitlines()

    def test_pruning_runs_the_managers_of_the_dotfiles_and_notes_the_time(self):
        with mock.patch.object(self.guard, "clean_npm") as clean_npm:
            self.assertEqual(self.prune(), ["uv cache prune", "bun pm cache prune"])
        clean_npm.assert_called_once_with()
        self.assertTrue(self.guard.PRUNED.exists())
        self.assertIn("event=not-pruned", self.log.getvalue())

    def test_stores_left_by_other_managers_are_pruned_by_these(self):
        for tool in ("pnpm", "aube"):
            (self.home / ".local/share" / tool).mkdir(parents=True)
        self.assertEqual(self.prune()[2:], [
            "mise latest --installed pnpm", "mise exec pnpm@12.0.1 -- pnpm store prune",
            "mise latest --installed aube", "mise exec aube@latest -- aube store prune", "mise exec aube@latest -- aube cache prune",
        ])

    def test_a_store_of_an_unknown_version_is_left_alone(self):
        for tool in ("pnpm", "aube"):
            (self.home / ".local/share" / tool).mkdir(parents=True)
        calls = self.prune(mise='[ "$*" != "latest --installed pnpm" ]')
        self.assertFalse([call for call in calls if call.startswith("mise exec pnpm")])
        self.assertIn("mise exec aube@latest -- aube store prune", calls)

    def test_a_killed_measurement_counts_for_nothing(self):
        (self.tmp / "agents" / FIRST).mkdir()
        (self.root / "du").write_text("#!/bin/sh\nkill -9 $$\n")
        (self.root / "du").chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f"{self.root}:/usr/bin:/bin"), self.assertRaises(RuntimeError):
            self.guard.measure()

    def test_old_downloads_and_programs_of_npm_go(self):
        def make(path):
            file = self.home / ".npm" / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("x" * 5000)
            return file
        old = [make("_cacache/content-v2/sha512/aa/old"), make("_npx/old/node_modules/a/index.js")]
        kept = [make(path) for path in ("_cacache/content-v2/sha512/aa/new", "_npx/new/package.json", "_npx/runs/package.json", "other")]
        self.start(sys.executable, "-c", "import sys; sys.stdin.read()", cwd=kept[2].parent)
        day = 86400
        for later, gone in ((6.9 * day, False), (7.1 * day, True)):
            now = time.time() + later
            for file in kept[:2]:
                os.utime(file, (now, now))
            with mock.patch.object(self.guard.time, "time", lambda: now), redirect_stdout(self.log):
                self.guard.clean_npm()
            self.assertEqual([file.exists() for file in old], [not gone] * 2)
            self.assertTrue(all(file.exists() for file in kept))
        self.assertFalse((self.home / ".npm/_npx/old").exists())

    def test_the_daemon_leaves_the_cgroup_of_a_command(self):
        (self.cgroup / "main").mkdir()
        with (mock.patch.object(sys, "argv", ["disk-guard"]), self.assertRaises(KeyboardInterrupt),
              mock.patch.object(self.guard.Guard, "tick", side_effect=KeyboardInterrupt)):
            self.guard.main()
        self.assertEqual((self.cgroup / "main/cgroup.procs").read_text(), str(os.getpid()))

    def test_a_running_install_is_seen(self):
        self.assertRegex("/opt/bin/bun\0install\0--frozen-lockfile\0", self.guard.INSTALLS)
        for running in ("npx\0sample\0", "npm exec sample 4\0\0\0", "npm ci\0\0", "node\0/opt/bin/npm\0install\0", "aube\0add\0a\0"):
            self.assertRegex(running, self.guard.INSTALLS)
        for other in ("bun\0server.js\0", "npm run dev\0\0", "/opt/npm/install.txt\0", "vim\0about npm install\0"):
            self.assertNotRegex(other, self.guard.INSTALLS)

    def test_dry_run_from_the_command_line(self):
        script = self.root / "disk-guard"
        code = SCRIPT.read_text()
        self.assertEqual(code.count('TMP = Path("/tmp")\n'), 1)
        script.write_text(code.replace('TMP = Path("/tmp")\n', f"TMP = Path({str(self.tmp)!r})\n"))
        old = self.tree("old")
        ended = subprocess.run([sys.executable, script, "--dry-run", "0"], cwd="/", env={"HOME": str(self.root), "PATH": os.environ["PATH"]},
                               capture_output=True, text=True, timeout=20)
        self.assertEqual(ended.returncode, 0, ended.stderr)
        self.assertIn(str(old), ended.stdout)
        self.assertTrue(old.exists())


if __name__ == "__main__":
    from runner import main
    main()
