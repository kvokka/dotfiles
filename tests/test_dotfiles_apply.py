"""Run dotfiles-apply with the real mise in a terminal, on a home and a checkout of its own."""

import json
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
CONFIG = """[bootstrap.hooks.pre-dotfiles]
run = "test ! -e ~/broken"
[dotfile_groups.home]
mode = "copy"
dot_prefix = true
[dotfile_groups.home.entries]
"~/.rendered" = { mode = "template" }
"~/.t3/userdata/secrets/key" = { mode = "copy", permissions = "0600" }
"~/.app.toml/shared" = { source = "../app.toml", merge = true, prune = true }
"~/.app.json/shared" = { source = "../app.json", merge = true, prune = true }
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
        self.source("app.json", '{"list": ["é", {"z": 1, "a": null}], "deep": {"text": "\\"\\n", "empty": {}}, "on": true}')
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
        shown, keys, deadline, unexpected = "", list(keys), time.monotonic() + 18, False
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
                if not keys:
                    unexpected = True
                    break
                os.write(terminal, keys.pop(0).encode())
        os.close(terminal)
        self.status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        self.assertEqual((keys, unexpected), ([], False), shown)
        return shown

    asked = 0

    def test_a_file_nobody_edited_is_updated_without_a_word(self):
        self.answer()  # mise removes a key only by a record made with the same config, here that of the checkout
        self.source("home/dot-one", "newer\n")
        self.source("home/dot-rendered.tera", "now on {{ os() }}\n")
        self.source("app.toml", 'model = "newer"\n')
        self.source("app.json", '{"list": []}')
        with (self.home / ".app.toml").open("a") as file:
            file.write("own = 1\n")
        self.assertEqual((self.answer(), self.status), ("", 0))
        self.assertEqual(self.read(".one"), "newer\n")
        self.assertIn("now on", self.read(".rendered"))
        self.assertEqual(self.read(".app.toml"), 'model = "newer"\nown = 1\n')
        self.assertEqual(json.loads(self.read(".app.json")), {"list": []})

    def test_a_failed_hook_is_shown_with_its_command(self):
        (self.home / "broken").touch()
        self.source("home/dot-one", "newer\n")
        self.assertIn("$ test ! -e ~/broken", self.answer())
        self.assertEqual((self.read(".one"), self.status), ("one\n", 1))

    def test_a_skipped_edit_is_asked_about_again(self):
        (self.home / ".one").write_text("mine\n")
        self.source("home/dot-two", "newer\n")
        self.answer("s")
        self.assertEqual((self.read(".one"), self.read(".two")), ("mine\n", "newer\n"))
        self.asked = 0
        self.assertIn(".one", self.answer("s"))
        self.assertEqual(self.read(".one"), "mine\n")

    def test_an_edited_template_is_asked_about(self):
        (self.home / ".rendered").write_text("mine\n")
        self.assertIn("has changed since mise last wrote it", self.answer("s"))
        self.assertEqual(self.read(".rendered"), "mine\n")

    def test_a_file_without_a_record_is_asked_about_unless_it_was_in_place(self):
        shutil.rmtree(self.home / ".local/state/mise/dotfiles")
        self.source("home/dot-one", "newer\n")
        self.assertIn("no record", self.answer("s"))
        self.source("home/dot-one", "one\n")
        self.asked = 0
        self.assertEqual(self.answer(), "")
        self.source("home/dot-one", "newer\n")
        self.source("home/dot-rendered.tera", "newer\n")
        self.assertEqual(self.answer(), "")
        self.assertEqual((self.read(".one"), self.read(".rendered")), ("newer\n", "newer\n"))

    def test_a_key_the_application_had_first_is_asked_about(self):
        (self.home / ".app.toml").write_text('model = "ours"\nown = 1\n')
        self.source("app.toml", 'model = "newer"\nown = 2\n')
        self.answer("s")
        self.assertEqual(self.read(".app.toml"), 'model = "ours"\nown = 1\n')

    def test_each_edited_file_is_decided_alone_and_shown_on_request(self):
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        shown = self.answer("d", "s", "o")
        self.assertIn("-mine\x1b", shown)
        self.assertIn("+one", shown)
        self.assertNotIn("-mine too", shown)
        self.assertEqual((self.read(".one"), self.read(".two"), self.status), ("mine\n", "two\n", 0))

    def test_only_a_single_key_typed_at_the_question_answers_it(self):
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        self.answer("\x1b[A", "overwrite", "\n", "s", "O", ahead="a")
        self.assertEqual((self.read(".one"), self.read(".two"), self.status), ("mine\n", "two\n", 0))

    def test_an_edit_is_taken_into_the_repository(self):
        (self.home / ".one").write_text("mine\n")
        self.source("home/dot-two", "newer\n")
        self.answer("t")
        self.assertEqual(self.read(".dotfiles/home/dot-one"), "mine\n")
        self.assertEqual(self.read(".two"), "newer\n")
        self.assertEqual(self.read(".one"), "mine\n")

    def test_quitting_deploys_nothing_and_names_what_the_repository_took(self):
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        self.source("home/dot-rendered.tera", "newer\n")
        rendered, shown = self.read(".rendered"), self.answer("t", "q")
        self.assertIn("nothing was deployed", shown)
        self.assertIn("already has your edit of ~/.one", shown)
        self.assertEqual((self.status, self.read(".two"), self.read(".rendered")), (3, "mine too\n", rendered))
        self.assertEqual(self.read(".dotfiles/home/dot-one"), "mine\n")

    def test_taking_one_edit_leaves_the_others_alone(self):
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        self.answer("t", "s")
        self.assertEqual((self.read(".one"), self.read(".two")), ("mine\n", "mine too\n"))
        self.source("home/dot-one", "newer\n")
        self.asked = 0
        self.answer("s")
        self.assertEqual((self.read(".one"), self.read(".two")), ("newer\n", "mine too\n"))

    def test_a_rendered_file_is_not_taken_over_its_template(self):
        (self.home / ".rendered").write_text("mine\n")
        self.assertIn("by hand", self.answer("t", "s"))
        self.assertEqual(self.read(".dotfiles/home/dot-rendered.tera"), "on {{ os() }}\n")
        self.assertEqual(self.read(".rendered"), "mine\n")

    def test_a_secret_is_not_shown(self):
        (self.home / ".t3/userdata/secrets/key").write_text("made-up-old\n")
        shown = self.answer("d", "o")
        self.assertNotIn("made-up", shown)
        self.assertEqual(self.read(".t3/userdata/secrets/key"), "made-up-new\n")

    def test_a_new_merge_target_needs_no_question(self):
        self.source("settings.json", '{"name":"sample"}')
        self.source("home/dot-config/mise/config.toml", CONFIG +
                    '"~/.app/settings.json/shared" = { source = "../settings.json", merge = true, prune = true }\n')
        self.assertEqual((self.answer(), self.status), ("", 0))
        self.assertEqual(json.loads(self.read(".app/settings.json")), {"name": "sample"})

    def test_a_merged_file_keeps_what_the_application_wrote(self):
        (self.home / ".app.toml").write_text('model = "theirs"\nown = 1\n')
        self.answer("o")
        self.assertEqual(self.read(".app.toml"), 'model = "ours"\nown = 1\n')

    def test_new_files_need_no_question_and_quitting_deploys_nothing(self):
        self.source("home/dot-config/new", "new\n")
        self.answer()
        self.assertEqual(self.read(".config/new"), "new\n")
        (self.home / ".one").write_text("mine\n")
        (self.home / ".two").write_text("mine too\n")
        self.asked = 0
        self.answer("o", "q")
        self.assertEqual((self.read(".one"), self.read(".two")), ("mine\n", "mine too\n"))

    def test_a_script_that_became_executable_arrives(self):
        (self.checkout / "home/dot-one").chmod(0o755)
        self.assertEqual(self.answer(), "")
        self.assertEqual((self.home / ".one").stat().st_mode & 0o777, 0o755)
        (self.checkout / "home/dot-one").chmod(0o644)
        self.assertEqual(self.answer(), "")
        self.assertEqual((self.home / ".one").stat().st_mode & 0o777, 0o644)

    def test_a_mode_change_respects_a_skipped_edit(self):
        edited = self.home / ".one"
        edited.write_text("mine\n")
        (self.checkout / "home/dot-one").chmod(0o755)
        (self.checkout / "home/dot-two").chmod(0o755)
        shown = self.answer("d", "s")
        self.assertIn("-mine\x1b", shown)
        self.assertEqual((edited.read_text(), edited.stat().st_mode & 0o777), ("mine\n", 0o644))
        self.assertEqual((self.home / ".two").stat().st_mode & 0o777, 0o755)

    def test_a_changed_link_is_updated_beside_an_edited_file(self):
        link = self.checkout / "home/dot-link"
        link.symlink_to("one")
        self.mise("dot", "apply", "--yes")
        link.unlink()
        link.symlink_to("two")
        (self.home / ".two").write_text("mine too\n")
        self.assertIn(".two", self.answer("s"))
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
        self.answer(arguments=("-C", str(worktree)))
        self.assertEqual(self.read(".one"), "from the worktree\n")

    def test_only_a_file_mise_wrote_is_removed_with_its_source(self):
        self.source("home/dot-config/old/deployed", "deployed\n")
        self.source("home/dot-config/old/edited", "deployed\n")
        self.answer()
        (self.home / ".config/old/own").write_text("mine\n")
        (self.home / ".config/old/edited").write_text("mine\n")
        shutil.rmtree(self.checkout / "home/dot-config/old")
        self.assertIn("removed ~/.config/old/deployed", self.answer())
        self.assertEqual({file.name for file in (self.home / ".config/old").iterdir()}, {"own", "edited"})
        self.assertEqual((self.answer(), self.status), ("", 0))

    def test_nothing_is_removed_before_the_whole_checkout_is_in_place(self):
        worktree = self.home / "worktree"
        shutil.copytree(self.checkout, worktree, symlinks=True)
        (worktree / "home/dot-two").unlink()
        self.answer(arguments=("-C", str(worktree)))
        (self.checkout / "home/dot-two").unlink()
        self.answer(arguments=(str(self.home / ".rendered"),))
        (self.home / ".one").write_text("mine\n")
        self.answer("s")
        self.assertEqual((self.read(".one"), self.read(".two")), ("mine\n", "two\n"))
        self.asked = 0
        self.answer("o")
        self.assertFalse((self.home / ".two").exists())

    def test_text_that_looks_like_a_heading_stays_text(self):
        (self.home / ".one").write_text("dotfile differs: ~/.fake\n  missing: ~/.fake\n-- x\n")
        self.answer("d", "s")
        self.assertEqual(self.asked, 2)

    def test_without_a_terminal_it_refuses(self):
        (self.home / ".one").write_text("mine\n")
        result = subprocess.run([SCRIPT], env=self.env, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        self.assertEqual((result.returncode, self.read(".one")), (2, "mine\n"))


if __name__ == "__main__":
    from runner import main
    main()
