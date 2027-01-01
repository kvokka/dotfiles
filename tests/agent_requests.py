"""Use synthetic project credentials from both T3 clients against the local HTTPS origin."""

import hashlib
import json
import select
import shutil
import subprocess
import tomllib

from agent_proxy import AgentProxy, HOST
from dotfiles import REPOSITORY, kill, run_isolated


class Requests(AgentProxy):
    def test_native_proxy_leaves_json_alone(self):
        result = self.launch(self.local / "agent-env", "session", "sh", "-ec",
                             'curl -sfS --max-time 3 -H "X-Other: $OTHER" --json '
                             '"{\\"key\\":\\"$OTHER\\"}" https://' + HOST + '/body; echo "$OTHER"')
        headers, data = self.server.posts.pop()
        self.assertTrue(headers.get("X-Other") == self.other)
        self.assert_safe(data.decode())
        self.assertEqual(json.loads(data), {"key": result.strip()})

    def prepare(self):
        self.dot.deploy(".t3/userdata/settings.json", ".t3/claude-coder/settings.json")
        self.instances = json.loads((self.home / ".t3/userdata/settings.json").read_text())["providerInstances"]
        self.card = self.home / ".t3/userdata/secrets/files/bearer"
        self.card.parent.mkdir(parents=True)
        self.card.write_text(self.other)
        self.project_file = self.project / "fnox.toml"
        self.project_file.write_text('[profiles.agent.secrets]\n')
        for key, value in zip(("CLIENT", "TOKEN"), self.values):
            self.call("fnox", "-c", self.project_file, "-P", "agent", "set", key, "--provider", "age", input=value)
        self.original = self.project_file.read_text()
        self.server.status = 200
        self.server.reply = json.dumps({"success": True, "echo": self.values + [self.other]}).encode()
        self.grants = self.home / ".config/fnox/requests"
        self.grants.mkdir()
        self.read = self.grants / "read.toml"
        self.write = self.grants / "build.toml"
        self.install()
        config = REPOSITORY / "home/dot-config/mise/config.devcontainer.toml"
        run = tomllib.loads(config.read_text())["daemons"]["agent-requests"]["run"]
        run = run.replace("{{ env.HOME }}", str(self.home)).replace("env -i ", 'env -i SSL_CERT_FILE="$HOME/origin.pem" ')
        self.daemon = subprocess.Popen(["sh", "-c", run], cwd=self.home, env=self.env, start_new_session=True,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(kill, self.daemon)
        self.addCleanup(self.logs)
        self.assertTrue(select.select([self.daemon.stdout], [], [], 4)[0])
        self.assertEqual(self.daemon.stdout.readline(), "ready\n")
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

    def logs(self):
        self.daemon.terminate()
        logs = "".join(self.daemon.communicate(timeout=4))
        self.assert_safe(logs)
        self.assertFalse(logs, logs)
        state = self.home / ".local/state/agent-requests"
        self.assertCountEqual([path.name for path in state.iterdir()], ["lock", "request"])
        self.assert_safe((state / "lock").read_text())

    def install(self):
        entries = tomllib.loads(self.project_file.read_text())["profiles"]["agent"]["secrets"]
        self.digests = "".join(f'{k} = "{hashlib.sha256(v["value"].encode()).hexdigest()}"\n' for k, v in entries.items())
        self.read.write_text(f'url = "https://{HOST}/private"\nheaders = {{ X-ID = "CLIENT", X-Test = "TOKEN" }}\n'
                             '[sha256]\n' + self.digests)
        self.write.write_text(f'url = "https://{HOST}/build"\nbuilds = true\n[sha256]\n' + self.digests)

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
        self.project_file.write_text(self.original + '\n[proxy]\nrules = "invalid"\n[providers.age]\ntype = "invalid"\n')
        for client in ("claudeAgent", "codex"):
            with self.subTest(client=client):
                self.assertEqual(self.run_client(client, "agent-request --fingerprints CLIENT TOKEN"), self.digests)
                self.assertRegex(self.run_client(client, "agent-request read"), r"^HTTP 200\nfnox_proxy_[a-f0-9]+\n$")
                self.assertEqual(self.run_client(client, "agent-request build < ~/.t3/userdata/secrets/files/bearer"),
                                 "HTTP 200\n")
                self.assertEqual(self.server.requests, [("/private", False), ("/build", True)])
                self.server.requests.clear()
                headers = self.server.gets.pop()
                self.assertTrue([headers["X-ID"], headers["X-Test"]] == self.values)
                headers, data = self.server.posts.pop()
                self.assertTrue(headers["Authorization"] == "Bearer " + self.other)
                self.assertEqual(headers["Content-Type"], "application/json")
                self.assertTrue(json.loads(data) == {k: {"is_secret": True, "value": v}
                                                     for k, v in zip(("CLIENT", "TOKEN"), self.values)})
                self.run_client(client, "agent-request other", "no installed grant")
                self.run_client(client, "agent-request build < /dev/null", "supply the build API bearer")
                self.run_client(client, "echo x >> ~/.config/fnox/requests/read.toml", "denied")
                self.run_client(client, "cat ~/.secrets/ssh/kvokka-agent", "denied")
        for coder in ("claude-coder", "codex-coder"):
            for operation in ("read", "build"):
                self.run_client(coder, f"unset NONO_PROFILE; agent-request {operation}", "interactive grant required")

    def test_refusals_and_rotation(self):
        self.prepare()
        changed = self.original.replace("CLIENT", "SWAP").replace("TOKEN", "CLIENT").replace("SWAP", "TOKEN")
        self.project_file.write_text(changed)
        for client in ("claudeAgent", "codex"):
            for operation in ("read", "build < ~/.t3/userdata/secrets/files/bearer"):
                self.run_client(client, "agent-request " + operation, "differ from the approved ciphertexts")
        self.project_file.write_text(self.original)
        self.server.redirects["/private"] = (307, f"https://{HOST}/other")
        self.run_client("codex", "agent-request read", "HTTP 307", sent=1)
        self.assertEqual(self.server.requests, [("/private", False)])
        build = "agent-request build < ~/.t3/userdata/secrets/files/bearer"
        self.server.status = 403
        self.run_client("claudeAgent", build, "HTTP 403", sent=1)
        self.server.status = 200
        self.server.reply = json.dumps({"success": False, "message": self.other}).encode()
        self.run_client("codex", build, "did not confirm success", sent=1)
        self.server.reply = self.other.encode()
        self.run_client("codex", build, "delivery unconfirmed", sent=1)
        self.server.reply = b'{"success":true}'
        self.assertEqual(self.run_client("codex", build), "HTTP 200\n")
        self.write.unlink()
        self.run_client("codex", build, "no installed grant")

    def test_socket_requires_open_current_grant(self):
        self.prepare()
        # The socket can be reached even without the client. A copied grant and O_PATH confer no rights.
        (self.project / "copy").write_text(self.read.read_text().replace("/private", "/other"))
        (self.project / "probe").write_text('''import json, os, socket, sys, tomllib
from pathlib import Path
home = Path.home()
policy = home / ".config/fnox/requests/read.toml"
entries = tomllib.loads(Path("fnox.toml").read_text())["profiles"]["agent"]["secrets"]
values = {k: v["value"] for k, v in entries.items()}
fd = os.open("copy", os.O_RDONLY) if sys.argv[1] == "copy" else os.open(policy, os.O_PATH)
os.chdir(home / ".local/state/agent-requests")
with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as conn:
    conn.settimeout(2)
    conn.connect("request")
    socket.send_fds(conn, [json.dumps([1, "read", values, ""]).encode()], [fd])
    print(conn.recv(512).decode())
''')
        for coder in ("codex-coder", "claude-coder"):
            for mode, error in (("copy", "wrong or replaced grant"), ("path", "expected a readable grant")):
                answer = self.run_client(coder, f"/usr/bin/python3 -I probe {mode}")
                self.assertEqual(answer.strip(), "refused: " + error)
        self.assertFalse(self.server.requests)
        self.assertTrue(self.run_client("codex", "agent-request read").startswith("HTTP 200"))
        self.assertEqual(self.server.requests, [("/private", False)])

    def test_changed_operation(self):
        self.prepare()
        initial = self.read.read_text()
        for change, reason in [
            (initial.replace("https://", "http://"), "exact HTTPS URL"),
            (initial.replace("/private", "/other/../private"), "exact HTTPS URL"),
            ("builds = true\n" + initial, "either headers or builds"),
            (initial.replace('X-ID = "CLIENT"', 'X-ID = "TOKEN"'), "invalid GET header mapping"),
        ]:
            self.read.write_text(change)
            self.run_client("codex", "agent-request read < /dev/null", reason)
        self.read.write_text(initial.replace("/private", "/updated"))
        self.server.files["/updated"] = b"sample page"
        self.assertEqual(self.run_client("codex", "agent-request read"), "HTTP 200\nsample page\n")
        self.assertEqual(self.server.requests, [("/updated", False)])

    def test_invalid_ciphertext_and_build_value(self):
        self.prepare()
        build = "agent-request build < ~/.t3/userdata/secrets/files/bearer"
        self.project_file.write_text('[profiles.agent.secrets]\nCLIENT = {value="aW52YWxpZA=="}\n')
        self.install()
        self.run_client("codex", build, "CLIENT needs an age ciphertext")
        self.project_file.write_text(self.original)
        self.call("fnox", "-c", self.project_file, "-P", "agent", "set", "TOKEN", "--provider", "age",
                  input=self.values[1] * 126)
        self.install()
        self.run_client("claudeAgent", build, "TOKEN needs a build value")
