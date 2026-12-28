"""Run migration/preview.py with the real chezmoi and mise on a home that chezmoi deployed and its owner changed."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / "migration"))
import compare  # noqa: E402

TOKEN = "ghp_" + "madeup0" * 5
CONFIG = """data: {name: kvokka, email: kvokka@yahoo.com, github_login: kvokka, ephemeral: true, headless: true, personal: true}
umask: 0o022
"""


class Preview(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.home, self.tools, checkout = root / "home", root / "tools", root / "home/.dotfiles"
        self.tools.mkdir()
        for tool in ("chezmoi", "mise", "python3"):
            (self.tools / tool).symlink_to(shutil.which(tool))
        compare.new_home(self.home, used=True)
        shutil.copytree(REPOSITORY / "homedir", checkout / "homedir", symlinks=True)
        shutil.copy(REPOSITORY / ".chezmoiroot", checkout)
        compare.run(self.home, self.tools, "git", "init", "--quiet", checkout)
        compare.run(self.home, self.tools, "git", "-C", checkout, "add", "--all")
        config = self.home / ".config/chezmoi/chezmoi.yaml"
        config.parent.mkdir(parents=True)
        config.write_text(f"sourceDir: {checkout}\n{CONFIG}")
        compare.run(self.home, self.tools, "chezmoi", "apply", "--force", "--exclude=externals,scripts")

        # As on a machine with the key: fnox comes from the tools of mise alone, never from PATH.
        installed = self.home / ".local/share/mise/installs/fnox/1.54.0/bin/fnox"
        installed.parent.mkdir(parents=True)
        installed.write_text('#!/bin/sh\n[ "$2" = MY_CLI_LLM_PROXY_API_KEY ] && echo made-up-key\n')
        installed.chmod(0o755)

        with (self.home / ".zshrc").open("a") as zshrc:
            zshrc.write(f"alias mine=true\nexport SOME_TOKEN={TOKEN}\n")
        (self.home / ".local/bin/node").chmod(0o644)
        (self.home / ".oh-my-zsh/custom/mine.zsh").touch()

    def state(self):
        return {str(p): (p.lstat().st_mode, p.lstat().st_mtime_ns) for p in self.home.rglob("*")}

    def test_reports_everything_and_changes_nothing(self):
        before = self.state()
        report = compare.run(self.home, self.tools, "python3", "-B", REPOSITORY / "migration/preview.py")
        self.assertEqual(before, self.state())
        self.assertNotIn("incomplete", report)
        sections = {part.split("\n", 1)[0]: part for part in report.split("\n## ")}
        edited = next(text for title, text in sections.items() if title.startswith("Changed since chezmoi"))
        self.assertIn("-alias mine=true", edited)
        self.assertNotIn(TOKEN, report)
        self.assertIn("becomes executable", edited)
        stops = sections["Stops the move until it is dealt with"]
        self.assertIn("~/.oh-my-zsh is not a Git clone", stops)
        self.assertIn("custom/mine.zsh is in no source", stops)
        self.assertIn("MY_CLI_LLM_PROXY_API_KEY: read", sections["Keys of fnox in the templates of mise"])
        self.assertIn("MY_CLI_PROXY_MANAGEMENT_PASSWORD: NOT READ", sections["Keys of fnox in the templates of mise"])
        self.assertIn("personal: true with chezmoi, false with mise", sections["The machine is described differently"])


if __name__ == "__main__":
    unittest.main()
