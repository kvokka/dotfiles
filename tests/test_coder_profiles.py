"""Render the workflow profiles with an isolated home."""

import json
import os
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from dotfiles import REPOSITORY, Dotfiles

CLAUDE = (".claude/settings.json", ".t3/claude-coder/settings.json")
# The main Codex goes to Linux alone.
CODEX = (".codex", ".t3/codex-coder") if sys.platform == "linux" else (".t3/codex-coder",)

class CoderProfile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.dotfiles = Dotfiles(self.home)

    def claude(self, path):
        # The user's settings go to Linux alone.
        if path == ".claude/settings.json":
            return (REPOSITORY / "linux/dot-claude/settings.json").read_text()
        return self.dotfiles.deploy(path)

    def codex(self, folder, previous=None):
        """The config of Codex in this folder, deployed over what Codex wrote there."""
        config = self.home / folder / "config.toml"
        if previous is not None:
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_text(previous)
        return tomllib.loads(self.dotfiles.deploy(f"{folder}/config.toml"))

    def test_no_client_gets_a_global_project_instructions_file(self):
        self.dotfiles.deploy()
        for file in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".t3/codex-coder/AGENTS.md"):
            self.assertFalse((self.home / file).exists(), file)
        self.assertTrue(os.access(self.home / ".local/bin/codex-trusted", os.X_OK))

    def test_only_chat_clients_use_lurkomorye(self):
        chat, coder = (json.loads(self.claude(path)) for path in CLAUDE)
        self.assertEqual(chat["language"], "Русский в стиле Луркоморья")
        # Claude overlays --settings on the user's settings.
        self.assertEqual((chat | coder)["language"], "")
        instances = json.loads(self.dotfiles.deploy(".t3/userdata/settings.json"))["providerInstances"]
        coder_home = instances["codex-coder"]["config"]["homePath"].removeprefix("~/")
        self.assertNotIn("Луркоморья", self.codex(coder_home).get("developer_instructions", ""))
        if sys.platform == "linux":
            self.assertNotIn("homePath", instances["codex"]["config"])
            self.assertIn("Луркоморья", self.codex(".codex")["developer_instructions"])
            workflow = tomllib.loads(self.dotfiles.deploy(".config/t3-workflows/settings.toml"))
            self.assertEqual(workflow["owner"]["language"], "Русский")

    def test_codex_command_forwards_the_home_and_arguments(self):
        wrapper = self.home / ".local/bin" / ("agent-codex" if sys.platform == "linux" else "codex-trusted")
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$CODEX_HOME" "$@"\n')
        wrapper.chmod(0o700)
        commands = ".config/zshrc.d/510-agents.zsh"
        self.dotfiles.deploy(commands)
        output = subprocess.check_output(
            ["zsh", "-fc", 'mise_active() { return 0; }; source "$1"; CODEX_HOME="$HOME/custom" codex exec "two words"',
             "test", commands], cwd=self.home, env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"},
            text=True, timeout=5,
        )
        self.assertEqual(output.splitlines(), [str(self.home / "custom"), "exec", "two words"])

    def test_chat_and_workflow_plugins(self):
        plugin = "before-after@kvokka-harness-plugins"
        principles = "engineering-principles@engineering-principles"
        owner_skills = ("engineering-principles:project-bootstrap", "engineering-principles:laws-review")
        repositories = set()
        report = "user-report@kvokka-harness-plugins"
        hold = "session-hold@kvokka-harness-plugins"
        retired = "read-guard@kvokka-harness-plugins"
        capture = "before-after:before-after"
        for path in CLAUDE:
            settings = json.loads(self.claude(path))
            self.assertIs(settings["enabledPlugins"][plugin], "claude-coder" in path)
            self.assertTrue(settings["enabledPlugins"][principles])
            self.assertTrue(settings["enabledPlugins"][hold])
            source = settings["extraKnownMarketplaces"]["engineering-principles"]["source"]
            self.assertEqual(source["source"], "github")
            repositories.add(source["repo"])
            for skill in owner_skills:
                self.assertEqual(settings["skillOverrides"].get(skill) == "off", "claude-coder" in path)
            self.assertIs(settings["enabledPlugins"][report], False)
            self.assertNotIn(retired, settings["enabledPlugins"])
            self.assertNotEqual(settings.get("skillOverrides", {}).get(capture), "off")
            self.assertIn("kvokka-harness-plugins", settings["extraKnownMarketplaces"])
        [repo] = repositories
        self.assertTrue(repo.endswith("/engineering-principles"))
        keep = f"{principles}:hooks/hooks.json:user_prompt_submit:0:0"
        previous = f"""
model = "chosen-in-codex"
[hooks.state."{keep}"]
trusted_hash = "keep"
trusted_content_hash = "content"
"""
        for scope in CODEX:
            profile = self.codex(scope, previous)
            self.assertNotEqual(profile["model"], "chosen-in-codex")
            self.assertNotIn(retired, profile["plugins"])
            trusted = tomllib.loads(self.dotfiles.deploy(f"{scope}/trusted-marketplaces.toml"))["marketplaces"]
            self.assertEqual(set(trusted), {principles, hold})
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
            self.assertIs(profile["plugins"][plugin]["enabled"], scope == ".t3/codex-coder")
            self.assertTrue(profile["plugins"][principles]["enabled"])
            marketplace = profile["marketplaces"]["engineering-principles"]
            self.assertEqual(marketplace["source_type"], "git")
            self.assertEqual(marketplace["source"], f"https://github.com/{repo}.git")
            self.assertFalse(profile["plugins"].get(report, {}).get("enabled", False))
            disabled = {s.get("name") for s in profile.get("skills", {}).get("config", []) if not s["enabled"]}
            self.assertTrue(disabled.isdisjoint(("before-after", capture)))
            for skill in owner_skills:
                self.assertEqual(skill in disabled, scope == ".t3/codex-coder")
            self.assertIn("kvokka-harness-plugins", profile["marketplaces"])

    def test_chat_plugins_stay_out_of_the_workflow_profiles(self):
        chat, coder = (
            json.loads(self.claude(path))["enabledPlugins"]
            for path in CLAUDE
        )
        # Claude lays the profile over the user's settings: a plugin the profile does not name comes from there. The owner
        # turns these on for a chat.
        for name in ("project-video", "hyperframes", "user-report"):
            self.assertIs(chat[f"{name}@kvokka-harness-plugins"], False)
            self.assertIs(coder[f"{name}@kvokka-harness-plugins"], False)
        self.assertEqual({p for p, on in (chat | coder).items() if on}, {p for p, on in coder.items() if on})

        workflow = self.codex(".t3/codex-coder")
        self.assertFalse([name for name in workflow["plugins"] if name.startswith(("project-video@", "hyperframes@"))])
        self.assertNotIn("hyperframes", workflow["marketplaces"])

    @unittest.skipUnless(sys.platform == "linux", "the main Codex goes to Linux alone")
    def test_codex_gets_the_release_of_hyperframes_that_project_video_names(self):
        profile = self.codex(".codex")
        for plugin in ("project-video@kvokka-harness-plugins", "hyperframes@hyperframes"):
            self.assertIs(profile["plugins"][plugin]["enabled"], False)
        market = profile["marketplaces"]["hyperframes"]
        self.assertRegex(market["ref"], r"^v\d")
        self.assertEqual(market["sparse_paths"], [".agents", ".codex-plugin", "skills"])
        # Codex gets the release that the installed catalog of project-video names for Claude.
        catalog = self.home / ".codex/.tmp/marketplaces/kvokka-harness-plugins/.claude-plugin/marketplace.json"
        catalog.parent.mkdir(parents=True)
        entries = [{"name": "sample", "source": "./sample"}, {"name": "hyperframes", "source": {"ref": "v0.0.1-sample"}}]
        catalog.write_text(json.dumps({"plugins": entries}))
        self.assertEqual(self.codex(".codex")["marketplaces"]["hyperframes"], market | {"ref": "v0.0.1-sample"})
        catalog.write_text(json.dumps({"plugins": entries[:1]}))
        self.assertEqual(self.codex(".codex")["marketplaces"]["hyperframes"], market)

    def test_claude_refuses_the_mcp_update_by_a_hook(self):
        # T3 takes an MCP rule as covering every MCP tool and blocks the calls of MCP Apps.
        for path in CLAUDE:
            settings = json.loads(self.claude(path))
            rules = settings["permissions"]
            for rule in rules.get("deny", []) + rules.get("ask", []):
                self.assertNotRegex(rule.split("(")[0], r"^mcp__|\*")
        settings = json.loads(self.claude(".claude/settings.json"))
        [group] = settings["hooks"]["PreToolUse"]
        self.assertEqual(group["matcher"], "mcp__t3-code__t3_mcp_server_update")
        [hook] = group["hooks"]
        refused = subprocess.run(["sh", "-c", hook["command"]], capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("refused", refused.stderr)

    def test_hook_declaration_and_saved_trust(self):
        home, project = self.home, self.home / ".dotfiles"
        plugin_hash = "sha256:" + "a" * 64
        profile = self.codex(".t3/codex-coder", f"""
[projects."{home}/o/sample"]
trust_level = "untrusted"
[hooks.state."z:pre_tool_use:0:0"]
trusted_hash = "{plugin_hash}"
enabled = false
""")
        self.assertEqual(self.codex(".t3/codex-coder"), profile)
        self.assertEqual(profile["projects"][f"{home}/o/sample"], {"trust_level": "untrusted"})
        self.assertEqual(profile["projects"][str(project)], {"trust_level": "trusted"})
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
            {"trusted_hash": "sha256:b25b5d20d79e1465c5bbca7c5fa1bb4e0e41e18e18866565c1e3a15cbdabbc75"},
        )
        # Codex skips a hook without its hash in silence; the line itself is the one claude-coder gets.
        claude = json.loads(self.claude(".t3/claude-coder/settings.json"))
        self.assertEqual(hooks["SessionStart"], claude["hooks"]["SessionStart"])
        key = f"{home}/.t3/codex-coder/config.toml:session_start:0:0"
        self.assertEqual(
            hooks["state"][key],
            {"trusted_hash": "sha256:f7d49ea009934f508d09465398955c0fc1c197e4db2573da8f7ba45234e8f4ed"},
        )

    def test_nothing_that_runs_here_lies_in_a_working_copy(self):
        self.dotfiles.deploy()
        files = [*(self.home / ".config/mise").glob("*.toml"), *(self.home / scope / "config.toml" for scope in CODEX)]
        started = []
        for config in (tomllib.loads(file.read_text()) for file in files if file.name != "miserc.toml"):
            started += [json.dumps(config.get(part, {})) for part in ("daemons", "bootstrap", "tasks", "dotfile_groups")]
            started += [json.dumps(config.get("hooks", {}).get(event, [])) for event in ("PreToolUse", "SessionStart")]
        for path in (".claude/settings.json", ".t3/claude-coder/settings.json"):
            started.append(json.dumps(json.loads(self.claude(path)).get("hooks", {})))
        self.assertTrue(any(".t3/workflows" in text for text in started))
        self.assertEqual([text for text in started if "/proj/" in text], [])

    def test_both_coder_profiles_use_the_sandbox_and_keep_cargo_credentials_private(self):
        instances = json.loads(self.dotfiles.deploy(".t3/userdata/settings.json"))["providerInstances"]
        daemons = tomllib.loads((REPOSITORY / "home/dot-config/mise/config.devcontainer.toml").read_text())["daemons"]
        launch = daemons["t3"]["run"].replace("{{ env.HOME }}", str(self.home)).splitlines()
        self.assertEqual(daemons["t3"]["depends"], ["agent-fnox"])
        daemon = daemons["agent-fnox"]
        port = daemon["ready_port"]
        self.assertIn(f"--host 127.0.0.1 --port {port}", daemon["run"])
        endpoint = f"http://127.0.0.1:{port}/mcp"
        if sys.platform == "linux":
            mcp = json.loads(self.dotfiles.deploy(".config/docker-compose/local-dev/fnox-mcp.json"))
            self.assertEqual(mcp["mcpServers"]["fnox"], {"type": "http", "url": endpoint})
            self.assertEqual(json.loads(self.claude(CLAUDE[0]))["permissions"]["allow"], ["mcp__fnox__get_secret"])
            environment = {e["name"]: e["value"] for e in instances["claude-coder"]["environment"]}
            self.assertEqual(environment["NONO_PROFILE"], "agent-cmd")
        self.assertIn("agent-env server t3 serve", "\n".join(launch))

        # A new volume: T3 gets its saved identity before the server could make one.
        restore = launch.index(f"bun {self.home}/.t3/identity.mjs restore")
        self.assertLess(restore, next(n for n, line in enumerate(launch) if " t3 serve " in line))

        args = shlex.split(instances["claude-coder"]["config"]["launchArgs"])
        claude = json.loads(self.dotfiles.deploy(args[args.index("--settings") + 1].removeprefix("~/")))
        self.assertEqual(claude["env"]["NONO_PROFILE"], "agent-cmd")
        # Claude's native file tools bypass the shell prefix.
        for tool in ("Read", "Edit"):
            self.assertIn(f"{tool}(~/.cargo/credentials*)", claude["permissions"]["deny"])

        instance = instances["codex-coder"]
        env = {entry["name"]: entry["value"] for entry in instance["environment"]}
        self.assertEqual(env["NONO_PROFILE"], "agent-cmd")
        self.assertNotIn("CODEX_TRUSTED_MARKETPLACES", env)
        for name in ("codex", "codex-coder"):
            binary = "agent-codex" if sys.platform == "linux" else "codex-trusted"
            self.assertEqual(instances[name]["config"]["binaryPath"], f"~/.local/bin/{binary}")
        if sys.platform == "linux":
            for name in ("claudeAgent", "claude-coder"):
                self.assertEqual(instances[name]["config"]["binaryPath"], "~/.local/bin/agent-claude")
        for home in CODEX:
            profile = self.codex(home)
            self.assertFalse(profile["features"]["shell_snapshot"])
            if sys.platform == "linux":
                self.assertEqual(profile["mcp_servers"]["fnox"], {"url": endpoint})


if __name__ == "__main__":
    from runner import main
    main()
