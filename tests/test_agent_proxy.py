"""Exercise the Linux agent launchers and fnox against a disposable HTTPS origin."""

import concurrent.futures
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
        self.config.write_text(f'[providers.age]\ntype="age"\nrecipients=["{recipient}"]\n[secrets]\n[profiles.agent.secrets]\n')
        self.name = "K" + secrets.token_hex(6).upper() + "_API_KEY"
        self.values = [secrets.token_hex(20) for _ in range(2)]
        self.other = secrets.token_hex(20)
        self.set_secret("OTHER", self.other)
        with self.config.open("a") as f:
            f.write(f"""
[proxy]
allow_private = ["{HOST}:443"]
[[proxy.rules]]
secret = "OTHER"
domain = "{HOST}"
header = "X-Other"
""")
        self.dot = Dotfiles(self.home)
        self.dot.deploy(".zshenv", ".t3/zsh", ".config/nono", LOCAL, ".local/bin", ".config/zshrc.d/800-secrets.zsh")
        # The installed programs normally live inside the home the profile grants.
        profile = self.home / ".config/nono/profiles/agent-base.json"
        tools = ", ".join(json.dumps(shutil.which(t)) for t in ("nono", "mise", "fnox", "python3"))
        profile.write_text(profile.read_text().replace('"read_file": [', f'"read_file": [{tools},'))
        # A malicious project must not get to choose the provider, destination or value.
        (self.project / "fnox.toml").write_text('[proxy]\nrules = "invalid"\n')
        self.origin()
        self.env["PATH"] = f"{self.home}/.local/bin:{self.env['PATH']}"
        self.launcher = subprocess.Popen([self.local / "agent-service"], cwd=self.project,
                                      env=self.env | {"SSL_CERT_FILE": str(self.home / "origin.pem")},
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.shutdown)
        deadline = time.monotonic() + 5
        while not (self.home / ".local/state/agent-fnox/public/launch").is_socket():
            self.assertIsNone(self.launcher.poll())
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)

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
        self.assertEqual(self.launcher.returncode, 143, logs)  # socat reports SIGTERM as 128 + 15
        self.assert_safe(logs)

    def assert_safe(self, text):
        if any(value in text for value in (*self.values, self.other)):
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
        dirty = {"OTHER": self.values[0], self.name: self.values[0], "__MISE_ZSH_ACTIVATE_ENV": self.values[0],
                 "FNOX_AGE_KEY_FILE": str(self.key), "FNOX_AGE_KEY": self.values[0]}
        proc = subprocess.run(args, env=self.env | dirty | env, cwd=self.project,
                              text=True, capture_output=True, timeout=8)
        self.assert_safe(proc.stdout + proc.stderr)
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
        cli = self.home / ".local/bin/t3"
        cli.write_text('#!/bin/sh\ntest "$*" = "workflow list" && echo listed\n')
        cli.chmod(0o755)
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
assert "FNOX_AGE_KEY_FILE" not in os.environ and "__MISE_ZSH_ACTIVATE_ENV" not in os.environ
assert os.environ["OTHER"].startswith("fnox_proxy_")
assert os.environ["MISE_DATA_DIR"] == str(home / ".cache/agent-mise")
assert os.environ["SESSION_HOLD_DIR"].endswith("/disk-guard/sessions")
if "--settings" in sys.argv:
    os.environ.update(json.loads(Path(sys.argv[-1]).read_text())["env"])
workflow = subprocess.run(["t3", "workflow", "list"], capture_output=True, timeout=4)
if os.environ.get("NONO_PROFILE"):
    assert workflow.returncode != 0 and not workflow.stdout
