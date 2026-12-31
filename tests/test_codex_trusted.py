#!/usr/bin/env python3
"""Exercise both entry points with a local publisher and a line-oriented Codex double."""

import hashlib
import json
import os
import runpy
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

WRAPPER = Path(__file__).resolve().parents[1] / "home/dot-local/bin/codex-trusted"
wrapper = runpy.run_path(str(WRAPPER))
PID = "probe@sample"
PIN = "owner/store#125"
URL = "https://github.com/owner/store.git"
KEY = f"{PID}:hooks/hooks.json:stop:0:0"

GH = '''#!/usr/bin/env python3
import json, pathlib, sys
assert sys.argv[1:4] == ["api", "--hostname", "github.com"]
print(json.dumps(json.loads((pathlib.Path.home()/"github").read_text())[sys.argv[4]]))
'''

CODEX = '''#!/usr/bin/env python3
import json, os, sys, pathlib
if sys.argv[1:2] != ["app-server"]:
    print(json.dumps(sys.argv[1:]))
    sys.exit()
home = pathlib.Path(os.environ["CODEX_HOME"])
for line in sys.stdin:
    m = json.loads(line)
    method = m.get("method")
    if method == "initialized":
        continue
    p = m.get("params") or {}
    result = {}
    if method == "config/read":
        result = {"layers":[{"name":{"type":"user","file":str(home/"config.toml")},"version":"v"}]}
    elif method == "hooks/list":
        hooks = json.loads((home/"hooks").read_text())
        if (home/"approved").exists():
            for h in hooks:
                if (home/"approved").read_text() == h["currentHash"]:
                    h["trustStatus"] = "trusted"
        result = {"data":[{"hooks":hooks,"warnings":[],"errors":[]}]}
    elif method == "config/batchWrite":
        assert p["expectedVersion"] == "v" and p["filePath"] == str(home/"config.toml")
        if p["edits"]:
            assert p["reloadUserConfig"]
            with (home/"writes").open("a") as f:
                print(json.dumps(p["edits"]),file=f)
            if not (home/"noop").exists():
                (home/"approved").write_text(p["edits"][0]["value"])
        result = {"status":"ok", "version":"v"}
    elif method != "initialize":
        with (home/"calls").open("a") as f:
            print(method,file=f)
        print(json.dumps({"method":"notice","params":{}}),flush=True)
        result = p
    print(json.dumps({"id":m["id"],"result":result}),flush=True)
'''


def dump(file, obj):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(obj))


def fingerprint(root):
    digest = hashlib.sha256(b"codex-plugin-bundle-v1")
    for item in (root, *sorted(root.rglob("*"))):
        name = str(item.relative_to(root)).encode() if item != root else b""
        digest.update(len(name).to_bytes(8, "little") + name)
        if item.is_dir():
            digest.update(b"directory")
        else:
            data = item.read_bytes()
            digest.update(b"file" + len(data).to_bytes(8, "little") + data)
    return "sha256:" + digest.hexdigest()


