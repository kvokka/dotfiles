"""Exercise the Linux agent launchers and fnox against a disposable HTTPS origin."""

import concurrent.futures
import json
import os
import secrets
import select
import shutil
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from agent_proxy import AgentProxy, HOST, LOCAL
from dotfiles import REPOSITORY
from public_links import GITHUB, HUB, public_rules


class Access(AgentProxy):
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


class Policy(unittest.TestCase):
    def test_generated_public_routes(self):
        settings = tomllib.loads((REPOSITORY / "home/dot-config/fnox/config.toml").read_text())
        actual = [rule for rule in settings["proxy"]["rules"] if rule["secret"] == "PUBLIC_LINK"]
        self.assertTrue(actual == public_rules(), "Refresh the public rules with python3 -B tests/public_links.py")


class PublicLinks(AgentProxy):
    def configure_proxy(self):
        self.cdn = self.serve("127.0.0.1", 0)
        shutil.copyfile(self.home / "origin.pem", self.project / "origin.pem")
        for name, value in zip(self.tokens, self.values):
            self.set_secret(name, value)
        settings = tomllib.loads((REPOSITORY / "home/dot-config/fnox/config.toml").read_text())
        proxy = settings["proxy"]
        self.download_rules = [rule for rule in proxy["rules"] if rule["secret"] == "HF_PUBLIC_DOWNLOAD"]
        # Keep all rules for one service, redirecting only its origin to the test server.
        rules = [rule for rule in proxy["rules"] if rule["domain"] == self.domain]
        with self.config.open("a") as config:
            for name in {rule["secret"] for rule in rules} - set(self.tokens):
                marker = settings["profiles"]["agent"]["secrets"][name]
                self.assertEqual(set(marker), {"default", "env"})
                config.write(f"\n[profiles.agent.secrets.{name}]\n")
                for key, value in marker.items():
                    config.write(f"{key} = {json.dumps(value)}\n")
            config.write(f'\n[proxy]\negress = "{proxy["egress"]}"\n')
            config.write(f'allow_private = ["{HOST}:443", "127.0.0.1:{self.cdn.server_port}"]\n')
            for rule in rules:
                config.write('[[proxy.rules]]\n')
                for key, value in (rule | {"domain": HOST}).items():
                    config.write(f'{key} = {json.dumps(value)}\n')

    def fetch(self, path, *options, token=None, blocked_tunnel=False, mode="session"):
        self.server.expected_bearer = self.values[self.tokens.index(token)] if token else None
        script = r"""
cat "$SSL_CERT_FILE" origin.pem > ca.pem
if [ -n "$0" ]; then
    mask=$(printenv "$0")
    set -- -H "Authorization: Bearer ${mask:?}" "$@"
fi
curl -sSL --max-time 4 --max-redirs 2 --noproxy "" --cacert ca.pem -o download "$@"
"""
        # curl reports a refused CONNECT as a connection or receive error.
        status = "%{http_connect}" if blocked_tunnel else "%{http_code}"
        return self.launch(self.local / "agent-env", mode, "sh", "-ec", script, token or "",
                           "-w", status, *options, f"https://{HOST}{path}", NONO_PROFILE="agent-cmd",
                           expected_codes=(7, 56) if blocked_tunnel else (0,))

    def check_links(self, pages, denied):
        for path in (*pages, "/o/sample/", "/setting/sample", "/settings-lab/sample", "/api2/sample"):
            with self.subTest(path=path):
                self.assertEqual(self.fetch(path), "200")
                self.assertEqual(self.server.requests, [(path, False)])
                self.server.requests.clear()
                for token in self.tokens:
                    self.assertEqual(self.fetch(path, token=token), "403")
                self.assertEqual(self.server.requests, [])
        for path in ("/settings/tokens", "/login/oauth", "/oauth/authorize", "/account/security",
                     "/admin/users", "/settings/tokens/", "/Settings/profile", "/%73ettings/keys", "/o/a%2Fb",
                     *(f"/{name}/sample" for name in self.reserved), *denied):
            with self.subTest(path=path):
                self.assertEqual(self.fetch(path), "403")
        for method in ("HEAD", "POST", "PATCH", "PUT", "DELETE"):
            with self.subTest(method=method):
                self.assertEqual(self.fetch("/o/sample", "-X", method, "-H", "Content-Length: 0"), "403")
        self.assertEqual(self.server.requests, [])


class GitHubLinks(PublicLinks):
    domain = "github.com"
    tokens = ("GITHUB_TOKEN", "MISE_GITHUB_TOKEN")
    reserved = GITHUB

    def test_repository_pages(self):
        self.check_links(
            ["/", "/o/sample", "/other-org/lib.v2/tree/main", "/o/sample/tree/main/src/lib",
             "/o/sample/blob/main/README.md", "/o/sample/blob/v2/docs/index.md"],
            ["/session/new", "/orgs/new", "/users/login", "/o/sample/settings", "/o/sample/blob/main",
             "/o/sample/issues/1", "/o/sample/actions", "/o/sample/git-upload-pack/extra"],
        )
        self.server.redirects["/o/sample.git"] = (301, "/o/sample")
        self.assertEqual(self.fetch("/o/sample.git", mode="server"), "200")
        self.assertEqual(self.server.requests, [("/o/sample.git", False), ("/o/sample", False)])
        self.server.redirects["/o/sample"] = (302, "/settings/tokens")
        self.assertEqual(self.fetch("/o/sample"), "403")
        self.assertEqual(self.server.requests[2:], [("/o/sample", False)])

    def test_git_and_release_credentials(self):
        for path, allowed, refused in [
            ("/o/sample.git/info/refs?service=git-upload-pack", *self.tokens),
            ("/o/sample/releases/download/v1/tool", *reversed(self.tokens)),
        ]:
            self.assertEqual(self.fetch(path, token=refused), "403")
            self.assertEqual(self.fetch(path, token=allowed), "200")
            self.assertEqual(self.server.requests, [(path, True)])
            self.server.requests.clear()