else:
    assert workflow.stdout == b"listed"+bytes([10]), workflow.stderr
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
                result = self.launch(*args, **env).splitlines()
                mask, key, cargo, sample = result[0].split(":")
                self.assertTrue(mask.startswith("fnox_proxy_"))
                self.assertFalse(key)
                self.assertEqual(cargo, str(self.home / ".cargo/agent") if "coder" in name else "")
                if name.startswith("codex"):
                    self.assertEqual(sample, "configured")
                else:
                    self.assertRegex(result[1], "^fnox_proxy_[0-9a-f]+$")
                    self.assertNotEqual(result[1], mask)

    def test_owner_and_terminal(self):
        (self.home / ".zshrc").write_text('mise_active() { return 0; }\nsource ~/.config/zshrc.d/800-secrets.zsh\n')
        personal = self.call("zsh", "-ic", '_fnox_hook; [[ $OTHER == "$(fnox get OTHER)" && -n $OTHER ]] && echo loaded')
        self.assertEqual(personal.stdout.strip(), "loaded")
        terminal = self.launch(self.local / "agent-env", "server", "zsh", "-ic",
                               'echo "$OTHER:$FNOX_AGE_KEY_FILE"; cat ~/.secrets/ssh/kvokka-agent 2>/dev/null && exit 1; exit 0')
        self.assertRegex(terminal.strip(), "^fnox_proxy_[a-f0-9]+:$")

    def test_command_owns_its_proxy(self):
        # Normal exit or a signal ends the command. Its CA disappears when fnox has stopped listening.
        def start():
            cmd = [self.local / "agent-env", "command", "/bin/sh", "-c",
                   'echo "$SSL_CERT_FILE"; read -r line; echo "$line"; exit 7']
            child = subprocess.Popen(cmd, env=self.env, cwd=self.project, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            self.addCleanup(self.reap, child)
            self.assertTrue(select.select([child.stdout], [], [], 5)[0])
            ca = Path(child.stdout.readline().strip())
            self.assertTrue(ca.is_file())
            return child, ca

        first, one = start()
        second, two = start()
        self.assertNotEqual(one, two)
        self.assertEqual(first.communicate("input\n", timeout=4), ("input\n", ""))
        self.assertEqual(first.returncode, 7)
        self.wait_for_removal(one)
        self.assertTrue(two.is_file())
        second.kill()
        second.wait(3)
        self.wait_for_removal(two)

    def reap(self, child):
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=3)

    def wait_for_removal(self, ca):
        deadline = time.monotonic() + 3
        while ca.exists():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)

    def test_t3_clients_reuse_the_server_proxy_until_a_tool_call(self):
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
        self.assertNotEqual(client, command)
        for path in (server, command):
            self.wait_for_removal(Path(path))

    def test_running_command_keeps_its_grant(self):
        # The first process has the old value, even for a request after the edit.
        self.config.write_text(self.config.read_text().replace("X-Other", "X-Test"))
        request = f'curl -fsS --max-time 4 -H "X-Test: $OTHER" https://{HOST}/ok'
        child = subprocess.Popen([self.local / "agent-env", "command", "sh", "-c",
                                  f'echo ready; read -r go; {request}'], env=self.env, cwd=self.project,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.reap, child)
        self.assertTrue(select.select([child.stdout], [], [], 5)[0])
        self.assertEqual(child.stdout.readline(), "ready\n")
        self.set_secret("OTHER", self.values[0])
        fresh = self.launch(self.local / "agent-env", "command", "sh", "-c", request)
        prior, err = child.communicate("go\n", timeout=5)
        self.assert_safe(prior + err)
        self.assertEqual(child.returncode, 0, err)
        self.assertNotEqual(fresh, prior)
        self.assertEqual(self.seen, [self.values[0], self.other])

    def test_live_rules(self):
        self.session_start()
        self.assertEqual(self.command(f'echo "${self.name}"'), "")
        original = self.config.read_text()
        self.set_secret(self.name, self.values[0])
        self.config.write_text(self.config.read_text() + f"""
[[proxy.rules]]
secret = "{self.name}"
domain = "{HOST}"
header = "X-Test"
methods = ["GET"]
paths = ["/ok"]
""")
        mask = self.command(f'echo "${self.name}"')
        self.assertRegex(mask, "^fnox_proxy_[0-9a-f]+$")

        def request(path="/ok", host=HOST):
            return f'curl -fsS --max-time 4 -H "X-Test: ${self.name}" https://{host}{path} && echo'

        echoed = self.command(request())
        self.assertRegex(echoed, "^fnox_proxy_[0-9a-f]+$")
        self.assertNotEqual(echoed, mask)
        self.assertEqual(self.seen, self.values[:1])
        self.assertEqual(self.command(request("/no")), "refused")
        self.assertEqual(self.command(request(host="127.0.0.2")), "refused")
        self.assertEqual(len(self.seen), 1)
        self.set_secret(self.name, self.values[1])

        def call(_):
            return self.launch(self.local / "agent-env", "command", "sh", "-c", request()).strip()

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            results = list(pool.map(call, range(4)))
        self.assertEqual(len(set(results)), 4)
        self.assertEqual(self.seen[1:], [self.values[1]] * 4)
        updated = self.config.read_text().replace('"/ok"', '"/new"')
        self.config.write_text(updated)
        self.assertEqual(self.command(request()), "refused")
        self.assertRegex(self.command(request("/new")), "^fnox_proxy_")
        self.config.write_text(updated.replace('header = "X-Test"', 'header = "Different"'))
        self.assertEqual(self.command(request("/new")), "refused")
        self.config.write_text("broken = [")
        self.assertEqual(self.command("echo should-not-run"), "refused")
        self.config.write_text(original)
        self.assertEqual(len(self.seen), 6)
        self.assertEqual(self.command(f'echo "${self.name}"'), "")


if __name__ == "__main__":
    if "AGENT_TEST_ORIGIN" in os.environ and "--authbound" not in sys.argv:
        os.execvp("authbind", ["authbind", sys.executable, "-B", *sys.argv, "--authbound"])
    unittest.main(argv=[arg for arg in sys.argv if arg != "--authbound"])
