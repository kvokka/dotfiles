"""Use synthetic project credentials from both T3 clients against the local HTTPS origin."""

import json
import select
import subprocess
import shutil
import tomllib

from agent_proxy import AgentProxy, HOST
from dotfiles import kill, run_isolated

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
                self.run_client(client, "echo x >> ~/.config/fnox/projects/sample.toml", "denied")
                self.run_client(client, "cat ~/.secrets/ssh/kvokka-agent", "denied")
        for coder in ("claude-coder", "codex-coder"):
            for operation in (self.read, self.build.split(" <")[0]):
                self.run_client(coder, "unset NONO_PROFILE; " + operation, "start an interactive session")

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

    def test_t3_reopens_files_in_one_session_without_approved_projects(self):
        self.install_t3('''#!/usr/bin/python3 -I
import os, sys
from pathlib import Path
home = Path.home()
assert not {"AGENT_REQUEST", "OTHER", "NODE_OPTIONS", "T3CODE_HOME", "FNOX_AGE_KEY_FILE"} & os.environ.keys()
assert os.environ["T3CODE_THREAD_ID"] == "sample"
assert sys.argv[1:] == ["workflow", "questions", "--json"]
state = home / ".t3/userdata"
try:
    (state / "secrets/private").read_bytes()
except PermissionError:
    pass
else:
    sys.exit("unrelated private file opened")
for name in ["statev2.sqlite", "statev2.sqlite-wal", "statev2.sqlite-shm"]:
    with (state / name).open("a") as out:
        out.write("called")
print((state / "server-runtime.json").read_text())
''')
        data = self.home / ".t3/userdata"
        (data / "secrets").mkdir(parents=True, exist_ok=True)
        (data / "secrets/private").write_text("private")
        for name in ("t3", "nono"):
            fake = self.project / name
            fake.write_text("#!/bin/sh\nexit 93\n")
            fake.chmod(0o755)
        # The outer sandbox knows neither the original runtime file nor the replacement.
        script = """set -eu
test -n "$AGENT_REQUEST"
test "$(command -v t3)" = "$HOME/.config/docker-compose/local-dev/agent-bin/t3"
echo ready
while read -r line; do
    NODE_OPTIONS=unused PATH="$PWD:$PATH" "$HOME/.config/docker-compose/local-dev/agent-bin/t3" workflow questions --json
done
"""
        agent = subprocess.Popen([self.local / "agent-env", "session", "/bin/sh", "-c", script],
                                 env=self.env | {"T3CODE_THREAD_ID": "sample"}, cwd=self.project, start_new_session=True,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(kill, agent)

        def receive():
            self.assertTrue(select.select([agent.stdout], [], [], 4)[0])
            return agent.stdout.readline().strip()

        self.assertEqual(receive(), "ready")
        for value in ("first", "replaced"):
            for name in ("server-runtime.json", "statev2.sqlite", "statev2.sqlite-wal", "statev2.sqlite-shm"):
                tmp = data / "replacement"
                tmp.write_text(value)
                tmp.replace(data / name)
            agent.stdin.write("go\n")
            agent.stdin.flush()
            self.assertEqual(receive(), value)
            self.assertEqual((data / "statev2.sqlite-wal").read_text(), value + "called")
        self.assertEqual(agent.communicate(timeout=3), ("", ""))
        self.assertEqual(agent.returncode, 0)
        self.assertEqual(list((self.home / ".local/state/agent-fnox").glob("request-*")), [])

    def test_t3_with_project_requests_in_both_shells(self):
        self.prepare()
        self.install_t3('''#!/usr/bin/python3 -I
import sys
assert sys.argv[1:] == ["workflow", "show", "sample run", "--json"]
sys.stdout.buffer.write(b"x"*300000)
sys.stderr.write("diagnostic\\n")
sys.exit(17)
''')
        command = """t3 workflow show "sample run" --json >out 2>err
test "$?" = 17 && test "$(wc -c < out)" = 300000 && test "$(cat err)" = diagnostic || exit 1
""" + self.read
        for name in ("claudeAgent", "codex"):
            self.assertIn("HTTP 200", self.run_client(name, command))
        for name in ("claude-coder", "codex-coder"):
            self.run_client(name, "unset NONO_PROFILE; agent-request t3 workflow questions", "interactive session")

    def test_t3_session_rejects_other_targets_and_commands(self):
        self.install_t3("""#!/bin/sh
if [ -n "$AGENT_REQUEST" ]; then echo direct; else echo helper; fi
""")
        launcher = self.local / "agent-env"
        # --cli falls back inside the caller for unrelated commands and explicit alternative homes.
        # The helper must check independently when its client deliberately skips that routing.
        output = self.launch(launcher, "session", launcher, "session", "/bin/sh", "-ec", """
t3 --version
t3 workflow list --base-dir=/elsewhere
T3CODE_HOME=/elsewhere t3 workflow questions
t3 workflow questions
""")
        self.assertEqual(output.splitlines(), ["direct", "direct", "direct", "helper"])
        for args in (["serve"], ["workflow", "list", "--base-dir", "/elsewhere"],
                     ["workflow", "questions", "--base-dir=/elsewhere"], ["workflow", "store", "unknown"]):
            proc = run_isolated([launcher, "session", "agent-request", "t3", *args], env=self.env, cwd=self.project, timeout=4)
            self.assertEqual((proc.returncode, proc.stdout), (1, ""), proc.stderr)
            self.assertIn("unsupported session request", proc.stderr)
        output = self.launch(launcher, "session", "/bin/sh", "-ec", """
AGENT_REQUEST="${AGENT_REQUEST%% *} invalid" t3 workflow questions
""", expected_codes=(1,))
        self.assertEqual(output, "")

    def test_t3_does_not_run_bare_when_the_profile_is_invalid(self):
        self.install_t3("""#!/bin/sh
echo ran
""")
        profile = self.home / ".config/nono/profiles/agent-t3.json"
        profile.write_text("{ broken")
        proc = run_isolated([self.local / "agent-env", "session", "sh", "-c", "t3 workflow questions"],
                            cwd=self.project, env=self.env, timeout=5)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        self.assertIn("nono", proc.stderr)

    def test_t3_client_disconnect_releases_the_same_helper(self):
        self.install_t3("""#!/usr/bin/python3 -I
import os, signal, sys
if sys.argv[1:] == ["workflow", "questions"]:
    print(os.getpid(), flush=True)
    signal.pause()
print("done")
""")
        (self.home / ".local/state/nono-denials").mkdir(parents=True)
        # Hold one call open, then drop its client. The next call must see the previous CLI gone.
        result = self.launch(self.local / "agent-env", "session", "/usr/bin/python3", "-I", "-c", """
import os, subprocess
with subprocess.Popen(["t3", "workflow", "questions"], stdout=subprocess.PIPE, text=True) as client:
    pid = int(client.stdout.readline())
    client.terminate()
    client.wait(timeout=2)
subprocess.run(["t3", "workflow", "list"], timeout=3, check=True)
try:
    os.kill(pid, 0)
except ProcessLookupError:
    pass
else:
    raise SystemExit("orphaned CLI")
""")
        self.assertEqual(result, "done\n")
        # Each launch names its profile for the log of refusals.
        launched = [line.split("\t") for line in (self.home / ".local/state/nono-denials/launched").read_text().splitlines()]
        self.assertEqual([fields[1:] for fields in launched],
                         [["t3", f"pid-{pid}", str(self.home), "profile=agent-t3"] for pid, *_ in launched])
        self.assertEqual(len(launched), 2)
        self.assertEqual(list((self.home / ".local/state/agent-fnox").glob("request-*")), [])
