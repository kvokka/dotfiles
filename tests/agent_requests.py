"""Use synthetic project credentials from both T3 clients against the local HTTPS origin, and install tools there."""

import json
import shutil
import time
import tomllib
from pathlib import Path

from agent_proxy import AgentProxy, HOST
from dotfiles import run_isolated

BUILD = "/client/v4/accounts/example/builds/triggers/sample/environment_variables"


class Requests(AgentProxy):
    def test_native_proxy_leaves_json_alone(self):
        result = self.launch(self.local / "agent-env", "session", "sh", "-ec",
                             'curl -sfS --max-time 3 -H "X-Other: $OTHER" --json '
                             '"{\\"key\\":\\"$OTHER\\"}" https://' + HOST + '/body; echo "$OTHER"')
        headers, data = self.server.posts.pop()
        self.assertTrue(headers.get("X-Other") == self.other)
        self.assert_safe(data.decode())
        self.assertEqual(json.loads(data), {"key": result.strip()})

    def test_native_project_rules_replace_global_rules_but_keep_agent_secrets(self):
        # Why the interactive call isolates HOME even with -c and --no-defaults.
        project = self.project / "fnox.toml"
        project.write_text(f"""
[profiles.agent.secrets]
[proxy]
allow_private = ["{HOST}:443"]
rules = [{{secret="OTHER", domain="{HOST}", methods=["GET"], paths=["/new"], header="X-Test"}}]
""")
        args = ["fnox", "--no-daemon", "--no-defaults", "-P", "agent", "-c", project]
        rules = self.call(*args, "proxy", "rules").stdout
        self.assertIn("paths=/new", rules)
        self.assertNotIn("/v1/", rules)
        # OTHER normally lives at the top level of this fixture. Put it in the same profile as the project.
        self.call("fnox", "-c", self.config, "-P", "agent", "set", "OTHER", "--provider", "age", input=self.other)
        env = self.env | {"FNOX_AGE_KEY_FILE": str(self.key), "SSL_CERT_FILE": str(self.home / "origin.pem")}
        command = [*args, "proxy", "run", "--", "curl", "-qsS", "--max-time", "3", "--variable", "%OTHER",
                   "--expand-header", "X-Test: {{OTHER}}", f"https://{HOST}/new"]
        result = run_isolated(command, cwd=self.project, env=env, timeout=5)
        self.assert_safe(result.stdout + result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.seen == [self.other])
        result = run_isolated(command, cwd=self.project, env=env | {"HOME": str(self.home / "isolated")}, timeout=5)
        self.assert_safe(result.stdout + result.stderr)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown secret", result.stderr)
        self.assertEqual(len(self.seen), 1)

    def prepare(self):
        self.dot.deploy(".t3/userdata/settings.json", ".t3/claude-coder/settings.json")
        self.instances = json.loads((self.home / ".t3/userdata/settings.json").read_text())["providerInstances"]
        self.card = self.home / ".t3/userdata/secrets/files/bearer"
        self.card.parent.mkdir(parents=True)
        self.card.write_text(self.other)
        self.project_file = self.project / "fnox.toml"
        self.project_file.write_text(self.config.read_text().split('[secrets]')[0] + '[profiles.agent.secrets]\n')
        for key, value in zip(("CLIENT", "TOKEN"), self.values):
            self.call("fnox", "-c", self.project_file, "-P", "agent", "set", key, "--provider", "age", input=value)
        self.original = self.project_file.read_text() + f"""
[proxy]
allow_private = ["{HOST}:443"]
rules = [
  {{secret="CLIENT", domain="{HOST}", methods=["GET"], paths=["/private"], header="X-ID"}},
  {{secret="TOKEN", domain="{HOST}", methods=["GET"], paths=["/private"], header="X-Test"}},
  {{secret="CLIENT", domain="{HOST}", methods=["PATCH"], paths=["{BUILD}"]}},
  {{secret="TOKEN", domain="{HOST}", methods=["PATCH"], paths=["{BUILD}"]}},
]
"""
        self.project_file.write_text(self.original)
        self.server.status = 200
        self.server.reply = json.dumps({"success": True, "echo": self.values + [self.other]}).encode()
        self.approved = self.home / ".config/fnox/projects/sample.toml"
        self.approved.parent.mkdir()
        shutil.copyfile(self.project_file, self.approved)
        self.read = f"agent-request GET https://{HOST}/private"
        self.build = f"agent-request PATCH https://{HOST}{BUILD} < ~/.t3/userdata/secrets/files/bearer"
        shutil.rmtree(self.home / ".config/mise")
        (self.home / ".config/mise").mkdir()
        (self.home / ".local/bin/python3").symlink_to("/usr/bin/python3")
        for client in ("claude", "codex"):
            fake = self.home / ".local/bin" / client
            fake.write_text('''#!/bin/sh
if [ "${0##*/}" = codex ]; then
    export CODEX_TOOL_CALL_ID=call MISE_CEILING_PATHS="$HOME"
    exec zsh -lc "$(cat command)"
fi
exec "$CLAUDE_CODE_SHELL_PREFIX" "$(cat command)"
''')
            fake.chmod(0o755)

    def run_client(self, name, command, error=None, sent=0):
        entry = self.instances[name]
        config = entry["config"]
        args = [config["binaryPath"].replace("~", str(self.home))]
        args.extend(config.get("launchArgs", "").replace("~", str(self.home)).split())
        env = {v["name"]: v["value"] for v in entry.get("environment", [])}
        if "homePath" in config:
            env["CODEX_HOME"] = config["homePath"].replace("~", str(self.home))
        (self.project / "command").write_text(command)
        before = len(self.server.requests)
        proc = run_isolated(args, cwd=self.project, env=self.env | env, timeout=6)
        self.assert_safe(proc.stdout + proc.stderr)
        self.assertEqual(list((self.home / ".local/state/agent-fnox").glob("request-*")), [])
        if error:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(error, proc.stderr)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(len(self.server.requests), before + sent)
        else:
            self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout

    def test_project_delivery(self):
        self.prepare()
        for client in ("claudeAgent", "codex"):
            with self.subTest(client=client):
                self.assertRegex(self.run_client(client, self.read), r"^HTTP 200\nfnox_proxy_[a-f0-9]+\n$")
                self.assertEqual(self.run_client(client, self.build), "HTTP 200\n")
                self.assertEqual(self.server.requests, [("/private", False), (BUILD, True)])
                self.server.requests.clear()
                headers = self.server.gets.pop()
                self.assertTrue([headers["X-ID"], headers["X-Test"]] == self.values)
                headers, data = self.server.posts.pop()
                self.assertTrue(headers["Authorization"] == "Bearer " + self.other)
                self.assertEqual(headers["Content-Type"], "application/json")
                self.assertTrue(json.loads(data) == {k: {"is_secret": True, "value": v}
                                                     for k, v in zip(("CLIENT", "TOKEN"), self.values)})
                self.run_client(client, self.read + "x", "operation absent")
                self.run_client(client, self.read.replace("GET", "PATCH") + " < /dev/null", "operation absent")
                self.run_client(client, self.build.split(" <")[0] + " < /dev/null", "supply the build API bearer")
                self.run_client(client, "echo x >> ~/.config/fnox/projects/sample.toml", "read-only")
                self.run_client(client, "cat ~/.secrets/ssh/kvokka-agent", "denied")
        for coder in ("claude-coder", "codex-coder"):
            for operation in (self.read, self.build.split(" <")[0]):
                self.run_client(coder, "unset AGENT_SANDBOX; " + operation, "start an interactive session")

    def test_project_cannot_approve_itself(self):
        self.prepare()
        for client in ("claudeAgent", "codex"):
            for replacement in [self.original.replace("/private", "/other"),
                                self.original.replace(HOST, "other.example.org"),
                                self.original.replace('header="X-ID"', 'header="Another"'),
                                self.original.replace('secret="CLIENT"', 'secret="OTHER"')]:
                self.project_file.write_text(replacement)
                command = self.read
                if "/other" in replacement:
                    command = command.replace("/private", "/other")
                if "other.example.org" in replacement:
                    command = command.replace(HOST, "other.example.org")
                self.run_client(client, command, "expected inline project credentials" if 'secret="OTHER"' in replacement
                                else "project operation is not approved")
        self.project_file.write_text(self.original)
        self.approved.write_text(self.original.replace("/private", "/revoked"))
        self.run_client("codex", self.read, "project operation is not approved")

    def test_restore_an_approved_route(self):
        self.prepare()
        self.project_file.write_text(self.original.replace("/private", "/other"))
        self.run_client("codex", self.read, "operation absent")
        self.project_file.write_text(self.original.replace(BUILD, "/unrelated") + "\n# local comment\n")
        self.assertTrue(self.run_client("codex", self.read).startswith("HTTP 200"))
        self.run_client("claudeAgent", self.build.replace(BUILD, "/unrelated"), "project operation is not approved")
        entries = tomllib.loads(self.original)["profiles"]["agent"]["secrets"]
        self.project_file.write_text(self.original.replace(entries["TOKEN"]["value"], entries["CLIENT"]["value"]))
        self.run_client("claudeAgent", self.build, "project operation is not approved")

    def test_refusals(self):
        self.prepare()
        self.server.redirects["/private"] = (307, f"https://{HOST}/other")
        self.run_client("codex", self.read, "HTTP 307", sent=1)
        self.assertEqual(self.server.requests, [("/private", False)])
        self.server.status = 403
        self.run_client("claudeAgent", self.build, "HTTP 403", sent=1)
        self.server.status = 200
        self.server.reply = json.dumps({"success": False, "message": self.other}).encode()
        self.run_client("codex", self.build, "did not confirm success", sent=1)
        self.server.reply = self.other.encode()
        self.run_client("codex", self.build, "delivery unconfirmed", sent=1)
        self.server.reply = b'{"success":true}'
        self.assertEqual(self.run_client("codex", self.build), "HTTP 200\n")

    def test_restart_and_stop_of_a_daemon(self):
        self.prepare()
        called = self.home / "called"
        for name, answer in (("pitchfork", "[ $2 != sshd ] || { echo no such daemon; exit 1; }"), ("dotfiles-pager", "")):
            fake = self.home / ".local/bin" / name
            fake.write_text(f'#!/bin/sh\necho "{name} $* $PITCHFORK_DAEMON_ID" >> "$HOME/called"\n{answer}\n')
            fake.chmod(0o755)
        self.assertEqual(self.run_client("claudeAgent", "agent-request restart disk-guard"), "DONE restart disk-guard\n")
        self.assertEqual(self.run_client("codex", "agent-request stop mbx-gc"), "DONE stop mbx-gc\n")
        while len(called.read_text().splitlines()) < 3:  # the runner ends a test over its budget
            time.sleep(0.05)
        self.assertEqual(called.read_text().splitlines(), ["pitchfork restart disk-guard ", "pitchfork stop mbx-gc ",
                                                           "dotfiles-pager hook stop mbx-gc"])
        self.run_client("codex", "agent-request stop sshd", "no such daemon")
        for refused in ("restart t3", "stop agent-fnox", "stop pager", "restart --all", "restart disk-guard/../t3"):
            self.run_client("claudeAgent", f"agent-request {refused}", "expected restart or stop and one of")
        self.run_client("claude-coder", "agent-request restart disk-guard", "start an interactive session")
        self.assertEqual(len(called.read_text().splitlines()), 4)

    def test_nested_terminal_and_untrusted_path(self):
        self.prepare()
        fake = self.home / ".local/bin/fnox"
        fake.write_text("#!/bin/sh\nexit 1\n")
        fake.chmod(0o755)
        self.assertTrue(self.run_client("codex", self.read).startswith("HTTP 200"))
        launcher = self.local / "agent-env"
        output = self.launch(launcher, "session", launcher, "session", "sh", "-ec", self.read)
        self.assertTrue(output.startswith("HTTP 200"))
        self.assertEqual(len(self.server.requests), 2)

    def test_isolation(self):
        self.prepare()
        self.project_file.write_text(self.original.replace(BUILD, "/other"))
        shutil.copyfile(self.project_file, self.approved)
        self.run_client("codex", self.build.replace(BUILD, "/other"), "expected an exact build variables")
        self.project_file.write_text(self.original.replace('secret="CLIENT"', 'secret="OTHER"'))
        shutil.copyfile(self.project_file, self.approved)
        # OTHER exists only in the shared agent profile.
        self.run_client("codex", self.read, "expected inline project credentials")
        self.run_client("claudeAgent", self.build, "expected inline project credentials")
        self.project_file.write_text(self.original)
        self.call("fnox", "-c", self.project_file, "-P", "agent", "set", "TOKEN", "--provider", "age",
                  input=self.values[1] * 126)
        shutil.copyfile(self.project_file, self.approved)
        self.run_client("claudeAgent", self.build, "expected a build value")