class HubLinks(PublicLinks):
    domain = "huggingface.co"
    tokens = ("HF_TOKEN",)
    reserved = HUB

    def test_model_pages(self):
        self.check_links(
            ["/", "/o/sample", "/other-org/encoder_2/tree/main", "/blog/article", "/blog/o/article",
             "/api/models", "/api/models?author=o&limit=100", "/api/models/o/sample?blobs=true"],
            ["/api/s3proxy", "/api/datasets", "/api/repos/create", "/api/models/o/sample/revision/main",
             "/api/models/o/sample/private", "/api/anything/tree/main", "/o/sample/settings"],
        )
        self.assertEqual(self.fetch("/api/models/o/sample", mode="server"), "200")
        self.assertEqual(self.fetch("/api/spaces/o/demo", token="HF_TOKEN"), "200")
        self.assertEqual(self.server.requests, [("/api/models/o/sample", False), ("/api/spaces/o/demo", True)])

    def test_public_model_downloads(self):
        for model, revision, filename in [
            ("o/encoder", "a" * 40, "tokenizer.json"),
            ("other/vision-2", "main", "config.json"),
            ("standalone", "v1.2", "assets/vocab.txt"),
        ]:
            base = f"/{model}/resolve/{revision}"
            metadata = f"{base}/{filename}"
            weights = f"{base}/model.safetensors"
            cache = f"/api/resolve-cache/models/{model}/{revision}/{filename}?download=true"
            blob = f"/objects/{model}?ticket=sample"
            self.cdn.files[blob] = b"synthetic weights"
            self.server.files[cache] = b"synthetic metadata"
            self.server.redirects[metadata] = (307, cache)
            self.server.redirects[weights] = (302, f"https://127.0.0.1:{self.cdn.server_port}{blob}")
            with self.subTest(model=model):
                self.assertEqual(self.fetch(weights), "200")
                self.assertEqual((self.project / "download").read_bytes(), self.cdn.files[blob])
                self.assertEqual(self.fetch(metadata), "200")
                self.assertEqual((self.project / "download").read_bytes(), self.server.files[cache])
                self.assertEqual(self.server.requests[-3:], [(weights, False), (metadata, False), (cache, False)])
                self.assertEqual(self.cdn.requests[-1:], [(blob, False)])

        self.assertEqual(self.download_rules, [
            {"secret": "HF_PUBLIC_DOWNLOAD", "domain": "huggingface.co", "methods": ["GET"],
             "paths": ["/*/resolve/*/**", "/*/*/resolve/*/**", "/api/resolve-cache/models/*/*/**"]},
        ])

    def test_short_download_paths_share_the_model_pattern(self):
        for prefix in ("datasets", "spaces"):
            path = f"/{prefix}/sample/resolve/main/file.txt"
            with self.subTest(prefix=prefix):
                self.assertEqual(self.fetch(path), "200")
                self.assertEqual(self.fetch(path, token="HF_TOKEN"), "403")
                self.assertEqual(self.server.requests, [(path, False)])
                self.server.requests.clear()

    def test_model_refusals(self):
        path = "/o/encoder/resolve/main/model.safetensors"
        for target, options in [
            (path, ["--head"]), (path, ["--data", ""]), (path, ["-X", "DELETE"]),
            ("/o/encoder/blob/main/config.json", []),
            ("/datasets/o/sample/resolve/main/file.txt", []),
            ("/api/resolve-cache/datasets/o/sample/main/file.txt", []),
            ("/api/resolve-cache/models/o/encoder/main/config.json", ["--data", ""]),
        ]:
            with self.subTest(path=target, options=options):
                self.assertEqual(self.fetch(target, *options), "403")
        self.assertEqual(self.fetch(path, token="HF_TOKEN"), "403")
        self.assertEqual(self.server.requests, [])
        self.server.redirects[path] = (302, "/api/s3proxy")
        self.assertEqual(self.fetch(path), "403")
        self.assertEqual(self.server.requests, [(path, False)])
        self.assertEqual(self.cdn.requests, [])
        self.assertEqual(self.fetch("/api/whoami-v2", token="HF_TOKEN"), "200")
        self.assertEqual(self.server.requests[-1], ("/api/whoami-v2", True))

    def test_redirect_to_unlisted_private_destination(self):
        private = self.serve("127.0.0.1", 0)
        path = "/o/encoder/resolve/main/model.safetensors"
        self.server.redirects[path] = (302, f"https://127.0.0.1:{private.server_port}/object")
        self.assertEqual(self.fetch(path, blocked_tunnel=True), "403")
        self.assertEqual(self.server.requests, [(path, False)])
        self.assertEqual(private.requests, [])


if __name__ == "__main__":
    if "AGENT_TEST_ORIGIN" in os.environ and "--authbound" not in sys.argv:
        os.execvp("authbind", ["authbind", sys.executable, "-B", *sys.argv, "--authbound"])
    from runner import main
    main(argv=[arg for arg in sys.argv if arg != "--authbound"])
