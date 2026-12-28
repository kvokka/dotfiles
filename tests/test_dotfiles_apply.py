"""Run dotfiles-apply with the real mise in a terminal, on a home and a checkout of its own."""

import os
import pty
import select
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "home/dot-local/bin/dotfiles-apply"
CONFIG = """[dotfile_groups.home]
mode = "copy"
dot_prefix = true
[dotfile_groups.home.entries]
"~/.rendered" = { mode = "template" }
"~/.t3/userdata/secrets/key" = { mode = "copy", permissions = "0600" }
"~/.app.toml/shared" = { source = "../app.toml", merge = true, prune = true }
"""


class DotApply(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.checkout = self.home / ".dotfiles"
        tools = self.home / "tools"
        tools.mkdir()
        (tools / "mise").symlink_to(shutil.which("mise"))
        (tools / "python3").symlink_to(shutil.which("python3"))
        self.env = {"HOME": str(self.home), "PATH": f"{tools}:/usr/bin:/bin", "LANG": "C.UTF-8", "TERM": "dumb",
                    "RUNNER_VERSION": "1"}
        self.source("home/dot-config/mise/config.toml", CONFIG)
        # The real one hides the sources from a shell that stands among them.
        shutil.copy(SCRIPT.parents[2] / "dot-config/mise/miserc.toml", self.checkout / "home/dot-config/mise")
        shutil.copytree(self.checkout / "home/dot-config/mise", self.home / ".config/mise")
        self.source("app.toml", 'model = "ours"\n')
        self.source("home/dot-one", "one\n")
        self.source("home/dot-two", "two\n")
        self.source("home/dot-rendered.tera", "on {{ os() }}\n")
        self.source("home/dot-t3/userdata/secrets/key", "made-up-new\n")
        self.mise("dot", "apply", "--yes")

    def source(self, name, text):
        file = self.checkout / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def mise(self, *command):
        subprocess.run(["mise", *command], env=self.env, cwd=self.home, check=True,
                       capture_output=True, timeout=20)

    def read(self, name):
        return (self.home / name).read_text()

    def answer(self, *keys, arguments=(), ahead=""):
        """Type `ahead` at once, then one key at each question or bell, and return what the terminal showed."""
        pid, terminal = pty.fork()
        if pid == 0:
            os.chdir(self.home)
            os.execve(SCRIPT, [str(SCRIPT), *arguments], self.env)
        os.write(terminal, ahead.encode())
        shown, keys, deadline = "", list(keys), time.monotonic() + 18
        while time.monotonic() < deadline:
            if select.select([terminal], [], [], 0.2)[0]:
                try:
                    data = os.read(terminal, 65536)
                except OSError:  # Linux reports the end of a terminal so
                    data = b""
                if not data:
                    break
                shown += data.decode(errors="replace")
            if keys and shown.count("[q]uit ") + shown.count("\a") > self.asked:
                self.asked += 1
                os.write(terminal, keys.pop(0).encode())
        os.close(terminal)
        self.status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        self.assertEqual(keys, [], shown)
        return shown

    asked = 0

    def test_each_file_is_shown_and_decided_alone(self):
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        shown = self.answer("n", "y")
        self.assertIn("-mine", shown)
        self.assertIn("+one", shown)
        self.assertIn("edited by hand", shown)
        self.assertEqual((self.read(".one"), self.read(".two"), self.status), ("mine\n", "two\n", 0))

    def test_only_a_single_key_typed_at_the_question_answers_it(self):
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        self.answer("\x1b[A", "yes", "\n", "n", "Y", ahead="a")
        self.assertEqual((self.read(".one"), self.read(".two"), self.status), ("mine\n", "two\n", 0))

    def test_an_edit_is_taken_into_the_repository(self):
        (self.home / ".one").write_text("mine\n")
        self.source("home/dot-two", "newer\n")
        self.answer("t", "n")
        self.assertEqual(self.read(".dotfiles/home/dot-one"), "mine\n")
        self.assertEqual(self.read(".dotfiles/home/dot-two"), "newer\n")
        self.assertEqual(self.read(".one"), "mine\n")

    def test_a_rendered_file_is_not_taken_over_its_template(self):
        (self.home / ".rendered").write_text("mine\n")
        self.assertIn("by hand", self.answer("t", "n"))
        self.assertEqual(self.read(".dotfiles/home/dot-rendered.tera"), "on {{ os() }}\n")
        self.assertEqual(self.read(".rendered"), "mine\n")

    def test_a_secret_is_not_shown(self):
        (self.home / ".t3/userdata/secrets/key").write_text("made-up-old\n")
        shown = self.answer("y")
        self.assertNotIn("made-up", shown)
        self.assertEqual(self.read(".t3/userdata/secrets/key"), "made-up-new\n")

    def test_a_merged_file_keeps_what_the_application_wrote(self):
        (self.home / ".app.toml").write_text('model = "theirs"\nown = 1\n')
        self.answer("y")
        self.assertEqual(self.read(".app.toml"), 'model = "ours"\nown = 1\n')

    def test_new_files_need_no_question_and_quitting_deploys_nothing(self):
        self.source("home/dot-config/new", "new\n")
        self.answer()
        self.assertEqual(self.read(".config/new"), "new\n")
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        self.asked = 0
        self.answer("y", "q")
        self.assertEqual((self.read(".one"), self.read(".two")), ("mine\n", "mine too\n"))

    def test_a_script_that_became_executable_arrives(self):
        (self.checkout / "home/dot-one").chmod(0o755)
        self.assertIn("becomes executable", self.answer())
        self.assertEqual((self.home / ".one").stat().st_mode & 0o777, 0o755)
        (self.checkout / "home/dot-one").chmod(0o644)
        self.assertIn("is no longer executable", self.answer())
        self.assertEqual((self.home / ".one").stat().st_mode & 0o777, 0o644)

    def test_a_changed_link_is_decided_alone(self):
        link = self.checkout / "home/dot-link"
        link.symlink_to("one")
        self.mise("dot", "apply", "--yes")
        link.unlink()
        link.symlink_to("two")
        (self.home / ".two").write_text("mine too\n")
        self.assertIn("link differs", self.answer("y", "n"))
        self.assertEqual(self.asked, 2)
        self.assertEqual((os.readlink(self.home / ".link"), self.read(".two")), ("two", "mine too\n"))

    def test_a_mistake_in_the_mise_files_deploys_nothing(self):
        self.source("home/dot-config/mise/config.toml", CONFIG + "mistake = [\n")
        self.source("home/dot-config/new", "new\n")
        self.answer()
        self.assertEqual(self.status, 1)
        self.assertEqual(self.read(".config/mise/config.toml"), CONFIG)
        self.assertFalse((self.home / ".config/new").exists())

    def test_a_worktree_deploys_its_own_files(self):
        worktree = self.home / "worktree"
        shutil.copytree(self.checkout, worktree, symlinks=True)
        (worktree / "home/dot-one").write_text("from the worktree\n")
        self.answer("y", arguments=("-C", str(worktree)))
        self.assertEqual(self.read(".one"), "from the worktree\n")

    def test_text_that_looks_like_a_heading_stays_text(self):
        (self.home / ".one").write_text("dotfile differs: ~/.fake\n  missing: ~/.fake\n-- x\n")
        self.answer("n")
        self.assertEqual(self.asked, 1)

    def test_without_a_terminal_it_refuses(self):
        (self.home / ".one").write_text("mine\n")
        result = subprocess.run([SCRIPT], env=self.env, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        self.assertEqual((result.returncode, self.read(".one")), (2, "mine\n"))


if __name__ == "__main__":
    unittest.main()
