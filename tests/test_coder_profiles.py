"""Render the workflow profiles with an isolated home."""

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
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
            '[data]\ngithub_login = "sample"\n[data.my_cli_llm_proxy]\n'
            'host = "example.invalid"\nurl = "https://example.invalid/v1"\n'
        )
        for path in (".chezmoitemplates/coder", "dot_t3/claude-coder", "dot_t3/codex-coder"):
            shutil.copytree(self.templates / path, self.source / path)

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
        self.chezmoi("apply")
        chat = self.home / ".claude/CLAUDE.md"
        self.assertTrue(chat.read_text().strip())
        self.assertEqual(chat.read_text(), (self.home / ".codex/AGENTS.md").read_text())
        settings = json.loads((self.home / ".t3/claude-coder/settings.json").read_text())
        self.assertEqual(settings["claudeMdExcludes"], [str(chat)])
        # An absent key would take the language of the user's settings.
        self.assertEqual(settings["language"], "")
        self.assertFalse((self.home / ".t3/codex-coder/AGENTS.md").exists())

    def test_codex_launcher_installs_without_t3_and_keeps_local_replacements(self):
        self.source = self.home / "o/standalone"
        launcher = Path("dot_local/bin/executable_codex-trusted")
        target = self.source / launcher
        target.parent.mkdir(parents=True)
        shutil.copyfile(self.templates / launcher, target)
        self.chezmoi("apply")
        self.assertFalse((self.home / ".t3").exists())
        installed = self.home / ".local/bin/codex-trusted"
        self.assertTrue(os.access(installed, os.X_OK))
        self.assertEqual(installed.read_bytes(), target.read_bytes())
        # Simulate a previously shipped launcher independently of changes to today's executable.
        old = self.home / ".t3/codex-coder/bin/codex-trusted"
        old.parent.mkdir(parents=True)
        old.write_text("previous executable")
        removal = (self.templates / ".chezmoiremove").read_text()
        legacy = "33bed6d353d13a0232ece7abcfd9bf0c3c555b55d0199687d76c9a1915e3a801"
        (self.source / ".chezmoiremove").write_text(removal.replace(legacy, hashlib.sha256(old.read_bytes()).hexdigest()))
        self.chezmoi("apply")
        self.assertFalse(old.exists())
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text("local change")
        self.chezmoi("apply", "--force")
        self.assertEqual(old.read_text(), "local change")

    def test_codex_command_forwards_the_home_and_arguments(self):
        wrapper = self.home / ".local/bin/codex-trusted"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$CODEX_HOME" "$@"\n')
        wrapper.chmod(0o700)
        commands = self.templates / "dot_config/zshrc.d/executable_500-commands.zsh"
        output = subprocess.check_output(
            ["zsh", "-fc", 'mise_active() { return 0; }; source "$1"; CODEX_HOME="$HOME/custom" codex exec "two words"',
             "test", commands], cwd=self.source, env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"},
            text=True, timeout=5,
        )
        self.assertEqual(output.splitlines(), [str(self.home / "custom"), "exec", "two words"])

    def test_shared_roles_and_writer_skill(self):
        shared = self.source / ".chezmoitemplates/coder"
        for role in ("helper", "writer"):
            instructions = (shared / f"{role}.md").read_text()
            claude = self.chezmoi("cat", f"~/.t3/claude-coder/plugin/agents/{role}.md")
            codex = self.chezmoi("cat", f"~/.t3/codex-coder/agents/{role}.toml")
            metadata, body = claude.split("\n---\n\n", 1)
            self.assertEqual(body, instructions)
            self.assertEqual(tomllib.loads(codex)["developer_instructions"], instructions)
            self.assertEqual("  - docs-writing" in metadata, role == "writer")
            self.assertNotIn("before-after", claude)
            self.assertNotIn("before-after", codex)

        # Render Codex first, with no Claude skills in either the source or the home.
        for app in ("agents", "claude"):
            path = f"dot_{app}/skills/docs-writing"
            shutil.copytree(self.templates / path, self.source / path)
            skill = self.chezmoi("cat", f"~/.{app}/skills/docs-writing/SKILL.md")
            self.assertEqual(skill, (shared / "docs-writing.md").read_text())

    def test_chat_and_workflow_plugins(self):
        plugin = "before-after@kvokka-harness-plugins"
        principles = "engineering-principles@engineering-principles"
        owner_skills = ("engineering-principles:project-bootstrap", "engineering-principles:laws-review")
        repositories = set()
        report = "user-report@kvokka-harness-plugins"
        hold = "session-hold@kvokka-harness-plugins"
        retired = "read-guard@kvokka-harness-plugins"
        capture = "before-after:before-after"
        for path in ("dot_claude/settings.json", "dot_t3/claude-coder/settings.json.tmpl"):
            settings = json.loads(self.chezmoi("execute-template", "-f", self.templates / path))
            self.assertTrue(settings["enabledPlugins"][plugin])
            self.assertTrue(settings["enabledPlugins"][principles])
            self.assertTrue(settings["enabledPlugins"][hold])
            source = settings["extraKnownMarketplaces"]["engineering-principles"]["source"]
            self.assertEqual(source["source"], "github")
            repositories.add(source["repo"])
            for skill in owner_skills:
                self.assertEqual(settings["skillOverrides"].get(skill) == "off", "claude-coder" in path)
            self.assertEqual(settings["enabledPlugins"][report], path == "dot_claude/settings.json")
            self.assertNotIn(retired, settings["enabledPlugins"])
            self.assertNotEqual(settings.get("skillOverrides", {}).get(capture), "off")
            self.assertIn("kvokka-harness-plugins", settings["extraKnownMarketplaces"])
        [repo] = repositories
        self.assertTrue(repo.endswith("/engineering-principles"))
        keep = f"{principles}:hooks/hooks.json:user_prompt_submit:0:0"
        previous = f"""
[plugins."{retired}"]
enabled = true
[hooks.state."{retired}:hooks/hooks.json:pre_tool_use:0:0"]
trusted_hash = "old"
[hooks.state."{retired}:hooks/hooks.json:post_tool_use:0:0"]
trusted_hash = "old"
[hooks.state."{keep}"]
trusted_hash = "keep"
trusted_content_hash = "content"
"""
        for scope in ("dot_codex", "dot_t3/codex-coder"):
            config = self.templates / scope / "modify_private_config.toml"
            rendered = self.chezmoi("execute-template", "--with-stdin", "-f", config, previous=previous)
            self.assertNotIn(retired, rendered)
            profile = tomllib.loads(rendered)
            trusted = tomllib.loads((config.parent / "private_trusted-marketplaces.toml").read_text())["marketplaces"]
            wanted = {principles, report, hold, "t3-run-card@loop-manager"} if scope == "dot_codex" else {
                principles, hold, *(f"{name}@kvokka-harness-plugins" for name in (
                    "context-budget", "shell-tools", "gate-guard", "writer-guard",
                )),
            }
            self.assertEqual(set(trusted), wanted)
            for plugin_id, pin in trusted.items():
                source, number = pin.split("#")
                self.assertRegex(number, r"^[1-9][0-9]*$")
                marketplace_id = plugin_id.split("@")[1]
                self.assertTrue(profile["plugins"][plugin_id]["enabled"])
                self.assertEqual(profile["marketplaces"][marketplace_id]["source"], f"https://github.com/{source}.git")
            self.assertIs(profile["features"]["plugins"], True)
            self.assertIs(profile["features"].get("remote_plugin"), False)
            self.assertEqual(profile["hooks"]["state"][keep], {
                "trusted_hash": "keep", "trusted_content_hash": "content",
            })
            self.assertTrue(profile["plugins"][plugin]["enabled"])
            self.assertTrue(profile["plugins"][principles]["enabled"])
            marketplace = profile["marketplaces"]["engineering-principles"]
            self.assertEqual(marketplace["source_type"], "git")
            self.assertEqual(marketplace["source"], f"https://github.com/{repo}.git")
            self.assertEqual(profile["plugins"].get(report, {}).get("enabled", False), scope == "dot_codex")
            disabled = {s.get("name") for s in profile.get("skills", {}).get("config", []) if not s["enabled"]}
            self.assertTrue(disabled.isdisjoint(("before-after", capture)))
            for skill in owner_skills:
                self.assertEqual(skill in disabled, scope == "dot_t3/codex-coder")
            self.assertIn("kvokka-harness-plugins", profile["marketplaces"])

    def test_video_plugins_stay_in_the_chat(self):
        chat, coder = (
            json.loads(self.chezmoi("execute-template", "-f", self.templates / path))["enabledPlugins"]
            for path in ("dot_claude/settings.json", "dot_t3/claude-coder/settings.json.tmpl")
        )
        for plugin in ("project-video@kvokka-harness-plugins", "hyperframes@kvokka-harness-plugins"):
            self.assertIs(chat[plugin], True)
        # Claude lays the profile over the user's settings: a plugin the profile does not name comes from there.
        self.assertEqual({p for p, on in (chat | coder).items() if on}, {p for p, on in coder.items() if on})

        def codex(scope):
            config = self.templates / scope / "modify_private_config.toml"
            return tomllib.loads(self.chezmoi("execute-template", "--with-stdin", "-f", config))

        workflow = codex("dot_t3/codex-coder")
        self.assertFalse([name for name in workflow["plugins"] if name.startswith(("project-video@", "hyperframes@"))])
        self.assertNotIn("hyperframes", workflow["marketplaces"])
        profile = codex("dot_codex")
        for plugin in ("project-video@kvokka-harness-plugins", "hyperframes@hyperframes"):
            self.assertIs(profile["plugins"][plugin]["enabled"], True)
        market = profile["marketplaces"]["hyperframes"]
        self.assertRegex(market["ref"], r"^v\d")
        self.assertEqual(market["sparse_paths"], [".agents", ".codex-plugin", "skills"])
        # Codex gets the release that the installed catalog of project-video names for Claude.
        catalog = self.home / ".codex/.tmp/marketplaces/kvokka-harness-plugins/.claude-plugin/marketplace.json"
        catalog.parent.mkdir(parents=True)
        entries = [{"name": "sample", "source": "./sample"}, {"name": "hyperframes", "source": {"ref": "v0.0.1-sample"}}]
        catalog.write_text(json.dumps({"plugins": entries}))
        self.assertEqual(codex("dot_codex")["marketplaces"]["hyperframes"], market | {"ref": "v0.0.1-sample"})
        catalog.write_text(json.dumps({"plugins": entries[:1]}))
        self.assertEqual(codex("dot_codex")["marketplaces"]["hyperframes"], market)

    def test_claude_refuses_the_mcp_update_by_a_hook(self):
        # T3 takes an MCP rule as covering every MCP tool and blocks the calls of MCP Apps.
        for path in ("dot_claude/settings.json", "dot_t3/claude-coder/settings.json.tmpl"):
            settings = json.loads(self.chezmoi("execute-template", "-f", self.templates / path))
            rules = settings["permissions"]
            for rule in rules.get("deny", []) + rules.get("ask", []):
                self.assertNotRegex(rule.split("(")[0], r"^mcp__|\*")
        settings = json.loads((self.templates / "dot_claude/settings.json").read_text())
        [group] = settings["hooks"]["PreToolUse"]
        self.assertEqual(group["matcher"], "mcp__t3-code__t3_mcp_server_update")
        [hook] = group["hooks"]
        refused = subprocess.run(["sh", "-c", hook["command"]], capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("refused", refused.stderr)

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
        group, *others = hooks["PreToolUse"]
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
        if sys.platform == "linux":
            (reader,) = others
            self.assertEqual(reader["matcher"], "*")
            self.assertIn("read-only.mjs", reader["hooks"][0]["command"])
        self.assertEqual(
            hooks["state"][f"{home}/.t3/codex-coder/config.toml:pre_tool_use:1:0"],
            {"trusted_hash": "sha256:6b3a9adf36581cf55b86292b87c14366f79ed23bf9652bd56380fecbe1ff6489"},
        )
        # Codex skips a hook without its hash in silence; the line itself is the one claude-coder gets.
        claude = json.loads(self.chezmoi("cat", "~/.t3/claude-coder/settings.json"))
        self.assertEqual(hooks["SessionStart"], claude["hooks"]["SessionStart"])
        key = f"{home}/.t3/codex-coder/config.toml:session_start:0:0"
        self.assertEqual(
            hooks["state"][key],
            {"trusted_hash": "sha256:6cc5d46a2c29da159c2719e45dfb387fe6c07a68ed00550608e1aadacb7d4e55"},
        )

    def test_both_coder_profiles_use_the_sandbox_and_keep_cargo_credentials_private(self):
        # Render T3 without consulting the user's secret store.
        (self.source / ".chezmoitemplates/fnox-get").touch()
        settings = self.templates / "dot_t3/private_userdata/modify_settings.json"
        instances = json.loads(self.chezmoi("execute-template", "--with-stdin", "-f", settings))["providerInstances"]
        daemon = self.templates / "dot_config/mise/config.devcontainer.toml.tmpl"
        launch = tomllib.loads(self.chezmoi("execute-template", "-f", daemon))["daemons"]["t3"]["run"].splitlines()
        self.assertIn(f"export CLAUDE_CODE_SHELL_PREFIX={self.home}/.config/docker-compose/local-dev/cg-cmd", launch)
        self.assertIn(f"export ZDOTDIR={self.home}/.t3/zsh", launch)
        self.assertIn(f"export SESSION_HOLD_DIR={self.home}/.local/state/disk-guard/sessions", launch)

        self.assertIn(f"export T3CODE_WORKFLOWS={self.home}/proj/work/t3-workflows/workflows", launch)

        # A new volume: T3 gets its saved identity before the server could make one.
        restore = launch.index(f"bun {self.home}/.t3/identity.mjs restore")
        self.assertLess(restore, next(n for n, line in enumerate(launch) if " t3 serve " in line))

        args = shlex.split(instances["claude-coder"]["config"]["launchArgs"])
        claude = json.loads(self.chezmoi("cat", args[args.index("--settings") + 1]))
        self.assertEqual(claude["env"]["NONO_PROFILE"], "agent-cmd")
        # Claude's native file tools bypass the shell prefix.
        for tool in ("Read", "Edit"):
            self.assertIn(f"{tool}(~/.cargo/credentials*)", claude["permissions"]["deny"])

        instance = instances["codex-coder"]
        env = {entry["name"]: entry["value"] for entry in instance["environment"]}
        self.assertEqual(env["NONO_PROFILE"], "agent-cmd")
        self.assertNotIn("CODEX_TRUSTED_MARKETPLACES", env)
        for name in ("codex", "codex-coder"):
            self.assertEqual(instances[name]["config"]["binaryPath"], "~/.local/bin/codex-trusted")
        # A Codex snapshot can restore the environment after nono filters it.
        profile = (self.templates / "dot_config/nono/profiles/agent-cmd.json").read_text()
        profile = json.loads(re.sub(r"(?m)^\s*//.*$", "", profile))
        codex = tomllib.loads(self.chezmoi("cat", instance["config"]["homePath"] + "/config.toml"))
        dropped = set(profile["environment"]["deny_vars"])
        self.assertLessEqual(dropped | {"CARGO_HOME", "RUSTUP_HOME"}, set(codex["shell_environment_policy"]["exclude"]))


if __name__ == "__main__":
    unittest.main()
