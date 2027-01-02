"""Run the agent proxy and its HTTPS origin in a disposable Linux home."""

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

from dotfiles import Dotfiles, REPOSITORY, kill, run_isolated

LOCAL = ".config/docker-compose/local-dev"
# fnox only substitutes on port 443. Use a separate loopback address per test.
HOST = os.environ.get("AGENT_TEST_ORIGIN", f"127.20.{secrets.randbelow(254)+1}.{secrets.randbelow(254)+1}")


class Origin(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def parse_request(self):
        if not super().parse_request():
            return False
        self.server.requests.append((self.path, "Authorization" in self.headers))
        expected = self.server.expected_bearer
        if expected and self.headers.get("Authorization") != f"Bearer {expected}":
            self.send_error(401)
            return False
        return True

    def do_GET(self):
        if redirect := self.server.redirects.get(self.path):
            status, target = redirect
            self.send_response(status)
            self.send_header("Location", target)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.server.gets.append(self.headers)
        value = self.headers.get("X-Test", "")
        self.server.seen.append(value)
        body = self.server.files.get(self.path, value.encode())
        self.send_response(200)
        self.send_header("X-Echo", value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PATCH(self):
        self.do_POST()

    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.posts.append((self.headers, data))
        if self.command == "PATCH":
            body = self.server.reply
            self.send_response(self.server.status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()


@unittest.skipUnless(sys.platform == "linux", "Linux session and command profiles")
class AgentProxy(unittest.TestCase):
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
        self.dot = Dotfiles(self.home)
        self.dot.deploy(".zshenv", ".t3/zsh", ".config/nono", LOCAL, ".local/bin", ".config/zshrc.d")
        # The installed programs normally live inside the home the profile grants.
        profile = self.home / ".config/nono/profiles/agent-cmd.json"
        tools = ", ".join(json.dumps(shutil.which(t)) for t in ("nono", "mise", "fnox", "python3"))
        profile.write_text(profile.read_text().replace('"read_file": [', f'"read_file": [{tools},'))
        # A malicious project must not get to choose the provider, destination or value.
        (self.project / "fnox.toml").write_text('[proxy]\nrules = "invalid"\n')
        self.origin()
        self.configure_proxy()
        self.env["PATH"] = f"{self.home}/.local/bin:{self.env['PATH']}"
        config = REPOSITORY / "home/dot-config/mise/config.devcontainer.toml"
        daemon = tomllib.loads(config.read_text())["daemons"]["agent-fnox"]
        run = daemon["run"].replace("{{ env.HOME }}", str(self.home))
        run = run.replace("env -i ", 'env -i SSL_CERT_FILE="$HOME/origin.pem" ')
        # The address of this test alone, where the port of the daemon is free.
        self.port = daemon["ready_port"]
        run = run.replace(f"--host 127.0.0.1 --port {self.port}", f"--host {HOST} --port {self.port}")
        self.assertIn(f"--host {HOST} ", run)
        self.launcher = subprocess.Popen(["sh", "-c", run], cwd=self.project, env=self.env, start_new_session=True,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.expect_warning = False
        self.addCleanup(kill, self.launcher)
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

    def install_t3(self, program):
        installs = self.home / ".local/share/mise/installs"
        nono = installs / "nono/global/nono"
        nono.parent.mkdir(parents=True)
        nono.symlink_to(shutil.which("nono"))
        cli = installs / "github-pingdotgg-t3code/global/t3"
        cli.parent.mkdir(parents=True)
        cli.write_text(program)
        cli.chmod(0o755)
        return cli

    def rpc(self, method, params):
        conn = http.client.HTTPConnection(HOST, self.port, timeout=4)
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
        return run_isolated(args, cwd=self.home, env=self.env, timeout=6, check=True, **kwargs)

    def set_secret(self, name, value):
        self.call("fnox", "set", name, "--provider", "age", "--config", self.config, input=value)

    def configure_proxy(self):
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

    def origin(self):
        self.call("openssl", "req", "-x509", "-nodes", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                  "-subj", "/CN=origin", "-keyout", "origin.key", "-out", "origin.pem",
                  "-addext", f"subjectAltName=IP:{HOST},IP:127.0.0.1", "-addext", "basicConstraints=critical,CA:FALSE")
        self.server = self.serve(HOST, 443)
        self.seen = self.server.seen

    def serve(self, host, port):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.home / "origin.pem", self.home / "origin.key")
        server = http.server.ThreadingHTTPServer((host, port), Origin)
        self.addCleanup(server.server_close)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        server.seen = []
        server.requests = []
        server.posts = []
        server.gets = []
        server.expected_bearer = None
        server.redirects = {}
        server.files = {}
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join, 1)
        self.addCleanup(server.shutdown)
        return server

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
                                      env=self.env | {"NONO_PROFILE": "agent-cmd"}, cwd=self.project, start_new_session=True,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(kill, self.agent)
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

    def launch(self, *args, expected_codes=(0,), **env):
        dirty = {"OTHER": self.values[0], self.name: self.values[0], "UNBOUND": self.values[0], "__MISE_ZSH_ACTIVATE_ENV": self.values[0],
                 "FNOX_AGE_KEY_FILE": str(self.key), "FNOX_AGE_KEY": self.values[0]}
        proc = run_isolated(args, env=self.env | dirty | env, cwd=self.project, timeout=8)
        self.assert_safe(proc.stdout + proc.stderr)
        self.assertNotIn("compdump", proc.stderr)
        self.assertIn(proc.returncode, expected_codes, proc.stderr)
        return proc.stdout