class Tools(AgentProxy):
    def test_sessions_and_the_owner_share_the_tools_of_mise(self):
        shared = self.home / ".local/share/mise/installs"
        shutil.rmtree(self.home / ".config/mise")
        settings = {"MISE_OFFLINE": "1", "MISE_CEILING_PATHS": str(self.home), "MISE_TRUSTED_CONFIG_PATHS": str(self.project)}
        with (self.project / "mise.toml").open("w") as config:
            config.write("[tools]\n")
            for name in ("sample", "extra"):
                tool = self.project / name
                tool.write_text(f"#!/bin/sh\necho {name}\n")
                tool.chmod(0o755)
                config.write(f'"http:{name}" = {{version = "1.0.0", url = "{tool.as_uri()}"}}\n')
        owner = run_isolated(["mise", "install", "http:sample"], cwd=self.project, env=self.env | settings, timeout=6)
        self.assertEqual(owner.returncode, 0, owner.stderr)
        exports = " ".join(f"{name}='{value}'" for name, value in settings.items())
        result = self.launch(self.local / "agent-env", "session", "sh", "-ec", f"export {exports}; mise install && mise which sample && mise which extra")
        sample, extra = result.splitlines()
        self.assertTrue(Path(sample).is_relative_to(shared))
        self.assertTrue(Path(extra).is_relative_to(shared))
        owner = run_isolated(["mise", "which", "extra"], cwd=self.project, env=self.env | settings, timeout=6)
        self.assertEqual(owner.stdout.strip(), extra, owner.stderr)
