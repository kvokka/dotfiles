"""Render the workflow profiles with an isolated home."""

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from dotfiles import REPOSITORY, Dotfiles

CLAUDE = (".claude/settings.json", ".t3/claude-coder/settings.json")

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

    def test_chat_instructions_stay_out_of_workflow_profiles(self):
        self.dotfiles.deploy()
        chat = self.home / ".claude/CLAUDE.md"
        self.assertTrue((self.home / ".codex/AGENTS.md").read_text().strip())
        if sys.platform == "linux":
            self.assertEqual(chat.read_text(), (self.home / ".codex/AGENTS.md").read_text())
        settings = json.loads((self.home / ".t3/claude-coder/settings.json").read_text())
        self.assertEqual(settings["claudeMdExcludes"], [str(chat)])
        # An absent key would take the language of the user's settings.
        self.assertEqual(settings["language"], "")
        self.assertFalse((self.home / ".t3/codex-coder/AGENTS.md").exists())
        self.assertTrue(os.access(self.home / ".local/bin/codex-trusted", os.X_OK))

    def test_codex_command_forwards_the_home_and_arguments(self):
        wrapper = self.home / ".local/bin/codex-trusted"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$CODEX_HOME" "$@"\n')
        wrapper.chmod(0o700)
        commands = REPOSITORY / "home/dot-config/zshrc.d/500-commands.zsh"
        output = subprocess.check_output(
            ["zsh", "-fc", 'mise_active() { return 0; }; source "$1"; CODEX_HOME="$HOME/custom" codex exec "two words"',
             "test", commands], cwd=self.home, env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"},
            text=True, timeout=5,
        )
        self.assertEqual(output.splitlines(), [str(self.home / "custom"), "exec", "two words"])

    def test_shared_roles_and_writer_skill(self):
        shared = REPOSITORY / "home/dot-config/mise/parts"
        for role in ("helper", "writer"):
            instructions = (shared / f"{role}.md").read_text()
            claude = self.dotfiles.deploy(f".t3/claude-coder/plugin/agents/{role}.md")
            codex = self.dotfiles.deploy(f".t3/codex-coder/agents/{role}.toml")
            metadata, body = claude.split("\n---\n\n", 1)
            self.assertEqual(body, instructions)
            self.assertEqual(tomllib.loads(codex)["developer_instructions"], instructions)
            self.assertEqual("  - docs-writing" in metadata, role == "writer")
            self.assertNotIn("before-after", claude)
            self.assertNotIn("before-after", codex)
        for app in ("agents", "claude") if sys.platform == "linux" else ("agents",):
            skill = self.dotfiles.deploy(f".{app}/skills/docs-writing/SKILL.md")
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
        for path in CLAUDE:
            settings = json.loads(self.claude(path))
            self.assertTrue(settings["enabledPlugins"][plugin])
            self.assertTrue(settings["enabledPlugins"][principles])
            self.assertTrue(settings["enabledPlugins"][hold])
            source = settings["extraKnownMarketplaces"]["engineering-principles"]["source"]
            self.assertEqual(source["source"], "github")
            repositories.add(source["repo"])
            for skill in owner_skills:
                self.assertEqual(settings["skillOverrides"].get(skill) == "off", "claude-coder" in path)
            self.assertEqual(settings["enabledPlugins"][report], path == ".claude/settings.json")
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
        for scope in (".codex", ".t3/codex-coder"):
            profile = self.codex(scope, previous)
            self.assertNotEqual(profile["model"], "chosen-in-codex")
            self.assertNotIn(retired, profile["plugins"])
            trusted = tomllib.loads(self.dotfiles.deploy(f"{scope}/trusted-marketplaces.toml"))["marketplaces"]
            wanted = {principles, report, hold, "t3-run-card@loop-manager"} if scope == ".codex" else {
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
            self.assertEqual(profile["plugins"].get(report, {}).get("enabled", False), scope == ".codex")
            disabled = {s.get("name") for s in profile.get("skills", {}).get("config", []) if not s["enabled"]}
            self.assertTrue(disabled.isdisjoint(("before-after", capture)))
            for skill in owner_skills:
                self.assertEqual(skill in disabled, scope == ".t3/codex-coder")
            self.assertIn("kvokka-harness-plugins", profile["marketplaces"])

    def test_video_plugins_stay_in_the_chat(self):
        chat, coder = (
            json.loads(self.claude(path))["enabledPlugins"]
            for path in CLAUDE
        )
        for plugin in ("project-video@kvokka-harness-plugins", "hyperframes@kvokka-harness-plugins"):
            self.assertIs(chat[plugin], True)
        # Claude lays the profile over the user's settings: a plugin the profile does not name comes from there.
        self.assertEqual({p for p, on in (chat | coder).items() if on}, {p for p, on in coder.items() if on})

        workflow = self.codex(".t3/codex-coder")
        self.assertFalse([name for name in workflow["plugins"] if name.startswith(("project-video@", "hyperframes@"))])
        self.assertNotIn("hyperframes", workflow["marketplaces"])
        profile = self.codex(".codex")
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
            {"trusted_hash": "sha256:6b3a9adf36581cf55b86292b87c14366f79ed23bf9652bd56380fecbe1ff6489"},
        )
        # Codex skips a hook without its hash in silence; the line itself is the one claude-coder gets.
        claude = json.loads(self.claude(".t3/claude-coder/settings.json"))
        self.assertEqual(hooks["SessionStart"], claude["hooks"]["SessionStart"])
        key = f"{home}/.t3/codex-coder/config.toml:session_start:0:0"
        self.assertEqual(
            hooks["state"][key],
            {"trusted_hash": "sha256:6cc5d46a2c29da159c2719e45dfb387fe6c07a68ed00550608e1aadacb7d4e55"},
        )

    def test_a_start_of_t3_takes_the_skills_of_its_workflows(self):
        """Runs the daemon's script with stand-ins for all it calls."""
        daemons = tomllib.loads((REPOSITORY / "home/dot-config/mise/config.devcontainer.toml").read_text())["daemons"]
        script = daemons["t3"]["run"].replace("{{ env.HOME }}", str(self.home)).replace("/sys/fs/cgroup", f"{self.home}/none")
        programs = self.home / "programs"
        programs.mkdir()
        for name in ("bun", "fnox", "mise"):
            (programs / name).write_text(f'#!/bin/sh\necho {name} "$@"\n')
            (programs / name).chmod(0o755)

        def start():
            ended = subprocess.run(["sh", "-c", script], cwd=self.home, capture_output=True, text=True, timeout=10,
                                   env={"HOME": str(self.home), "PATH": f"{programs}:/usr/bin:/bin"})
            self.assertEqual(ended.stderr, "")
            self.assertIn("fnox exec -- t3 serve", ended.stdout)

        clients = [self.home / client / "skills" for client in (".claude", ".agents")]
        for skills in clients:
            (skills / "own").mkdir(parents=True)
        start()  # a new volume, before `ru sync`
        for skills in clients:
            self.assertEqual([path.name for path in skills.iterdir()], ["own"])

        clone = self.home / "proj/work/t3-workflows"
        (clone / "workflows").mkdir(parents=True)
        for skill in ("epic", "review-loop"):
            (clone / "skills" / skill).mkdir(parents=True)
            (clone / "skills" / skill / "SKILL.md").write_text("first")
            (clone / "skills" / skill / "old.md").touch()
            for skills in clients:
                (skills / skill).symlink_to(clone / "skills" / skill)  # what an earlier deployment left
        start()
        for skill in ("epic", "review-loop"):
            (clone / "skills" / skill / "SKILL.md").write_text("second")
            (clone / "skills" / skill / "old.md").unlink()
            for skills in clients:
                self.assertEqual((skills / skill / "SKILL.md").read_text(), "first")
        start()
        for skills in clients:
            self.assertEqual({path.name for path in skills.iterdir()}, {"own", "epic", "review-loop"})
            for skill in ("epic", "review-loop"):
                self.assertFalse((skills / skill).is_symlink())
                self.assertEqual([(path.name, path.read_text()) for path in (skills / skill).iterdir()], [("SKILL.md", "second")])

    def test_both_coder_profiles_use_the_sandbox_and_keep_cargo_credentials_private(self):
        instances = json.loads(self.dotfiles.deploy(".t3/userdata/settings.json"))["providerInstances"]
        daemons = tomllib.loads((REPOSITORY / "home/dot-config/mise/config.devcontainer.toml").read_text())["daemons"]
        launch = daemons["t3"]["run"].replace("{{ env.HOME }}", str(self.home)).splitlines()
        self.assertIn(f"export CLAUDE_CODE_SHELL_PREFIX={self.home}/.config/docker-compose/local-dev/cg-cmd", launch)
        self.assertIn(f"export ZDOTDIR={self.home}/.t3/zsh", launch)
        self.assertIn(f"export SESSION_HOLD_DIR={self.home}/.local/state/disk-guard/sessions", launch)

        self.assertIn(f"export T3CODE_WORKFLOWS={self.home}/proj/work/t3-workflows/workflows", launch)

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
            self.assertEqual(instances[name]["config"]["binaryPath"], "~/.local/bin/codex-trusted")
        # A Codex snapshot can restore the environment after nono filters it.
        profile = (REPOSITORY / "linux/dot-config/nono/profiles/agent-cmd.json").read_text()
        profile = json.loads(re.sub(r"(?m)^\s*//.*$", "", profile))
        codex = self.codex(instance["config"]["homePath"].removeprefix("~/"))
        dropped = set(profile["environment"]["deny_vars"])
        self.assertLessEqual(dropped | {"CARGO_HOME", "RUSTUP_HOME"}, set(codex["shell_environment_policy"]["exclude"]))


if __name__ == "__main__":
    unittest.main()
