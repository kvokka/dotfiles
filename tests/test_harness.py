"""Exercise the two CI jobs in disposable checkouts, with local programs standing in for remote dependencies."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from dotfiles import REPOSITORY

MISE = '''#!/usr/bin/env python3
import sys
from pathlib import Path

command, name, *rest = sys.argv[1:]
root = Path(__file__).parent
assert not (Path.home() / "mise.toml").exists()
if command == "latest":
    assert rest == ["--minimum-release-age", "0d"]
    print("4.1.2" if name == "claude" else "1.2.3")
elif command == "install":
    assert "github:Dicklesworthstone/toon_rust@1" in rest
    if (root / "offline").exists() and "codex@1.2.3" in rest:
        sys.exit("unavailable")
elif command == "which":
    print(root / name)
else:
    sys.exit(1)
'''

NATIVE = '''import os, sys
from pathlib import Path
client, case = sys.argv[1:]
root = Path(__file__).parents[3]
version = "4.1.2" if client == "claude" else "1.2.3"
assert "GH_TOKEN" not in os.environ
print(client, version, case)
with (root / "seen").open("a") as log:
    print(client, case, Path.home(), file=log)
if case == "fork" and client == "claude" and (root / "broken").exists():
    print("private fixture", file=sys.stderr)
    if (root / "once").exists():
        (root / "broken").unlink()
    raise AssertionError("hook provenance.")
if not (root / "truncated").exists():
    if case in ("compact", "auto"):
        print("6 parts after compaction")
    else:
        print("result", 2 if case in ("late", "schema") else 1, "copies")
'''

GH = '''#!/usr/bin/env python3
import json, sys
from pathlib import Path

root = Path(__file__).parent
assert sys.argv[1] == "api" and any(a.startswith("repos/o/example/issues") for a in sys.argv)
data = root / "issues"
issues = json.loads(data.read_text()) if data.exists() else []
if "--method" in sys.argv:
    with (root / "writes").open("a") as log:
        print("POST", file=log)
    if (root / "lost-request").exists():
        sys.exit(1)
    item = json.load(sys.stdin)
    issues.append(dict(item, user={"login": "github-actions[bot]"}))
    data.write_text(json.dumps(issues))
    if (root / "lost-response").exists():
        sys.exit(1)
    print(json.dumps({"number": len(issues)}))
else:
    assert "--paginate" in sys.argv and "--slurp" in sys.argv
    if (root / "denied").exists():
        sys.exit("HTTP 403")
    print(json.dumps([[], issues]))
'''


class Harness(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.app = self.root / "example"
        self.ep = self.root / "principles"
        self.output = self.root / "output"
        self.env = {"PATH": f"{self.root}:{Path(sys.executable).parent}:/usr/bin:/bin", "HOME": str(self.root),
                    "GITHUB_REPOSITORY": "o/example", "GITHUB_RUN_ID": "7", "TEST_BUDGET_SECONDS": "5",
                    "GITHUB_OUTPUT": str(self.output), "GH_TOKEN": "private fixture"}
        for name, script in {"mise": MISE, "gh": GH, "toon": "#!/bin/sh\nexit 0", "yq": "#!/bin/sh\nexit 0",
                             "codex": "#!/bin/sh\necho codex-cli 1.2.3",
                             "claude": "#!/bin/sh\necho '4.1.2 (Claude Code)'"}.items():
            path = self.root / name
            path.write_text(script)
            path.chmod(0o700)
        folder = self.app / "tests"
        folder.mkdir(parents=True)
        for file in ("harness.py", "harness_report.py", "dotfiles.py"):
            shutil.copy(REPOSITORY / "tests" / file, folder)
        for file in ("harness_claude.py", "test_coder_profiles.py"):
            (folder / file).write_text('print("profile")')
        config = self.app / "home/dot-config/mise"
        config.mkdir(parents=True)
        (config / "config.linux.toml").write_text('[tools]\ncodex="1"\nclaude="4.10"')
        (config / "config.toml").write_text('[tools]\n"github:Dicklesworthstone/toon_rust"="1"')
        trial = self.ep / "tests/t3_trial/native_delivery.py"
        trial.parent.mkdir(parents=True)
        trial.write_text(NATIVE)
        for folder, key in ((self.app, "GITHUB_SHA"), (self.ep, "EP_REVISION")):
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=folder, env=self.env, text=True, stderr=subprocess.PIPE)
            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")
            self.env[key] = git("rev-parse", "HEAD").strip()

    def invoke(self, script, success):
        result = subprocess.run([sys.executable, "-B", self.app / "tests" / script], env=self.env, cwd=self.root,
                                text=True, capture_output=True, timeout=10)
        text = result.stdout + result.stderr
        self.assertNotIn("private fixture", text)
        self.assertEqual(result.returncode == 0, success, text)
        return text

    def failure(self):
        (self.root / "broken").touch()
        self.invoke("harness.py", False)
        name, _, rows = self.output.read_text().partition("=")
        self.assertEqual(name, "failures")
        self.assertEqual(json.loads(rows), [["claude", "4.1.2", "fork", "copies"]])
        self.env["FAILURES"] = rows

    def test_workflow_separates_privileges_and_runs_only_daily_or_manually(self):
        command = ["yq", "-o=json", ".", REPOSITORY / ".github/workflows/harness.yaml"]
        workflow = json.loads(subprocess.check_output(command, timeout=5))
        self.assertEqual(set(workflow["on"]), {"schedule", "workflow_dispatch"})
        self.assertRegex(workflow["on"]["schedule"][0]["cron"], r"^\d+ \d+ \* \* \*$")
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        trial, report = (workflow["jobs"][name] for name in ("trial", "report"))
        self.assertNotIn("permissions", trial)
        self.assertEqual(report["permissions"], {"contents": "read", "issues": "write"})
        self.assertEqual(report["needs"], "trial")
        self.assertIn("needs.trial.outputs.failures != ''", report["if"])
        self.assertNotIn("secrets.", json.dumps(report))
        self.assertNotIn("GH_TOKEN", json.dumps(trial))
        self.assertRegex(workflow["env"]["EP_REVISION"], "^[a-f0-9]{40}$")
        for job in (trial, report):
            for step in job["steps"]:
                if step.get("uses", "").startswith("actions/checkout@"):
                    self.assertIs(step["with"]["persist-credentials"], False)

    def test_success_even_outside_selector(self):
        output = self.invoke("harness.py", True)
        self.assertIn("claude 4.1.2 OUTSIDE Linux selector 4.10", output)
        self.assertIn("codex 1.2.3 within Linux selector 1", output)
        self.assertIn("startup ok", output)
        self.assertIn("trust ok", output)
        seen = [line.split() for line in (self.root / "seen").read_text().splitlines()]
        self.assertEqual(len({home for _, _, home in seen}), 12)
        common = {"compact", "auto", "fork", "schema", "none"}
        self.assertEqual({case for client, case, _ in seen if client == "codex"}, common)
        self.assertEqual({case for client, case, _ in seen if client == "claude"}, common | {"custom", "late"})
        self.assertFalse(self.output.exists())

    def test_fork_failure_and_next_day(self):
        self.failure()
        for _ in range(2):
            self.invoke("harness_report.py", True)
        self.assertEqual((self.root / "writes").read_text(), "POST\n")
        issue, = json.loads((self.root / "issues").read_text())
        for token in ("claude", "4.1.2", "fork"):
            self.assertIn(token, issue["title"])
        for token in (self.env["GITHUB_SHA"], self.env["EP_REVISION"], "actions/runs/7", "copies", "Expected"):
            self.assertIn(token, issue["body"])
        self.assertNotIn("private fixture", issue["body"])

    def test_infrastructure_and_unconfirmed_failures_do_not_publish(self):
        for name in ("broken", "once", "offline"):
            (self.root / name).touch()
        output = self.invoke("harness.py", False)
        self.assertIn("installation infrastructure failure", output)
        self.assertIn("fork inconsistent", output)
        self.assertFalse(self.output.exists())

    def test_stale_binary_is_not_tested(self):
        (self.root / "codex").write_text("#!/bin/sh\necho codex-cli 1.2.2")
        output = self.invoke("harness.py", False)
        self.assertIn("installed version infrastructure failure", output)
        self.assertNotIn("codex", (self.root / "seen").read_text())
        self.assertFalse(self.output.exists())

    def test_no_silent_success_without_final_evidence(self):
        (self.root / "truncated").touch()
        self.assertIn("fork incomplete", self.invoke("harness.py", False))
        self.assertFalse(self.output.exists())

    def test_dirty_checkout_stops_before_clients(self):
        (self.ep / "extra").touch()
        self.assertIn("dirty checkout", self.invoke("harness.py", False))
        self.assertFalse((self.root / "seen").exists())

    def test_untrusted_result_rejected_before_any_post(self):
        self.env["FAILURES"] = json.dumps([["codex", "1.0.0\n@all", "fork", "copies"]])
        self.invoke("harness_report.py", False)
        self.assertFalse((self.root / "writes").exists())

    def test_failed_lookup_blocks_post(self):
        self.failure()
        (self.root / "denied").touch()
        self.invoke("harness_report.py", False)
        self.assertFalse((self.root / "writes").exists())

    def test_lost_request_and_lost_response(self):
        self.failure()
        request = self.root / "lost-request"
        request.touch()
        self.invoke("harness_report.py", False)
        self.assertEqual((self.root / "writes").read_text(), "POST\n")
        request.unlink()
        (self.root / "lost-response").touch()
        self.invoke("harness_report.py", True)
        self.assertEqual((self.root / "writes").read_text(), "POST\nPOST\n")


if __name__ == "__main__":
    from runner import main
    main()
