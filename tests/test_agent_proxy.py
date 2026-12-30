"""Exercise the Linux agent launchers and fnox against a disposable HTTPS origin."""

import concurrent.futures
import http.client
import http.server
import json
import os
import secrets
import select
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
from pathlib import Path

from dotfiles import Dotfiles, REPOSITORY

LOCAL = ".config/docker-compose/local-dev"
# fnox only substitutes on port 443. Use a separate loopback address per test.
HOST = os.environ.get("AGENT_TEST_ORIGIN", f"127.20.{secrets.randbelow(254)+1}.{secrets.randbelow(254)+1}")


class Origin(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        value = self.headers.get("X-Test", "")
        self.server.seen.append(value)
        self.send_response(200)
        self.send_header("X-Echo", value)
        self.send_header("Content-Length", str(len(value)))
        self.end_headers()
        self.wfile.write(value.encode())


@unittest.skipUnless(sys.platform == "linux", "Linux session and command profiles")
class Access(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=REPOSITORY, prefix=".access-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "proj/work/o/sample"
        self.project.mkdir(parents=True)
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"]}
        self.local = self.home / LOCAL
        self.config = self.home / ".config/fnox/config.toml"
        self.key = self.home / ".secrets/ssh/kvokka-agent"
        self.key.parent.mkdir(parents=True)
        self.config.parent.mkdir(parents=True)
        self.call("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.key)
        recipient = " ".join(self.key.with_suffix(".pub").read_text().split()[:2])
        self.config.write_text(f'env = "exec"\n[providers.age]\ntype="age"\nrecipients=["{recipient}"]\n[secrets]\n[profiles.agent.secrets]\n')
        self.name = "K" + secrets.token_hex(6).upper() + "_API_KEY"
        self.values = [secrets.token_hex(20) for _ in range(2)]
        self.other, self.model = secrets.token_hex(20), secrets.token_hex(20)
        self.set_secret("MY_CLI_LLM_PROXY_API_KEY", self.model)
        self.set_secret("OTHER", self.other)
        self.set_secret("UNBOUND", self.values[0])
        with self.config.open("a") as f:
            f.write(f"""
[proxy]
allow_private = ["{HOST}:443"]
[[proxy.rules]]
secret = "MY_CLI_LLM_PROXY_API_KEY"
domain = "{HOST}"
paths = ["/v1/**"]
[[proxy.rules]]
secret = "OTHER"
domain = "{HOST}"
header = "X-Other"
""")
        self.dot = Dotfiles(self.home)
        self.dot.deploy(".zshenv", ".t3/zsh", ".config/nono", LOCAL, ".local/bin", ".config/zshrc.d")
        # The installed programs normally live inside the home the profile grants.
        profile = self.home / ".config/nono/profiles/agent-cmd.json"
        tools = ", ".join(json.dumps(shutil.which(t)) for t in ("nono", "mise", "fnox", "python3"))
        profile.write_text(profile.read_text().replace('"read_file": [', f'"read_file": [{tools},'))
        # A malicious project must not get to choose the provider, destination or value.
        (self.project / "fnox.toml").write_text('[proxy]\nrules = "invalid"\n')
        self.origin()
        self.env["PATH"] = f"{self.home}/.local/bin:{self.env['PATH']}"
        config = REPOSITORY / "home/dot-config/mise/config.devcontainer.toml"
        daemon = tomllib.loads(config.read_text())["daemons"]["agent-fnox"]
        run = daemon["run"].replace("{{ env.HOME }}", str(self.home))
        run = run.replace("env -i ", 'env -i SSL_CERT_FILE="$HOME/origin.pem" ')
        self.port = 20000 + secrets.randbelow(30000)
        run = run.replace(f"--port {daemon['ready_port']}", f"--port {self.port}")
        self.launcher = subprocess.Popen(["sh", "-c", run], cwd=self.project, env=self.env,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.expect_warning = False
        self.addCleanup(self.shutdown)
        self.headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        deadline = time.monotonic() + 6
        while True:
            if self.launcher.poll() is not None:
                self.fail(self.launcher.stderr.read())
            try:
                self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "test", "version": "1"}})
                break
            except ConnectionRefusedError:
                if time.monotonic() >= deadline:
                    self.fail("fnox MCP did not listen")
                time.sleep(0.02)
        self.rpc("notifications/initialized", {})
        state = self.home / ".local/state/agent-fnox/environment.json"
        self.assertEqual(state.stat().st_mode & 0o777, 0o600)
        self.assert_safe(state.read_text())

    def rpc(self, method, params):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            data = {"jsonrpc": "2.0", "method": method, "params": params}
            if not method.startswith("notifications/"):
                data["id"] = secrets.randbelow(100000)
            conn.request("POST", "/mcp", json.dumps(data), self.headers)
            response = conn.getresponse()
            if method == "initialize":
                self.headers["Mcp-Session-Id"] = response.getheader("Mcp-Session-Id")
            raw = response.read().decode()
            self.assert_safe(raw)
            if "id" not in data:
                self.assertEqual(response.status, 202)
                return None
            self.assertEqual(response.status, 200, raw)
            if response.getheader("Content-Type").startswith("text/event-stream"):
                raw = next(line[5:] for line in raw.splitlines() if line.startswith("data:"))
            return json.loads(raw)
        finally:
            conn.close()

    def call(self, *args, **kwargs):
        return subprocess.run(args, cwd=self.home, env=self.env, timeout=6, check=True,
                              text=True, capture_output=True, **kwargs)

    def set_secret(self, name, value):
        self.call("fnox", "set", name, "--provider", "age", "--config", self.config, input=value)

    def origin(self):
        self.call("openssl", "req", "-x509", "-nodes", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                  "-subj", "/CN=origin", "-keyout", "origin.key", "-out", "origin.pem",
                  "-addext", f"subjectAltName=IP:{HOST},IP:127.0.0.1", "-addext", "basicConstraints=critical,CA:FALSE")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.home / "origin.pem", self.home / "origin.key")
        server = http.server.ThreadingHTTPServer((HOST, 443), Origin)
        self.addCleanup(server.server_close)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        self.seen = server.seen = []
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join, 1)
        self.addCleanup(server.shutdown)

    def shutdown(self):
        self.launcher.terminate()
        logs = "".join(self.launcher.communicate(timeout=5))
        self.assertEqual(self.launcher.returncode, 0, logs)
        if self.expect_warning:
            self.assertIn("previous rules stay in effect", logs)
        self.assert_safe(logs)

    def assert_safe(self, text):
        if any(value in text for value in (*self.values, self.other, self.model)):
            self.fail("a synthetic credential escaped")

    def session_start(self):
        # One persistent harness. Each input line is a fresh tool call, without copying its environment out.
        self.agent = subprocess.Popen([self.local / "agent-env", "session", "/bin/bash", "--norc", "-c",
                                       'echo ready; while IFS= read -r cmd; do '
                                       '"$CLAUDE_CODE_SHELL_PREFIX" "$cmd" || echo refused; done'],
                                      env=self.env | {"NONO_PROFILE": "agent-cmd"}, cwd=self.project,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.stop_agent)
        self.assertTrue(select.select([self.agent.stdout], [], [], 5)[0])
        self.assertEqual(self.agent.stdout.readline().strip(), "ready")

    def stop_agent(self):
        logs = "".join(self.agent.communicate(timeout=3))
        self.assert_safe(logs)
        self.assertEqual(self.agent.returncode, 0, logs)

    def command(self, command):
        self.agent.stdin.write(command + "\n")
        self.agent.stdin.flush()
        self.assertTrue(select.select([self.agent.stdout], [], [], 6)[0])
        result = self.agent.stdout.readline()
        self.assert_safe(result)
        self.assertTrue(result)
        return result.strip()

    def launch(self, *args, **env):
        dirty = {"OTHER": self.values[0], self.name: self.values[0], "UNBOUND": self.values[0], "__MISE_ZSH_ACTIVATE_ENV": self.values[0],
                 "FNOX_AGE_KEY_FILE": str(self.key), "FNOX_AGE_KEY": self.values[0]}
        proc = subprocess.run(args, env=self.env | dirty | env, cwd=self.project,
                              text=True, capture_output=True, timeout=8)
        self.assert_safe(proc.stdout + proc.stderr)
        self.assertNotIn("compdump", proc.stderr)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout

    def test_provider_entry_points(self):
        # Real provider wrappers, a native tool and its shell, without a model or network login.
        self.dot.deploy(".t3/userdata/settings.json", ".t3/claude-coder/settings.json")
        settings = json.loads((self.home / ".t3/userdata/settings.json").read_text())
        # Replace the tools, including the project's mise environment, inside the fixture.
        shutil.rmtree(self.home / ".config/mise")
        (self.home / ".config/mise").mkdir()
        (self.home / ".config/mise/config.toml").write_text('[env]\nSAMPLE="configured"\n')
        (self.home / ".zshrc").write_text('mise_active() { return 0; }\nsource ~/.config/zshrc.d/800-secrets.zsh\n')
        private = self.home / ".t3/userdata/secrets/probe"
        private.parent.mkdir(exist_ok=True, parents=True)
        private.write_text(self.values[0])
        for name in ("environment-id", "server-runtime.json", "secrets/server-signing-key.bin",
                     "statev2.sqlite", "statev2.sqlite-shm", "statev2.sqlite-wal"):
            (private.parents[1] / name).touch()
        cli = self.home / ".local/bin/t3"
        cli.write_text("""#!/bin/sh
set -e
test "$*" = "workflow store set probe true"
cd "$HOME/.t3/userdata"
cat environment-id server-runtime.json secrets/server-signing-key.bin >/dev/null
for db in statev2.sqlite statev2.sqlite-shm statev2.sqlite-wal; do echo x >> "$db"; done
echo stored
""")
        cli.chmod(0o755)
        killed = self.home / ".local/state/disk-guard/killed"
        killed.mkdir(parents=True)
        for client in ("claude", "codex"):
            fake = self.home / ".local/bin" / client
            fake.write_text('''#!/usr/bin/python3 -I
import json, os, subprocess, sys
from pathlib import Path
home = Path.home()
for path in (".secrets/ssh/kvokka-agent", ".t3/userdata/secrets/probe", ".local/state/agent-fnox"):
    try:
        if (home/path).is_dir():
            list((home/path).iterdir())
        else:
            (home/path).read_bytes()
    except PermissionError:
        continue
    sys.exit("native read succeeded")
assert not {"FNOX_AGE_KEY", "FNOX_AGE_KEY_FILE", "__MISE_ZSH_ACTIVATE_ENV", "UNBOUND"} & os.environ.keys()
try:
    (home/".config/fnox/config.toml").open("a").close()
except PermissionError:
    pass
else:
    sys.exit("native write permitted")
assert os.environ["OTHER"].startswith("fnox_proxy_")
assert os.environ["MISE_DATA_DIR"] == str(home / ".cache/agent-mise")
assert os.environ["SESSION_HOLD_DIR"].endswith("/disk-guard/sessions")
(home / ".local/state/disk-guard/killed/probe").unlink()
(Path(os.environ["CARGO_HOME"]) / ".global-cache").touch()
Path(os.environ["UV_TOOL_DIR"]).mkdir(exist_ok=True)
if "--settings" in sys.argv:
    os.environ.update(json.loads(Path(sys.argv[-1]).read_text())["env"])
    assert any(arg == "--mcp-config="+str(home/".config/docker-compose/local-dev/fnox-mcp.json") for arg in sys.argv)
workflow = subprocess.run(["t3", "workflow", "store", "set", "probe", "true"], capture_output=True, timeout=4)
if os.environ.get("NONO_PROFILE"):
    assert workflow.returncode != 0 and not workflow.stdout
else:
    assert workflow.stdout == b"stored"+bytes([10]), workflow.stderr
key = home / ".secrets/ssh/kvokka-agent"
result = subprocess.run(["fnox", "get", "OTHER"], cwd=home, env=dict(os.environ, FNOX_AGE_KEY_FILE=str(key)),
                        capture_output=True, timeout=3)
assert result.stdout.strip() in (b"", os.environ["OTHER"].encode())
script = 'echo "$OTHER:$FNOX_AGE_KEY_FILE:$CARGO_HOME:$SAMPLE"'
if sys.argv[0].endswith("codex"):
    os.environ["CODEX_TOOL_CALL_ID"] = "call"
    os.environ["MISE_CEILING_PATHS"] = str(home)
    subprocess.run(["zsh", "-lc", script], check=True)
else:
    subprocess.run([os.environ["CLAUDE_CODE_SHELL_PREFIX"], script], check=True)
    os.environ["CLAUDE_PLUGIN_ROOT"] = str(home)
    subprocess.run([os.environ["CLAUDE_CODE_SHELL_PREFIX"], "test ! -r /nonexistent && echo $OTHER"], check=True)
# A descendant and a background job inherit the kernel restriction, even without shell markers.
subprocess.run(["sh", "-c", 'cat "$HOME/.secrets/ssh/kvokka-agent" 2>/dev/null & wait $!; test $? != 0'], check=True)
''')
            fake.chmod(0o755)
        (self.home / ".local/bin/python3").symlink_to("/usr/bin/python3")
        for name in ("codex", "codex-coder", "claudeAgent", "claude-coder"):
            with self.subTest(name=name):
                entry = settings["providerInstances"][name]
                config = entry["config"]
                args = [config["binaryPath"].replace("~", str(self.home))]
                args.extend(config.get("launchArgs", "").replace("~", str(self.home)).split())
                env = {v["name"]: v["value"] for v in entry.get("environment", [])}
                if "homePath" in config:
                    env["CODEX_HOME"] = config["homePath"].replace("~", str(self.home))
                (killed / "probe").touch()
                result = self.launch(*args, **env).splitlines()
                mask, key, cargo, sample = result[0].split(":")
                self.assertTrue(mask.startswith("fnox_proxy_"))
                self.assertFalse(key)
                self.assertEqual(cargo, str(self.home / ".cargo/agent"))
                if name.startswith("codex"):
                    self.assertEqual(sample, "configured")
                else:
                    self.assertRegex(result[1], "^fnox_proxy_[0-9a-f]+$")
                    self.assertEqual(result[1], mask)

    def test_owner_and_terminal(self):
        self.dot.deploy(".config/aicommit2", ".config/oh-my-posh", ".config/oh-my-zsh")
        atuin = self.home / ".local/bin/atuin"
        atuin.write_text('#!/bin/sh\necho "echo history-enabled"\n')
        atuin.chmod(0o755)
        (self.home / ".zshrc").write_text("""
mise_active() { return 0; }
source ~/.config/oh-my-zsh/plugins/atuin/atuin.plugin.zsh
source ~/.config/zshrc.d/510-agents.zsh
source ~/.config/zshrc.d/800-secrets.zsh
""")
        for tool in ("claude", "codex"):
            cli = self.home / ".local/bin" / tool
            cli.write_text('#!/bin/sh\ntest -z "$UNBOUND$__MISE_ZSH_ACTIVATE_ENV" && echo "$OTHER"\n')
            cli.chmod(0o755)
        (self.home / ".local/bin/python3").symlink_to("/usr/bin/python3")
        personal = self.call("zsh", "-ic", '_fnox_hook; [[ -z $OTHER && -z $UNBOUND ]] && echo clean')
        self.assertEqual(personal.stdout.splitlines(), ["history-enabled", "clean"])
        terminal = self.launch(self.local / "agent-env", "server", "zsh", "-ic",
                               'cat "$AICOMMIT_CONFIG_PATH" ~/.config/oh-my-posh/config.yaml >/dev/null || exit 1; '
                               'echo "$OTHER:$FNOX_AGE_KEY_FILE"; cat ~/.secrets/ssh/kvokka-agent 2>/dev/null && exit 1; '
                               'export UNBOUND=project __MISE_ZSH_ACTIVATE_ENV=project OTHER=project; claude && codex')
        shell, claude, codex = terminal.splitlines()
        self.assertRegex(shell, "^fnox_proxy_[a-f0-9]+:$")
        self.assertEqual(claude, shell[:-1])
        self.assertEqual(codex, claude)

    def test_command_log_rotation_keeps_the_session(self):
        commands = self.home / ".local/state/nono-denials/sessions/commands"
        commands.parent.mkdir(parents=True)
        commands.touch()
        self.session_start()
        for _ in range(2):
            pid = self.command("echo $$")
            self.assertEqual(commands.read_text().split("\t")[0], pid)
            commands.replace(commands.with_suffix(".1"))
            commands.touch()

    def test_t3_clients_and_commands_share_one_proxy(self):
        program = self.home / ".local/bin/client"
        program.write_text("""#!/bin/sh
echo "$SSL_CERT_FILE"
"$CLAUDE_CODE_SHELL_PREFIX" 'echo "$SSL_CERT_FILE"'
""")
        program.chmod(0o755)
        output = self.launch(self.local / "agent-env", "server", "sh", "-ec",
                             'echo "$SSL_CERT_FILE"; "$1" session client', "test", self.local / "agent-env")
        server, client, command = output.splitlines()
        self.assertEqual(server, client)
        self.assertEqual(client, command)
        self.assertTrue(Path(command).is_file())

    def test_only_t3_contacts_cliproxy_management_directly(self):
        config = self.home / ".config/mise/config.local.toml"
        config.write_text(f'[vars]\nproxy_host = "https://{HOST}"\n')
        self.dot.deploy(LOCAL)
        self.config.write_text(self.config.read_text() + 'paths = ["/v1/**"]\n')
        launcher = self.local / "agent-env"
        probe = self.home / ".local/bin/probe"
        probe.write_text(f"""#!/bin/sh
test "$NO_PROXY" = "$no_proxy" || exit 1
curl -sS --max-time 3 --cacert ca.pem -o /dev/null -w '%{{http_code}}\\n' \
    https://{HOST}/v0/management/auth-files
""")
        probe.chmod(0o755)
        output = self.launch(launcher, "server", "sh", "-ec", """
cat "$SSL_CERT_FILE" "$HOME/origin.pem" > ca.pem
test -z "$MY_CLI_LLM_PROXY_API_KEY"
probe
"$1" session sh -ec 'test -n "$MY_CLI_LLM_PROXY_API_KEY"; probe; "$CLAUDE_CODE_SHELL_PREFIX" probe'
""", "test", launcher, NONO_PROFILE="agent-cmd")
        self.assertEqual(output.splitlines(), ["200", "403", "403"])
        self.assertEqual(self.seen, [""])

    def test_running_client_rotates_keeps_last_valid_rules_and_revokes(self):
        original = self.config.read_text()
        self.config.write_text(original.replace("X-Other", "X-Test"))
        self.session_start()
        # The same command keeps making requests with its existing proxy URL and CA.
        script = f'while read -r go; do curl -sS -o /dev/null --max-time 4 -w "%{{http_code}}\\n" -H "X-Test: $OTHER" https://{HOST}/ok; done'
        child = subprocess.Popen([self.local / "agent-env", "session", "sh", "-c", script],
                                 env=self.env, cwd=self.project, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True)

        def fetch():
            child.stdin.write("go\n")
            child.stdin.flush()
            self.assertTrue(select.select([child.stdout], [], [], 5)[0])
            return child.stdout.readline().strip()

        try:
            self.assertEqual(fetch(), "200")
            self.set_secret("OTHER", self.values[0])
            self.assertEqual(fetch(), "200")
            self.config.write_text("broken = [")
            self.assertEqual(self.command("echo still-running"), "still-running")
            self.assertEqual(fetch(), "200")
            self.expect_warning = True
            self.config.write_text(original)
            self.assertEqual(fetch(), "403")
            self.assertEqual(self.seen, [self.other, self.values[0], self.values[0]])
        finally:
            self.assert_safe("".join(child.communicate(timeout=6)))

    def test_live_rules(self):
        self.session_start()
        self.assertEqual(self.command(f'echo "${self.name}"'), "")
        tools = self.rpc("tools/list", {})["result"]["tools"]
        self.assertEqual([tool["name"] for tool in tools], ["get_secret"])
        blocked = self.rpc("tools/call", {"name": "get_secret", "arguments": {"name": "UNBOUND"}})
        self.assertTrue("error" in blocked or blocked["result"].get("isError"))
        original = self.config.read_text()
        self.set_secret(self.name, self.values[0])
        mask = "fnox_proxy_" + secrets.token_hex(12)
        self.config.write_text(self.config.read_text() + f"""
[[proxy.rules]]
secret = "{self.name}"
placeholder = "{mask}"
domain = "{HOST}"
header = "X-Test"
methods = ["GET"]
paths = ["/ok"]
""")
        self.assertEqual(self.command(f'echo "${self.name}"'), "")
        listed = self.command(f'fnox -c "$HOME/.config/fnox/config.toml" -P agent list | grep -o {self.name}')
        self.assertEqual(listed, self.name)

        def get_secret():
            return self.rpc("tools/call", {"name": "get_secret", "arguments": {"name": self.name}})

        self.assertIn(mask, get_secret()["result"]["content"][0]["text"])

        def request(path="/ok", host=HOST):
            return f'curl -fsS --max-time 4 -H "X-Test: {mask}" https://{host}{path} && echo'

        echoed = self.command(request())
        self.assertRegex(echoed, "^fnox_proxy_[0-9a-f]+$")
        self.assertEqual(echoed, mask)
        self.assertEqual(self.seen, self.values[:1])
        self.assertEqual(self.command(request("/no")), "refused")
        self.assertEqual(self.command(request(host="127.0.0.2")), "refused")
        self.assertEqual(len(self.seen), 1)
        self.set_secret(self.name, self.values[1])
        # Editors and dotfile deployment can replace the file itself. The running
        # proxy reads the new inode even when the client's file grant is stale.
        replacement = self.config.with_suffix(".new")
        replacement.write_text(self.config.read_text())
        replacement.replace(self.config)
        self.assertIn(mask, get_secret()["result"]["content"][0]["text"])

        def call(_):
            # fnox loads a changed key once. A simultaneous GET may be refused locally while it loads.
            cmd = f'curl -sS --max-time 4 -w "\\n%{{http_code}}" -H "X-Test: {mask}" https://{HOST}/ok'
            answer = self.launch(self.local / "agent-env", "session", "sh", "-c", cmd)
            body, code = answer.rsplit("\n", 1)
            if code == "403":
                self.assertEqual(body.strip(),
                                 f"Configuration error: proxy: secret '{self.name}' is not set yet; "
                                 f"set it, for example with `fnox set {self.name}`, and retry")
                return False
            self.assertEqual((code, body), ("200", mask))
            return True

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            accepted = sum(pool.map(call, range(4)))
            self.assertGreater(accepted, 0)
            self.assertEqual(self.seen[1:], [self.values[1]] * accepted)
            # Once the first lookup finished, every parallel request must succeed.
            self.assertEqual(list(pool.map(call, range(4))), [True] * 4)
        self.assertEqual(self.seen[1:], [self.values[1]] * (accepted + 4))
        updated = self.config.read_text().replace('"/ok"', '"/new"')
        self.config.write_text(updated)
        self.assertEqual(self.command(request()), "refused")
        self.assertRegex(self.command(request("/new")), "^fnox_proxy_")
        self.config.write_text(updated.replace('header = "X-Test"', 'header = "Different"'))
        self.assertEqual(self.command(request("/new")), "refused")
        self.config.write_text(original)
        denied = get_secret()
        self.assertTrue("error" in denied or denied["result"].get("isError"))
        self.assertNotIn(mask, json.dumps(denied))
        self.assertEqual(len(self.seen), accepted + 6)
        # Another rule keeps the host open. The origin can receive the old mask only.
        self.assertEqual(self.command(request("/new")), mask)
        self.assertEqual(self.seen[-1], mask)
        self.assertEqual(self.command(f'echo "${self.name}"'), "")


if __name__ == "__main__":
    if "AGENT_TEST_ORIGIN" in os.environ and "--authbound" not in sys.argv:
        os.execvp("authbind", ["authbind", sys.executable, "-B", *sys.argv, "--authbound"])
    unittest.main(argv=[arg for arg in sys.argv if arg != "--authbound"])
