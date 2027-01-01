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

from dotfiles import REPOSITORY, Dotfiles, kill, run_isolated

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

    @unittest.skipUnless(sys.platform == "linux", "The skill goes to Linux alone")
    def test_claude_and_codex_get_the_same_skill(self):
        self.dotfiles.deploy()
        source = (REPOSITORY / "linux/dot-claude/skills/grilling/SKILL.md").read_text()
        for folder in (".claude", ".agents"):
            self.assertEqual((self.home / folder / "skills/grilling/SKILL.md").read_text(), source)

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
            if scope == ".codex":
                self.assertIs(profile["plugins"][plugin]["enabled"], False)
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

    def test_video_is_available_without_the_standalone_guides(self):
        for path in CLAUDE:
            plugins = json.loads(self.claude(path))["enabledPlugins"]
            self.assertTrue(plugins["project-video@kvokka-harness-plugins"])
            self.assertFalse(plugins["hyperframes@kvokka-harness-plugins"])
            self.assertFalse(plugins["user-report@kvokka-harness-plugins"])
        previous = """
[plugins."hyperframes@hyperframes"]
enabled = true
[plugins."sample@other"]
enabled = true
"""
        for scope in (".codex", ".t3/codex-coder"):
            profile = self.codex(scope, previous)
            self.assertTrue(profile["plugins"]["project-video@kvokka-harness-plugins"]["enabled"])
            self.assertFalse(profile["plugins"]["hyperframes@hyperframes"]["enabled"])
            self.assertTrue(profile["plugins"]["sample@other"]["enabled"])
            self.assertNotIn("hyperframes", profile["marketplaces"])
        enabled = {name for name, settings in profile["plugins"].items() if settings["enabled"]}
        self.assertEqual(enabled, {
            "engineering-principles@engineering-principles", "before-after@kvokka-harness-plugins",
            "session-hold@kvokka-harness-plugins", "project-video@kvokka-harness-plugins", "sample@other",
        })

    def test_macos_merges_only_the_video_settings_into_main_clients(self):
        # Exercise the macOS merge sources on Linux too, without installing macOS packages.
        config = self.home / ".config/mise"
        entries = tomllib.loads((config / "config.macos.toml").read_text())["dotfile_groups"]["macos"]["entries"]
        if sys.platform == "linux":
            linux = config / "config.linux.toml"
            lines = [line for line in linux.read_text().splitlines() if not line.startswith('"~/.codex/config.toml/')]
            mac = (config / "config.macos.toml").read_text().splitlines()
            start = lines.index("[dotfile_groups.linux.entries]") + 1
            lines[start:start] = [line for line in mac if '/video"' in line]
            linux.write_text("\n".join(lines) + "\n")
        for target in ("~/.claude/settings.json/video", "~/.codex/config.toml/video"):
            self.assertTrue(entries[target]["merge"])
        claude = self.home / CLAUDE[0]
        claude.parent.mkdir(exist_ok=True)
        claude.write_text('{"language":"Sample","enabledPlugins":{"other@sample":true}}')
        settings = json.loads(self.dotfiles.deploy(CLAUDE[0]))
        self.assertEqual(settings["language"], "Sample")
        self.assertTrue(settings["enabledPlugins"]["other@sample"])
        self.assertTrue(settings["enabledPlugins"]["project-video@kvokka-harness-plugins"])
        self.assertFalse(settings["enabledPlugins"]["hyperframes@kvokka-harness-plugins"])
        profile = self.codex(".codex", 'model = "sample"')
        self.assertEqual(profile["model"], "sample")
        self.assertTrue(profile["plugins"]["project-video@kvokka-harness-plugins"]["enabled"])
        self.assertFalse(profile["plugins"]["hyperframes@hyperframes"]["enabled"])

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

    def hooks(self, folder):
        """What the real Codex says about the hooks of this deployed config."""
        env = self.dotfiles.env | {"CODEX_HOME": str(self.home / folder), "TMPDIR": str(self.home)}
        server = subprocess.Popen(["codex", "app-server"], cwd=self.home, env=env, text=True, start_new_session=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(kill, server)
        for message in (
            {"id": 1, "method": "initialize", "params": {
                "clientInfo": {"name": "test", "version": "1"}, "capabilities": {"experimentalApi": True}}},
            {"method": "initialized"},
            {"id": 2, "method": "hooks/list", "params": {"cwds": [str(self.home)]}},
        ):
            print(json.dumps(message), file=server.stdin, flush=True)
        for line in server.stdout:
            answer = json.loads(line)
            if answer.get("id") == 2:
                (group,) = answer["result"]["data"]
                self.assertEqual(group["errors"] + group["warnings"], [])
                return group["hooks"]
        self.fail(server.stderr.read())

    def test_codex_trusts_the_hooks_of_its_configs(self):
        # Codex skips a hook without the hash of its declaration in silence.
        for folder in CODEX:
            config = self.codex(folder)
            declared = [handler["command"] for groups in config["hooks"].values() if isinstance(groups, list)
                        for group in groups for handler in group["hooks"]]
            self.assertTrue(declared)
            hooks = self.hooks(folder)
            self.assertCountEqual([hook["command"] for hook in hooks], declared)
            self.assertEqual({(hook["trustStatus"], hook["enabled"]) for hook in hooks}, {("trusted", True)})

    def test_codex_hooks_of_the_coder(self):
        hooks = self.codex(".t3/codex-coder")["hooks"]
        group, *others = hooks["PreToolUse"]
        self.assertEqual(group["matcher"], "mcp__t3_code__t3_mcp_server_update")
        (handler,) = group["hooks"]
        refused = subprocess.run(["sh", "-c", handler["command"]], capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("refused", refused.stderr)
        if sys.platform == "linux":
            (reader,) = others
            self.assertEqual(reader["matcher"], "*")
            self.assertIn("read-only.mjs", reader["hooks"][0]["command"])
        # The line is the one claude-coder gets.
        claude = json.loads(self.claude(".t3/claude-coder/settings.json"))
        self.assertEqual(hooks["SessionStart"], claude["hooks"]["SessionStart"])

    def test_an_apply_keeps_what_codex_wrote(self):
        home, plugin_hash = self.home, "sha256:" + "a" * 64
        profile = self.codex(".t3/codex-coder", f"""
[projects."{home}/o/sample"]
trust_level = "untrusted"
[hooks.state."z:pre_tool_use:0:0"]
trusted_hash = "{plugin_hash}"
enabled = false
""")
        self.assertEqual(self.codex(".t3/codex-coder"), profile)
        self.assertEqual(profile["projects"][f"{home}/o/sample"], {"trust_level": "untrusted"})
        self.assertEqual(profile["projects"][f"{home}/.dotfiles"], {"trust_level": "trusted"})
        self.assertEqual(profile["hooks"]["state"]["z:pre_tool_use:0:0"], {"trusted_hash": plugin_hash, "enabled": False})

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
        script = "linux/dot-config/docker-compose/local-dev/t3-server"
        self.assertEqual(daemons["t3"]["run"], f"exec {{{{ env.HOME }}}}/{script.replace('linux/dot-', '.')}")
        launch = (REPOSITORY / script).read_text().replace("\\\n  ", "").splitlines()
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
        self.assertIn('agent-env" server t3 serve', "\n".join(launch))

        # A new volume: T3 gets its saved identity before the server could make one.
        restore = launch.index('bun "$HOME/.t3/identity.mjs" restore')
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


@unittest.skipUnless(sys.platform == "linux", "T3 workflows run on Linux")
class VideoPlugins(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.dot = Dotfiles(self.home)
        for name in ("merge/codex-coder.toml.tera", "merge/codex.toml.tera", "linux/dot-claude/settings.json",
                     "home/dot-t3/claude-coder/settings.json"):
            template = self.home / ".dotfiles" / name
            template.write_text(template.read_text().replace("kvokka/", "o/").replace("kvokka-agent/", "o/"))
        task = self.home / ".config/mise/bootstrap-video"
        task.write_text(task.read_text().replace("kvokka/", "o/"))
        self.dot.deploy(".local/bin/codex-trusted", ".t3/codex-coder", ".t3/userdata/settings.json",
                        ".codex/config.toml", *CLAUDE)
        instances = json.loads((self.home / ".t3/userdata/settings.json").read_text())["providerInstances"]
        self.coder = self.home / instances["codex-coder"]["config"]["homePath"].removeprefix("~/")
        self.wrapper = self.home / ".local/bin/codex-trusted"
        # Only local Git can run. Codex expects HTTPS Git sources and a writable temporary directory.
        tmpdir = self.home / "tmp"
        tmpdir.mkdir()
        self.env = self.dot.env | {
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "TMPDIR": str(tmpdir), "GIT_ALLOW_PROTOCOL": "file",
            "MISE_OFFLINE": "1", "MISE_CEILING_PATHS": str(self.home), "MISE_TASK_RUN_AUTO_INSTALL": "false",
        }
        self.config = self.coder / "config.toml"
        self.catalogs = self.home / "o"
        self.catalogs.mkdir()

    def call(self, *args, check=True, **extra):
        result = run_isolated(args, cwd=self.home, env=self.env | extra, stdin=subprocess.DEVNULL, timeout=15)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def publish(self, market, name, version="1.0.0", hook=False, lazy=True):
        repo = self.catalogs / market
        if not repo.exists():
            self.call("git", "init", "-qb", "main", repo)
            self.call("git", "config", "--global", f"url.{repo.as_uri()}.insteadOf", f"https://github.com/o/{market}.git")
        root = "./" if market == "hyperframes" else f"./plugins/{name}"
        folder = repo / root
        catalog = repo / ".agents/plugins/marketplace.json"
        entries = json.loads(catalog.read_text())["plugins"] if catalog.exists() else []
        if not (folder / ".codex-plugin/plugin.json").exists():
            entries.append({"name": name, "source": {"source": "local", "path": root},
                            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                            "category": "Creativity"})
        names = [name, "hyperframes-cli"] if market == "hyperframes" else [name]
        skills = [f"./skills/{skill}" for skill in names] if market == "hyperframes" else "./skills/"
        for path, data in (
            (catalog, {"name": market, "plugins": entries}),
            (folder / ".codex-plugin/plugin.json", {"name": name, "version": version, "skills": skills}),
        ):
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(json.dumps(data))
        if market != "hyperframes":
            claude = repo / ".claude-plugin/marketplace.json"
            claude.parent.mkdir(exist_ok=True)
            plugins = [{"name": item["name"], "source": item["source"]["path"]} for item in entries]
            claude.write_text(json.dumps({"name": market, "owner": {"name": "Sample"}, "plugins": plugins}))
            manifest = folder / ".claude-plugin/plugin.json"
            manifest.parent.mkdir(exist_ok=True)
            manifest.write_text(json.dumps({"name": name, "version": version}))
            if lazy and name == "project-video":
                (folder / "prepare.py").write_text("# sample")
        for skill in names:
            file = folder / "skills" / skill / "SKILL.md"
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_text(f"---\nname: {skill}\ndescription: Sample {version}\n---\nSample\n")
        if hook:
            (folder / "hooks").mkdir()
            command = {"type": "command", "command": "echo sample"}
            (folder / "hooks/hooks.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [command]}]}}))
        self.call("git", "-C", repo, "add", ".")
        self.call("git", "-C", repo, "-c", "user.name=Sample", "-c", "user.email=test@example.invalid",
                  "commit", "-qm", name)
        if market == "hyperframes":
            self.call("git", "-C", repo, "tag", f"v{version}")

    def prompt(self, home=None):
        result = self.call(self.wrapper, "debug", "prompt-input", CODEX_HOME=str(home or self.coder))
        lines = (line for item in json.loads(result.stdout) for part in item.get("content", [])
                 for line in part.get("text", "").splitlines())
        return "\n".join(line for line in lines if "hyperframes" in line or "project-video" in line)

    def check_sessions(self, version):
        for home in (self.coder, self.home / ".codex"):
            prompt = self.prompt(home)
            self.assertEqual(prompt.count("project-video:project-video:"), 1, prompt)
            self.assertIn(f"/project-video/{version}/skills/project-video", prompt)
            self.assertNotIn("hyperframes:", prompt)
        for args in ([], ["--settings", str(self.home / CLAUDE[1])]):
            data = json.loads(self.call("claude", *args, "plugin", "list", "--json").stdout)
            video, = [item for item in data if item["id"] == "project-video@kvokka-harness-plugins"]
            self.assertTrue(video["enabled"])
            self.assertFalse(any(item["enabled"] for item in data if item["id"].startswith("hyperframes@")))
            self.assertEqual(video["version"], version)
            self.assertTrue((Path(video["installPath"]) / "prepare.py").is_file())

    def test_bootstrap_installs_and_repeats_in_all_profiles(self):
        self.publish("kvokka-harness-plugins", "project-video")
        for _ in range(2):
            self.call("mise", "bootstrap", "--only", "task", "--yes")
            self.check_sessions("1.0.0")

    def test_upgrade_replaces_old_plugin_and_leaves_old_guides_off(self):
        self.publish("kvokka-harness-plugins", "hyperframes", lazy=False)
        self.publish("kvokka-harness-plugins", "project-video", lazy=False)
        self.publish("hyperframes", "hyperframes")
        self.call("claude", "plugin", "marketplace", "add", "o/kvokka-harness-plugins")
        self.call("claude", "plugin", "install", "hyperframes@kvokka-harness-plugins")
        self.call("claude", "plugin", "install", "project-video@kvokka-harness-plugins")
        self.assertTrue(next(item["enabled"] for item in json.loads(self.call("claude", "plugin", "list", "--json").stdout)
                             if item["id"] == "hyperframes@kvokka-harness-plugins"))
        for home in (self.coder, self.home / ".codex"):
            env = {"CODEX_HOME": str(home)}
            self.call("codex", "plugin", "marketplace", "upgrade", "kvokka-harness-plugins", **env)
            self.call("codex", "plugin", "add", "project-video@kvokka-harness-plugins", **env)
            self.call("codex", "plugin", "marketplace", "add", "https://github.com/o/hyperframes.git", **env)
            self.call("codex", "plugin", "add", "hyperframes@hyperframes", **env)
            self.assertIn("hyperframes:hyperframes-cli", self.prompt(home))
        self.publish("kvokka-harness-plugins", "project-video", "2.0.0")
        self.dot.deploy(".t3/codex-coder", ".codex/config.toml", *CLAUDE)
        self.call("mise", "run", "--global", "bootstrap:video")
        self.check_sessions("2.0.0")

    def test_old_marketplace_cannot_report_a_successful_upgrade(self):
        self.publish("kvokka-harness-plugins", "project-video", lazy=False)
        result = self.call("mise", "run", "--global", "bootstrap:video", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("prepare.py", result.stderr)

    def test_refresh_never_approves_hooks_and_the_launcher_refuses_an_unverified_update(self):
        self.publish("kvokka-harness-plugins", "session-hold", hook=True)
        self.publish("kvokka-harness-plugins", "project-video", hook=True)
        policy = self.coder / "trusted-marketplaces.toml"
        policy.write_text('[marketplaces]\n"session-hold@kvokka-harness-plugins" = "o/kvokka-harness-plugins#123"\n')
        gh = self.home / "gh"
        gh.write_text('#!/bin/sh\necho "HTTP 403" >&2\nexit 1\n')
        gh.chmod(0o755)
        before = tomllib.loads(self.config.read_text())["hooks"]["state"]
        self.call("mise", "run", "--global", "bootstrap:video")
        result = self.call(self.wrapper, "debug", "prompt-input", check=False, CODEX_HOME=str(self.coder),
                           PATH=f"{self.home}:{self.env['PATH']}")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("HTTP 403", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(tomllib.loads(self.config.read_text())["hooks"]["state"], before)

    def test_unavailable_marketplace_stops_installation(self):
        result = self.call("mise", "run", "--global", "bootstrap:video", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("transport 'https' not allowed", result.stderr)
        self.assertNotIn("hyperframes:hyperframes", self.prompt())

    def test_catalog_without_the_requested_plugin_stops_installation(self):
        self.publish("kvokka-harness-plugins", "sample")
        result = self.call("mise", "run", "--global", "bootstrap:video", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("project-video", result.stderr)
        self.assertNotIn("hyperframes:hyperframes", self.prompt())


if __name__ == "__main__":
    from runner import main
    main()
