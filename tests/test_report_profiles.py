"""Render the chat and worker profiles with synthetic plugin installations."""
import json
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from dotfiles import Dotfiles


@unittest.skipUnless(sys.platform == "linux", "The main clients run on Linux")
class ReportProfiles(unittest.TestCase):
    def test_only_chat_profiles_enable_the_installed_summary(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        dot = Dotfiles(home)
        name = "user-report@kvokka-harness-plugins"
        cache = "plugins/cache/kvokka-harness-plugins/user-report"
        installed = [home / base / cache / "1.0.0" for base in (".claude", ".codex")]
        for folder in installed:
            (folder / "hooks").mkdir(parents=True)
        (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({
            "plugins": {name: [{"scope": "user", "installPath": str(installed[0])}]},
        }))
        manifest = home / ".codex/.tmp/marketplaces/kvokka-harness-plugins/plugins/user-report/.codex-plugin/plugin.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps({"version": "1.0.0"}))
        coder = home / ".t3/codex-coder/config.toml"
        coder.parent.mkdir(parents=True)
        coder.write_text(f'[plugins."{name}"]\nenabled = true\n')
        for script, expected in (("report.mjs", False), ("report.py", False), ("summary.py", True)):
            for folder in installed:
                (folder / "hooks" / script).touch()
            chat, worker = (json.loads(dot.deploy(path))["enabledPlugins"]
                            for path in (".claude/settings.json", ".t3/claude-coder/settings.json"))
            self.assertIs(chat[name], expected)
            self.assertIs((chat | worker)[name], False)
            self.assertIs(tomllib.loads(dot.deploy(".codex/config.toml"))["plugins"][name]["enabled"], expected)
            self.assertIs(tomllib.loads(dot.deploy(".t3/codex-coder/config.toml"))["plugins"][name]["enabled"], False)
        manifest.write_text(json.dumps({"version": "2.0.0"}))
        self.assertIs(tomllib.loads(dot.deploy(".codex/config.toml"))["plugins"][name]["enabled"], False)


if __name__ == "__main__":
    from runner import main
    main()
