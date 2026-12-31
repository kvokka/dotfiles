"""Commit to repositories of a test through the global Git hook, with the real hk and the tools mise installs for it."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from dotfiles import REPOSITORY

CONFIG = REPOSITORY / "home/dot-config"
OWN = """amends "hk:/Config.pkl"
steps {
  ["own"] { glob = "*.txt"; check = "! grep -n forbidden {{files}}" }
  ["check_json"] { glob = "*.json"; check = "true" }
}
"""


class GitHooks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        for folder in ("git/hooks", "hk", "mise/conf.d"):
            shutil.copytree(CONFIG / folder, self.home / ".config" / folder, symlinks=True)
        real = Path.home()
        self.env = {
            "HOME": str(self.home), "PATH": os.environ["PATH"], "MISE_YES": "1", "MISE_ENV": "",
            # The installed tools and downloads of the machine.
            "MISE_DATA_DIR": os.environ.get("MISE_DATA_DIR", f"{real}/.local/share/mise"),
            "MISE_CACHE_DIR": os.environ.get("MISE_CACHE_DIR", f"{real}/.cache/mise"),
            "MISE_SHARED_INSTALL_DIRS": os.environ.get("MISE_SHARED_INSTALL_DIRS", ""),
            "GIT_CONFIG_GLOBAL": str(self.home / ".gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
        }
        (self.home / ".gitconfig").write_text(
            "[user]\n\tname = sample\n\temail = sample@example.invalid\n[init]\n\tdefaultBranch = main\n"
            "[core]\n\thooksPath = ~/.config/git/hooks\n")
        self.repo = self.home / "o/sample"
        self.git("init", "-q", str(self.repo), cwd=self.home)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, text=True, capture_output=True,
                              check=True, timeout=20).stdout

    def commit(self, message="feat: sample", cwd=None, **files):
        """Stage these files, commit, and return the exit code and what the hooks said."""
        repo = cwd or self.repo
        for name, text in files.items():
            (repo / name.replace("__", ".")).write_text(text)
        self.git("add", "--all", cwd=repo)
        result = subprocess.run(["git", "commit", "-m", message], cwd=repo, env=self.env, text=True,
                                capture_output=True, timeout=20)
        return result.returncode, result.stdout + result.stderr

    def refused(self, reason, **commit):
        head = self.git("rev-list", "--all", "--count")
        code, output = self.commit(**commit)
        self.assertNotEqual(code, 0, output)
        self.assertIn(reason, output)
        self.assertEqual(self.git("rev-list", "--all", "--count"), head)

    def test_a_repository_without_a_config_gets_the_global_hooks(self):
        self.refused("Invalid commit type", message="no type", a__txt="text\n")
        code, output = self.commit(a__txt="text  \nend")
        self.assertEqual(code, 0, output)
        self.assertNotIn("no leaks found", output)
        self.assertEqual(self.git("show", "HEAD:a.txt"), "text\nend\n")

    def test_interactive_checks_leave_the_commit_in_the_foreground(self):
        shutil.copy(REPOSITORY / "tests/dotfiles.py", self.repo)
        (self.home / ".zshrc").write_text("echo loaded > ~/startup\n")
        (self.repo / "check.py").write_text("""import sys
from dotfiles import run_isolated
shell = run_isolated(["zsh", "-ic", "echo warning-from-shell >&2"], check=True, timeout=5)
sys.stderr.write(shell.stderr)
""")
        (self.repo / "hk.pkl").write_text('''amends "hk:/Config.pkl"
steps {
  ["shell"] { check = "python3 -B check.py" }
}
''')
        self.git("add", "hk.pkl")
        # Check the foreground group before a client like aicommit2 would restore the terminal and get SIGTTOU.
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        client = """
import fcntl, os, subprocess, termios
fcntl.ioctl(0, termios.TIOCSCTTY, 0)
assert os.tcgetpgrp(0) == os.getpgrp()
subprocess.run(["git", "commit", "-m", "feat: sample"], check=True, timeout=15)
assert os.tcgetpgrp(0) == os.getpgrp(), "hook took the terminal"
"""
        result = subprocess.run([sys.executable, "-c", client], stdin=slave, start_new_session=True,
                                cwd=self.repo, env=self.env, text=True, capture_output=True, timeout=18)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.home / "startup").read_text(), "loaded\n")
        self.assertIn("warning-from-shell", result.stderr)

    def test_suite_reports_keep_warnings_and_failures(self):
        tests = self.repo / "tests"
        tests.mkdir()
        (self.repo / ".git/info/exclude").write_text("hk.pkl\nmise.*\ntasks.toml\ntests/runner.py\n")
        for name in ("hk.pkl", "mise.toml", "mise.lock", "tasks.toml"):
            shutil.copy(REPOSITORY / name, self.repo)
        self.env |= {"MISE_TRUSTED_CONFIG_PATHS": str(self.repo), "MISE_LOCKED": "1"}
        shutil.copy(REPOSITORY / "tests/runner.py", tests)
        # Use a real project step with a small suite of our own.
        suite = tests / "test_renovate.py"
        suite.write_text("""import unittest