class Trust(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.codex = self.home / ".codex"
        self.market = self.codex / ".tmp/marketplaces/sample"
        self.catalog = self.market / wrapper["CATALOG"]
        self.bundle = self.codex / "plugins/cache/sample/probe/local"
        self.policy = self.codex / "trusted-marketplaces.toml"
        self.config = self.codex / "config.toml"
        self.provider = self.home / "github"
        for name, script in (("gh", GH), ("codex", CODEX)):
            executable = self.home / name
            executable.write_text(script)
            executable.chmod(0o700)
        self.env = {"HOME": str(self.home), "PATH": f"{self.home}:{Path(sys.executable).parent}:/usr/bin:/bin",
                    "CODEX_HOME": str(self.codex)}
        self.codex.mkdir()
        self.policy.write_text(f'[marketplaces]\n"{PID}" = "{PIN}"\n')
        self.config.write_text(f'[marketplaces.sample]\nsource_type="git"\nsource="{URL}"\n'
                               f'[plugins."{PID}"]\nenabled=true\n')
        self.publish(1)

    def publish(self, version, ahead=True):
        sha = str(version) * 40
        tree = "f" * 40
        dump(self.market / wrapper["METADATA"], {"source_type": "git", "source": URL, "ref_name": None,
                                                     "sparse_paths": [], "revision": sha})
        dump(self.catalog, {"name": "sample", "plugins": [
            {"name": "probe", "source": {"source": "local", "path": "./probe"}}]})
        dump(self.bundle / ".codex-plugin/plugin.json", {"name": "probe"})
        command = {"type": "command", "command": f"echo release-{version}"}
        dump(self.bundle / "hooks/hooks.json", {"hooks": {"Stop": [{"hooks": [command]}]}})
        (self.bundle / "probe").write_text(str(version))
        files = {wrapper["CATALOG"]: self.catalog}
        files.update({f"probe/{f.relative_to(self.bundle)}": f for f in self.bundle.rglob("*") if f.is_file()})
        rows = [{"path": k, "mode": "100644", "type": "blob", "sha": wrapper["blob"](f.read_bytes())}
                for k, f in files.items()]
        dump(self.provider, {
            "repositories/125": {"full_name": "owner/store", "id": 125},
            "repositories/125/commits/refs/heads/main": {
                "sha": sha, "commit": {"verification": {"verified": True}, "tree": {"sha": tree}}},
            f"repositories/125/git/trees/{tree}?recursive=1": {"sha": tree, "truncated": False, "tree": rows},
            f"repositories/125/compare/{'1'*40}...{sha}?per_page=1": {"status": "ahead" if ahead else "behind"},
        })
        self.hook = {"key": KEY, "source": "plugin", "pluginId": PID, "enabled": True, "isManaged": False,
                         "sourcePath": str(self.bundle / "hooks/hooks.json"), "trustStatus": "modified",
                         "currentHash": f"sha256:{str(version)*64}/" + fingerprint(self.bundle)}
        dump(self.codex / "hooks", [self.hook])

    def cli(self, *args):
        return subprocess.run([WRAPPER, *args], cwd=self.home, env=self.env,
                              text=True, capture_output=True, timeout=6, check=False)

    def refuse(self, reason):
        result = self.cli("exec")
        self.assertEqual((result.returncode, result.stdout), (1, ""), result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertFalse((self.codex / "writes").exists())

    def list_hooks(self):
        requests = [
            {"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "workflow", "version": "1"},
                                                         "capabilities": None}},
            {"method": "initialized"},
            {"id": 2, "method": "hooks/list", "params": {"cwds": [str(self.home)]}},
        ]
        result = subprocess.run([WRAPPER, "app-server"], cwd=self.home, env=self.env, text=True,
                                input="".join(json.dumps(m) + "\n" for m in requests),
                                capture_output=True, timeout=6, check=True)
        init, listed = map(json.loads, result.stdout.splitlines())
        self.assertEqual((init["id"], listed["id"]), (1, 2))
        return listed

    def test_workflow_trusts_a_verified_command_change_before_the_first_thread(self):
        for version in (1, 2, 2):
            self.publish(version)
            reply = self.list_hooks()
            self.assertIn("result", reply)
            [hook] = reply["result"]["data"][0]["hooks"]
            self.assertEqual((hook["trustStatus"], hook["currentHash"]), ("trusted", self.hook["currentHash"]))
        self.assertEqual(len((self.codex / "writes").read_text().splitlines()), 2)

    def test_a_slow_answer_of_github_is_asked_for_again(self):
        gh, limits = self.home / "gh", wrapper["github"].__globals__
        for slow, attempts in ((1, 2), (3, 3)):
            (self.home / "asked").write_text("")
            gh.write_text('#!/bin/sh\necho >> "$HOME/asked"\n'
                          f'[ "$(wc -l < "$HOME/asked")" -gt {slow} ] || exec sleep 5\necho \'{{"id": 1}}\'\n')
            with mock.patch.dict(limits, GITHUB_TIMEOUT=0.5), mock.patch.dict(os.environ, HOME=str(self.home), PATH=self.env["PATH"]):
                if slow == 1:
                    self.assertEqual(wrapper["github"]("sample"), {"id": 1})
                else:
                    with self.assertRaisesRegex(RuntimeError, "sample failed after 3 attempt.*no answer"):
                        wrapper["github"]("sample")
            self.assertEqual(len((self.home / "asked").read_text().splitlines()), attempts)

    def test_name_alone_grants_nothing(self):
        self.policy.unlink()
        self.env["CODEX_TRUSTED_MARKETPLACES"] = "sample"
        result = self.cli("exec", "two words")
        self.assertEqual(json.loads(result.stdout), ["exec", "two words"])
        self.assertFalse((self.codex / "writes").exists())

    def test_only_selected_enabled_unmanaged_hooks(self):
        others = [dict(self.hook, **change) for change in (
            {"isManaged": True}, {"enabled": False}, {"pluginId": "extra@sample"}, {"source": "user"})]
        dump(self.codex / "hooks", [self.hook, *others])
        for _ in range(2):
            result = self.cli("exec", "two words")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), ["exec", "two words"])
        self.assertEqual(json.loads((self.codex / "writes").read_text()), [
            {"keyPath": f'hooks.state."{KEY}".trusted_hash', "value": self.hook["currentHash"],
             "mergeStrategy": "upsert"}])

    def test_wrong_origin(self):
        self.config.write_text(self.config.read_text().replace("owner/store", "other/store"))
        self.refuse("configured source")

    def test_wrong_repository_id(self):
        data = json.loads(self.provider.read_text())
        data["repositories/125"]["id"] = 126
        dump(self.provider, data)
        self.refuse("repository changed")

    def test_unsigned_and_stale_commits(self):
        data = json.loads(self.provider.read_text())
        head = data["repositories/125/commits/refs/heads/main"]
        head["commit"]["verification"]["verified"] = False
        dump(self.provider, data)
        self.refuse("unverified commit")
        head["sha"] = "b"*40
        dump(self.provider, data)
        self.refuse("not current main")

    def test_catalog_substitution(self):
        self.catalog.write_text("{}")
        self.refuse("marketplace manifest changed")

    def test_bundle_substitution_even_with_matching_codex_hash(self):
        (self.bundle / "probe").write_text("changed")
        self.hook["currentHash"] = "sha256:" + "a"*64 + "/" + fingerprint(self.bundle)
        dump(self.codex / "hooks", [self.hook])
        self.refuse("unverified file")

    def test_workflow_refuses_a_local_command_change(self):
        manifest = self.bundle / "hooks/hooks.json"
        manifest.write_text(manifest.read_text().replace("echo release-1", "echo local"))
        self.hook["currentHash"] = "sha256:" + "b"*64 + "/" + fingerprint(self.bundle)
        dump(self.codex / "hooks", [self.hook])
        self.assertIn("unverified file hooks/hooks.json", self.list_hooks()["error"]["message"])
        self.assertFalse((self.codex / "writes").exists())

    def test_links_and_stale_inventory(self):
        (self.bundle / "extra").symlink_to(self.provider)
        self.refuse("unsupported file")
        (self.bundle / "extra").unlink()
        self.hook["currentHash"] = "sha256:" + "a"*64 + "/sha256:" + "b"*64
        dump(self.codex / "hooks", [self.hook])
        self.refuse("stale bundle hash")

    def test_missing_file_and_runtime_artifacts_are_not_blessed(self):
        (self.bundle / "probe").unlink()
        self.refuse("missing signed files")
        (self.bundle / "__pycache__").mkdir()
        self.refuse("unverified runtime files")

    def test_metadata_and_hook_path_must_belong_to_the_installation(self):
        self.hook["sourcePath"] = str(self.home / "hooks/hooks.json")
        dump(self.codex / "hooks", [self.hook])
        self.refuse("unexpected hook path")
        self.publish(1)
        file = self.market / wrapper["METADATA"]
        file.write_text(file.read_text().replace("owner/store", "other/store"))
        self.refuse("installation metadata")

    def test_write_failure_blocks_cli(self):
        (self.codex / "noop").touch()
        result = self.cli("exec")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("still untrusted", result.stderr)

    def test_live_server_reloads_and_rejects_rollback_without_forwarding(self):
        log = self.home / "server.log"
        def check_log():
            self.assertEqual(log.read_text().splitlines(), ["codex-trusted: verified 1 hook(s)"] * 2)
        self.addCleanup(check_log)
        command = [WRAPPER, "app-server", "-c", "thread_unload_delay_secs=0"]
        with log.open("w") as errors, subprocess.Popen(command, cwd=self.home, env=self.env, text=True,
                                                       stdin=-1, stdout=-1, stderr=errors) as proc:
            # A silent process: without its end the block would wait for it after the limit of the test.
            timer = threading.Timer(15, proc.kill)
            timer.start()
            self.addCleanup(timer.cancel)

            def request(method, i):
                print(json.dumps({"method": method, "params": {"text": "example"}, "id": i}),
                      file=proc.stdin, flush=True)
                reply = json.loads(proc.stdout.readline())
                if reply.get("method") == "notice":
                    reply = json.loads(proc.stdout.readline())
                self.assertEqual(reply["id"], i)
                return reply
            request("initialize", 1)
            self.assertIn("result", request("thread/start", 2))
            self.publish(2, ahead=False)
            self.assertIn("rollback", request("turn/start", 3)["error"]["message"])
            self.publish(2)
            self.assertEqual(request("turn/start", 4)["result"], {"text": "example"})
            self.assertEqual((self.codex / "calls").read_text().splitlines(), ["thread/start", "turn/start"])
            self.assertEqual(len((self.codex / "writes").read_text().splitlines()), 2)
            proc.stdin.close()
            self.assertEqual(proc.wait(timeout=4), 0)


if __name__ == "__main__":
    from runner import main
    main()
