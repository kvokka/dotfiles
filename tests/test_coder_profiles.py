"""Render the workflow profiles with an isolated home."""

import json
import os
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path


class CoderProfile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.source = self.home / "o/sample"
        self.source.mkdir(parents=True)
        self.templates = Path(__file__).resolve().parents[1] / "homedir"
        self.config = self.home / "chezmoi.toml"
        self.config.write_text(
            '[data.my_cli_llm_proxy]\nurl = "https://example.invalid/v1"\n'
        )

    def chezmoi(self, *args, previous=""):
        return subprocess.check_output(
            ["chezmoi", "-S", self.source, "-c", self.config, *args],
            cwd=self.source,
            env={"HOME": str(self.home), "PATH": os.environ["PATH"]},
            text=True,
            input=previous,
        )

    def test_chat_instructions_stay_out_of_workflow_profiles(self):
        for path in (
            ".chezmoitemplates/session.md",
            "dot_claude/CLAUDE.md.tmpl",
            "dot_codex/AGENTS.md.tmpl",
        ):
            target = self.source / path
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(self.templates / path, target)
        for name in ("claude-coder", "codex-coder"):
            path = f"dot_t3/{name}"
            shutil.copytree(self.templates / path, self.source / path)

        self.chezmoi("apply")
        chat = self.home / ".claude/CLAUDE.md"
        self.assertTrue(chat.read_text().strip())
        self.assertEqual(chat.read_text(), (self.home / ".codex/AGENTS.md").read_text())
        settings = json.loads((self.home / ".t3/claude-coder/settings.json").read_text())
        self.assertEqual(settings["claudeMdExcludes"], [str(chat)])
        self.assertFalse((self.home / ".t3/codex-coder/AGENTS.md").exists())

    def test_chat_and_workflow_plugins(self):
        plugins = ("before-after@kvokka-harness-plugins", "review-guard@kvokka-harness-plugins")
        capture = "before-after:before-after"
        for path in ("dot_claude/settings.json", "dot_t3/claude-coder/settings.json.tmpl"):
            settings = json.loads(self.chezmoi("execute-template", "-f", self.templates / path))
            for plugin in plugins:
                self.assertTrue(settings["enabledPlugins"][plugin])
            self.assertNotEqual(settings.get("skillOverrides", {}).get(capture), "off")
            self.assertIn("kvokka-harness-plugins", settings["extraKnownMarketplaces"])
        for scope in ("dot_codex", "dot_t3/codex-coder"):
            config = self.templates / scope / "modify_private_config.toml"
            profile = tomllib.loads(self.chezmoi("execute-template", "--with-stdin", "-f", config))
            for plugin in plugins:
                self.assertTrue(profile["plugins"][plugin]["enabled"])
            for skill in profile.get("skills", {}).get("config", []):
                if skill.get("name") in ("before-after", capture):
                    self.assertTrue(skill["enabled"])
            self.assertIn("kvokka-harness-plugins", profile["marketplaces"])

    def test_review_guard_scope(self):
        source = self.templates.parent
        mapping = json.loads((source / ".review-guard.json").read_text())
        self.assertCountEqual(mapping["areas"], [
            "homedir/dot_t3/workflows", "homedir/dot_claude/skills/project-bootstrap",
        ])
        self.assertTrue((source / mapping["record"]).read_text().strip())
        self.assertIn(f'({mapping["record"]})', (source / "AGENTS.md").read_text())

    def test_hook_declaration_and_saved_trust(self):
        home, project = self.home, self.source

        def render(previous):
            return self.chezmoi(
                "execute-template",
                "--with-stdin",
                "-f",
                self.templates / "dot_t3/codex-coder/modify_private_config.toml",
                previous=previous,
            )

        # A plugin can sort after the pinned hook and inherit its command in a malformed render.
        plugin_hash = "sha256:" + "a" * 64
        previous = f"""
[projects."{project}"]
trust_level = "untrusted"
[hooks.state."z:pre_tool_use:0:0"]
trusted_hash = "{plugin_hash}"
enabled = false
type = "command"
command = "exit 2"
"""
        first = render(previous)
        self.assertEqual(render(first), first)
        profile = tomllib.loads(first)
        self.assertEqual(
            profile["projects"][str(project)], {"trust_level": "untrusted"}
        )
        hooks = profile["hooks"]
        (group,) = hooks["PreToolUse"]
        self.assertEqual(group["matcher"], "mcp__t3_code__t3_mcp_server_update")
        (handler,) = group["hooks"]
        self.assertEqual(handler["type"], "command")
        self.assertIn("exit 2", handler["command"])
        self.assertEqual(
            hooks["state"]["z:pre_tool_use:0:0"],
            {"trusted_hash": plugin_hash, "enabled": False},
        )
        key = f"{home}/.t3/codex-coder/config.toml:pre_tool_use:0:0"
        self.assertEqual(
            hooks["state"][key],
            {
                "trusted_hash": "sha256:db9f272aeedf7c446fe836e5ceab23f2dc61efffbaaee6146dfdb04f50abf622"
            },
        )


if __name__ == "__main__":
    unittest.main()