import warnings
from pathlib import Path
from runner import main

class Sample(unittest.TestCase):
    def test_sample(self):
        print("diagnostic on stdout")
        warnings.warn("deprecated input")
        if not Path("ready").exists():
            self.fail("invalid sample")

main()
""")
        self.refused("AssertionError: invalid sample")
        code, output = self.commit(ready="yes\n")
        self.assertEqual(code, 0, output)
        self.assertIn("UserWarning: deprecated input", output)
        self.assertIn("diagnostic on stdout", output)
        self.assertNotIn("Ran 1 test", output)

    def test_a_home_kept_in_git_has_the_hooks_too(self):
        self.git("init", "-q", str(self.home), cwd=self.home)
        self.refused('duplication of key "a"', a__yaml="a: 1\na: 2\n")

    def test_broken_files_are_refused(self):
        secret = "ghp_" + "9aB3dE5fG7hJ1kL2mN4pQ6rS8tU0vW1xY3zA"
        for reason, files in (
            ('duplication of key "a"', {"a__yaml": "a: 1\na: 2\n"}),
            ("a.toml: Cannot overwrite a value", {"a__toml": "a = 1\na = 2\n"}),
            ("a.json: duplicate key 'a'", {"a__json": '{"a": 1, "a": 2}\n'}),
            ("a.json: Expecting", {"a__json": "{a\n"}),
            ("a.xml: mismatched tag", {"a__xml": "<a><b></a>\n"}),
            ("SC2086", {"a__sh": "#!/bin/sh\necho $1\n"}),
            ("github-pat", {"a__txt": f"token = {secret}\n"}),
            ("Private keys detected", {"id_rsa": "-----BEGIN RSA " + "PRIVATE KEY-----\nsample\n"}),
        ):
            with self.subTest(reason):
                self.git("rm", "-rqf", "--ignore-unmatch", ".")
                self.refused(reason, **files)

    def test_a_commit_without_changed_files_passes(self):
        self.assertEqual(self.commit(a__txt="text\n")[0], 0)
        for options in (["--amend", "-m", "fix: Another title"], ["--allow-empty", "-m", "chore: Release 1.0.0"]):
            with self.subTest(options[0]):
                result = subprocess.run(["git", "commit", *options], cwd=self.repo, env=self.env, text=True,
                                        capture_output=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(self.git("log", "-1", "--format=%s"), options[-1] + "\n")

    def test_a_project_adds_its_hooks_and_replaces_one_by_name(self):
        code, output = self.commit(hk__pkl=OWN, a__json="{not json\n")
        self.assertEqual(code, 0, output)
        self.refused("forbidden", a__txt="forbidden\n")
        self.refused('duplication of key "a"', a__txt="fine\n", a__yaml="a: 1\na: 2\n")

    def test_a_partial_commit_in_a_linked_worktree_keeps_the_rest(self):
        self.assertEqual(self.commit(a__txt="base\n")[0], 0)
        worktree = self.home / "linked"
        self.git("worktree", "add", "-q", str(worktree), "-b", "linked")
        file = worktree / "a.txt"
        file.write_text("staged  \n")
        self.git("add", "a.txt", cwd=worktree)
        file.write_text("staged  \nlater\n")
        self.git("commit", "-m", "fix: part", cwd=worktree)
        self.assertEqual(self.git("show", "HEAD:a.txt", cwd=worktree), "staged\n")
        self.assertIn("later\n", file.read_text())
        self.assertEqual(self.git("stash", "list", cwd=worktree), "")


if __name__ == "__main__":
    from runner import main
    main()
