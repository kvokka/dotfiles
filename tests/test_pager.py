"""Run the pager with the real Alertmanager, fnox and pitchfork. This test answers for T3 and Telegram."""

import http.server
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import urllib.parse
from pathlib import Path

from dotfiles import REPOSITORY

SCRIPT = REPOSITORY / "linux/dot-local/bin/dotfiles-pager"
T3_TASK = REPOSITORY / "linux/dot-config/pager/t3-task.mjs"
RECEIVERS = REPOSITORY / "linux/dot-config/pager/alertmanager.yml"
CONFIGS = [REPOSITORY / f"home/dot-config/mise/config.{part}.toml" for part in ("devcontainer", "linux")]
DAEMONS = {name: daemon for file in CONFIGS for name, daemon in tomllib.loads(file.read_text())["daemons"].items()}
TOKEN, CHAT, HOOK = "123456:synthetic-token_of-a-test", "-1001", "/api/hooks/scheduled-task%3Asample/synthetic"


class Service(http.server.BaseHTTPRequestHandler):
    """T3 and Telegram."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.answer(200, {"environmentId": "sample-environment"})  # of T3, whatever the path

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        status, reply = 200, {"ok": True, "result": {"message_id": 1, "date": 1, "chat": {"id": 1, "type": "private"}}}
        if self.path == HOOK:
            self.server.threads.append(body)
            status, reply = 202, {"deliveryId": "sample"}
        elif self.path == f"/bot{TOKEN}/getUpdates":
            reply["result"] = [{"message": {"chat": {"id": 77, "username": "sample-owner"}}}]
        elif (sent := self.sent(body)):
            self.server.messages.append(sent)
            self.server.buttons.append([button for row in body.get("reply_markup", {}).get("inline_keyboard", []) for button in row])
        else:
            status, reply = 404, {"ok": False, "description": "Not Found"}
        self.answer(status, reply)

    def sent(self, body):
        """The text that Telegram would show. It takes the chat from the address or the body, and needs these fields."""
        path, _, query = self.path.partition("?")
        if str(body.get("chat_id") or dict(urllib.parse.parse_qsl(query)).get("chat_id")) != CHAT:
            return None
        if path == f"/bot{TOKEN}/sendAnimation" and body["animation"].startswith("https://") and len(body["caption"]) <= 1024:
            return "animation: " + body["caption"]
        return body["text"] if path == f"/bot{TOKEN}/sendMessage" else None

    def answer(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@unittest.skipUnless(sys.platform == "linux", "only Linux has the pager")
class Pager(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir="/tmp")  # short enough for the supervisor's socket
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": str(self.home),
                    "MISE_CEILING_PATHS": str(self.home), "PITCHFORK_INTERVAL": "1s",
                    "FNOX_AGE_KEY_FILE": str(self.home / "key")}
        self.service = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
        self.service.threads, self.service.messages, self.service.buttons = [], [], []
        threading.Thread(target=self.service.serve_forever, daemon=True).start()
        self.addCleanup(self.service.server_close)
        self.addCleanup(self.service.shutdown)
        origin = f"http://127.0.0.1:{self.service.server_port}"
        # An address of its own instead of a free port, which another test could take.
        self.address = f"127.30.{secrets.randbelow(254) + 1}.{secrets.randbelow(254) + 1}:9093"
        self.pager = self.home / ".local/bin/dotfiles-pager"
        self.pager.parent.mkdir(parents=True)
        self.pager.write_text(self.replace(SCRIPT.read_text(), {
            '"127.0.0.1:9093"': f'"{self.address}"', '"https://api.telegram.org"': f'"{origin}"',
            '("127.0.0.1", 3773)': f'("127.0.0.1", {self.service.server_port})',
            "\nPATIENCE = 60 ": "\nPATIENCE = 1 ", "\nRESTARTED = 5 ": "\nRESTARTED = 0.06 "}))
        self.pager.chmod(0o755)
        self.receivers = self.home / ".config/pager/alertmanager.yml"
        self.receivers.parent.mkdir(parents=True)
        self.receivers.write_text(self.replace(RECEIVERS.read_text(), {
            "group_wait: 30s": "group_wait: 2s", "group_wait: 6m\n": "group_wait: 9s\n", "group_wait: 6m30s": "group_wait: 10s",
            "group_interval: 5m": "group_interval: 1s"}))
        self.hook = self.home / ".local/state/pager/t3-hook"
        self.hook.parent.mkdir(parents=True)
        self.hook.write_text(origin + HOOK)
        self.call("ssh-keygen", "-qt", "ed25519", "-N", "", "-f", str(self.home / "key"))
        self.keys = self.home / ".config/fnox/config.toml"
        self.keys.parent.mkdir(parents=True)
        self.keys.write_text('if_missing = "ignore"\n[providers]\nage = { type = "age", recipients = ['
                             f'{json.dumps((self.home / "key.pub").read_text().strip())}] }}\n[profiles.agent.secrets]\n')
        self.secret("BOT_TOKEN", TOKEN)
        self.secret("CHAT_ID", CHAT)

    def replace(self, text, changes):
        for old, new in changes.items():
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        return text

    def call(self, *args, error=None, **options):
        ended = subprocess.run(args, env=self.env | options.pop("env", {}), cwd=self.home, text=True,
                               capture_output=True, timeout=15, **options)
        self.assertEqual(ended.returncode, int(error is not None), ended.stdout + ended.stderr)
        self.assertNotIn(TOKEN, ended.stdout + ended.stderr)
        if error:
            self.assertRegex(ended.stderr, error)
        return ended.stdout + ended.stderr

    def secret(self, name, value):
        self.call("fnox", "--no-daemon", "-c", str(self.keys), "-P", "agent", "set", f"TELEGRAM_KVOKKA_ALERTS_{name}",
                  "--provider", "age", input=value)

    def keyless(self, config):
        """What fnox makes of secrets it can't decrypt: nothing, and the command runs."""
        return re.sub(r"(?m)^(TELEGRAM_\w+) ?= .*", r'\1 = { default = "", env = "exec" }', config)

    def serve(self, taken=()):
        """Start the daemon as mise/config.devcontainer.toml does. `taken` are file numbers that its parent left open."""
        command = DAEMONS["pager"]["run"].replace("{{ env.HOME }}", str(self.home))
        command = "".join(f"exec {number}</dev/null\n" for number in taken) + command
        self.output = open(self.home / "output", "w+")
        self.addCleanup(self.output.close)
        daemon = self.daemon = subprocess.Popen(["bash" if taken else "sh", "-c", command], env=self.env, cwd=self.home, stdout=self.output, stderr=self.output)
        self.addCleanup(daemon.wait)
        self.addCleanup(daemon.terminate)
        self.wait(lambda: subprocess.run(["curl", "--noproxy", "*", "-sf", f"http://{self.address}/-/ready"], capture_output=True).returncode == 0)
        return daemon

    def wait(self, reached):
        while not reached():  # the runner ends a test over its budget
            if self.daemon.poll() is not None:
                self.fail((self.home / "output").read_text())
            time.sleep(0.1)

    def hooked(self, name, event, *options, **details):
        self.call(self.pager, "hook", event, *options,
                  env={"PITCHFORK_DAEMON_ID": f"sample/{name}"} | {f"PITCHFORK_{key}": value for key, value in details.items()})

    def active(self):
        """The problems that the daemon knows, whether or not somebody heard of them yet."""
        told = json.loads(self.call("curl", "--noproxy", "*", "-sf", f"http://{self.address}/api/v2/alerts"))
        return {(each["labels"]["alertname"], each["labels"]["where"], each["labels"]["level"]) for each in told}

    def fake_t3(self, **state):
        """A T3 with its command, and the pager on it. Returns what reads its state."""
        file = self.home / "t3.json"
        file.write_text(json.dumps({"token": "synthetic-bearer", "projects": [], "tasks": []} | state))
        server = subprocess.Popen(["bun", REPOSITORY / "tests/fake_t3.mjs", file, self.home / ".dotfiles"], env=self.env,
                                  stdout=subprocess.PIPE, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        port = server.stdout.readline().strip()
        command = self.home / ".local/bin/t3"
        command.write_text(f"""#!/bin/sh
case "$1 $2 $3" in
  "auth session issue") jq -r .token {file} ;;
  "project add $HOME/.dotfiles") jq '.projects = ["sample-project"]' {file} > {file}.new && mv {file}.new {file} ;;
  *) echo "unknown: $*" >&2; exit 1 ;;
esac
""")
        command.chmod(0o755)
        self.env["PATH"] = f"{command.parent}:{self.env['PATH']}"
        (self.receivers.parent / "t3-task.mjs").write_text(self.replace(T3_TASK.read_text(), {"127.0.0.1:3773": f"127.0.0.1:{port}"}))
        self.pager.write_text(self.replace(self.pager.read_text(), {
            f'("127.0.0.1", {self.service.server_port})': f'("127.0.0.1", {port})'}))
        self.hook.unlink()
        return lambda: json.loads(file.read_text())

    def names(self):
        return [(body["groupLabels"]["alertname"], body["groupLabels"]["where"]) for body in self.service.threads]

    def test_a_problem_starts_one_agent_and_its_end_goes_to_telegram_alone(self):
        daemon = self.serve()
        for number in range(5):
            self.call(self.pager, "report", "DiskFull", "disk", f"The disk is 9{number}% <full> & {{{{ .Bad }}}}.")
        self.wait(lambda: self.service.messages and self.service.threads)
        self.call(self.pager, "resolve", "DiskFull", "disk")
        self.wait(lambda: len(self.service.messages) > 1)
        first, last = self.service.messages
        summary = r" <b>DiskFull</b> · disk \(.+\)\nThe disk is 9\d% &lt;full> &amp; \{\{ .Bad \}\}\.$"
        self.assertRegex(first, "^animation: 🔥" + summary)
        self.assertRegex(last, "^✅ Отбой:" + summary)
        self.assertEqual(self.service.buttons, [[], []])
        self.assertEqual(self.names(), [("DiskFull", "disk")])
        self.assertIsNone(daemon.poll())
        # Neither a file nor the environment of the daemon gives the keys away.
        self.assertNotIn(TOKEN.encode(), Path(f"/proc/{daemon.pid}/environ").read_bytes())
        for file in (self.home / ".local").rglob("*"):
            self.assertFalse(file.is_file() and TOKEN.encode() in file.read_bytes(), file)

    def test_the_message_leads_to_the_thread_of_the_agent(self):
        self.serve()
        agent = {"T3CODE_THREAD_ID": "thread:project:sample:1"}
        self.call(self.pager, "thread", "DiskFull", "disk", env=agent, error="no alert DiskFull for disk is going on")
        self.call(self.pager, "report", "DiskFull", "disk", "The disk is 90% full.")
        self.wait(lambda: self.service.threads)
        self.assertEqual(self.service.messages, [], "Telegram has to wait for the agent")
        self.call(self.pager, "thread", "DiskFull", "disk", env=agent)
        self.call(self.pager, "report", "DiskFull", "disk", "The disk is 95% full. " + "x" * 2000)
        self.wait(lambda: self.service.messages)
        self.call(self.pager, "resolve", "DiskFull", "disk")
        self.wait(lambda: len(self.service.messages) > 1)
        self.assertIn("95%", self.service.messages[0])
        self.assertEqual(self.service.buttons, [[{"text": "Открыть тред в T3",
            "url": "https://app.t3.codes/threads/sample-environment/thread%3Aproject%3Asample%3A1"}]] * 2)
        self.assertEqual(self.names(), [("DiskFull", "disk")])

    def test_without_the_daemon_telegram_hears_it_once(self):
        for where in ("disk", "disk", "other/disk"):
            self.call(self.pager, "report", "DiskFull", where, "The disk is 90% full.")
        self.assertEqual(len(self.service.messages), 2)
        self.assertIn("The pager itself does not answer", self.service.messages[0])
        self.assertEqual(self.service.threads, [])
        self.call(self.pager, "resolve", "DiskFull", "disk", error="does not answer")

    def test_one_receiver_works_without_the_other(self):
        for missing, working, said in ((self.hook, "messages", "webhook URL is empty"), (self.keys, "threads", "event=receiver-off")):
            with self.subTest(missing=missing.name):
                kept = missing.read_text()
                missing.write_text("" if missing == self.hook else self.keyless(kept))
                daemon = self.serve()
                self.call(self.pager, "report", "DiskFull", working, "The disk is 90% full.")
                self.wait(lambda: getattr(self.service, working))
                self.output.seek(0)
                self.assertIn(said, self.output.read())
                daemon.terminate()
                daemon.wait()
                missing.write_text(kept)

    def test_the_keys_arrive_even_if_their_file_numbers_are_taken(self):
        for last in (9, 10):  # the next free number is the one of the keys, or theirs is taken
            with self.subTest(last=last):
                self.service.messages.clear()
                self.service.threads.clear()
                daemon = self.serve(taken=range(3, last + 1))
                self.call(self.pager, "report", "DiskFull", f"disk-{last}", "The disk is 90% full.")
                self.wait(lambda: self.service.messages and self.service.threads)
                daemon.terminate()
                daemon.wait()

    def test_t3_gets_its_task_without_the_owner(self):
        state = self.fake_t3()
        self.serve()
        self.hooked("pager", "ready")
        self.assertRegex(self.hook.read_text(), r"^http://127\.0\.0\.1:\d+/api/hooks/scheduled-task%3Adotfiles-pager/synthetic$")
        self.assertEqual(self.hook.stat().st_mode & 0o777, 0o600)
        [task] = state()["tasks"]
        self.assertEqual((task["projectId"], task["enabled"], task["threadMode"]), ("sample-project", True, "new_thread"))
        # A new start keeps the task and what the owner changed in the settings of T3.
        changed = {"enabled": False, "modelSelection": {"instanceId": "codex", "model": "sample"}}
        (self.home / "t3.json").write_text(json.dumps(state() | {"tasks": [task | changed | {"prompt": "old"}]}))
        self.hooked("t3", "ready")
        self.assertEqual(state()["tasks"], [task | changed])
        self.assertEqual(self.active(), set())

    def test_telegram_hears_that_t3_gives_no_task(self):
        self.fake_t3(token="")
        self.serve()
        self.hooked("t3", "ready")
        self.wait(lambda: self.service.messages)
        self.assertRegex(self.service.messages[0], r"^animation: 🔥 <b>AgentsOff</b> · pager .*\nT3 gave no webhook task, so alerts start no agent\. t3-task: T3 answered 401")
        (self.home / "t3.json").write_text(json.dumps({"token": "synthetic-bearer", "projects": [], "tasks": []}))
        self.hooked("t3", "ready")
        self.assertEqual(self.active(), set())

    def test_a_new_container_reports_no_daemon_that_came_up(self):
        self.pager.write_text(self.replace(self.pager.read_text(), {"\nPATIENCE = 1 ": "\nPATIENCE = 15 "}))
        # Both wait for the pager, as in a container that starts, and the older event gets its turn last.
        hooks = []
        for event in ("retry", "ready"):
            hooks.append(subprocess.Popen([self.pager, "hook", event], env=self.env | {
                "PITCHFORK_DAEMON_ID": "sample/sample-0", "PITCHFORK_RETRY_COUNT": "6"}))
            time.sleep(0.3)
        retry, ready = hooks
        retry.send_signal(signal.SIGSTOP)
        self.serve()
        self.assertEqual(ready.wait(), 0)
        retry.send_signal(signal.SIGCONT)
        self.assertEqual(retry.wait(), 0)
        self.assertEqual(self.active(), set())
        self.hooked("sample-0", "retry", RETRY_COUNT="1")
        self.hooked("sample-1", "exit", EXIT_CODE="127", EXIT_REASON="fail")
        self.hooked("sample-2", "exit", EXIT_CODE="0", EXIT_REASON="exit")
        self.assertEqual({each for each in self.active() if each[0] == "DaemonDown"}, {
            ("DaemonDown", "sample-0", "warning"), ("DaemonDown", "sample-1", "warning"), ("DaemonDown", "sample-2", "critical")})

    def test_a_task_may_fail_four_times_in_a_row(self):
        self.serve()
        fails = {"EXIT_CODE": "7", "EXIT_REASON": "fail"}
        for _ in range(4):
            self.hooked("sample-task", "exit", "--task", **fails)
        self.hooked("sample-task", "exit", "--task", EXIT_CODE="0", EXIT_REASON="exit")
        for _ in range(4):
            self.hooked("sample-task", "exit", "--task", **fails)
        self.hooked("sample-task", "exit", "--task", EXIT_CODE="-1", EXIT_REASON="stop")
        time.sleep(1)
        self.assertEqual(self.service.messages, [])
        self.hooked("sample-task", "exit", "--task", **fails)
        self.wait(lambda: self.service.messages and self.service.threads)
        self.assertIn("It failed 5 times in a row, last with code 7.", self.service.messages[0])
        self.hooked("sample-task", "exit", "--task", EXIT_CODE="0", EXIT_REASON="exit")
        self.wait(lambda: len(self.service.messages) > 1)
        self.assertEqual(self.names(), [("TaskFails", "sample-task")])

    def test_pitchfork_reports_loops_and_ends_but_no_single_restart(self):
        self.serve()
        hooks = {event: command for event, command in DAEMONS["disk-guard"]["hooks"].items()}
        runs = {"ended": "sleep 2", "loops": "sleep 1.5; exit 3", "fell-once": "[ -e fell ] && exec sleep 60; touch fell; sleep 2; exit 3",
                "broken": "exit 3", "stopped": "sleep 60"}
        config = self.home / ".config/mise/config.toml"
        config.parent.mkdir()
        config.write_text("[settings]\nexperimental = true\n" + "".join(
            f'[daemons.{name}]\nrun = {json.dumps(run)}\ndir = "~"\nauto = ["start"]\nretry = true\nready_delay = 1\n'
            f'[daemons.{name}.hooks]\n' + "".join(f"{event} = {json.dumps(command)}\n" for event, command in hooks.items())
            for name, run in runs.items()))
        self.addCleanup(self.call, "pitchfork", "supervisor", "stop")
        self.call("mise", "hook-env", "--shell-pid", str(os.getpid()), "-s", "bash", "--force")
        starts = [subprocess.Popen(["pitchfork", "start", name], env=self.env, cwd=self.home, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL) for name in runs]
        for start in starts:
            self.addCleanup(start.wait)
            self.addCleanup(start.kill)
        self.call("pitchfork", "stop", "stopped")  # while it starts
        wanted = {("DaemonDown", "ended"), ("DaemonRestarts", "loops"), ("DaemonDown", "broken")}
        self.wait(lambda: wanted <= set(self.names()))
        time.sleep(2)
        self.assertEqual({where for _, where in self.names()}, {"ended", "loops", "broken"})
        self.assertEqual(len(self.names()), len(set(self.names())), "an agent started twice for one problem")

    def test_the_owner_finds_the_chat_and_tries_it(self):
        self.assertEqual(self.call(self.pager, "test"), "")
        self.assertRegex(self.service.messages[0], "^✅ The pager of .+ reaches you")
        text = self.keys.read_text()
        self.keys.write_text(re.sub(r"(?m)^(TELEGRAM_KVOKKA_ALERTS_CHAT_ID) ?= .*", r'\1 = { default = "unset", env = "exec" }', text))
        self.call(self.pager, "test", error=r"77  sample-owner")
        self.keys.write_text(self.keyless(text))
        self.call(self.pager, "test", error="gave no TELEGRAM_KVOKKA_ALERTS_BOT_TOKEN")

    def test_every_daemon_reports_to_the_pager(self):
        command = '"$HOME/.local/bin/dotfiles-pager" hook {}'
        for name, daemon in DAEMONS.items():
            expected = {"on_exit": command.format("exit --task")} if "cron" in daemon else \
                {f"on_{event}": command.format(event) for event in ("ready", "retry", "exit")}
            self.assertEqual(daemon.get("hooks"), expected, name)

    def test_a_single_restart_is_over_before_the_wait_ends(self):
        restarted = int(re.search(r"^RESTARTED = (\d+) ", SCRIPT.read_text(), re.M)[1])
        waits = [int(minutes) for minutes in re.findall(r"group_wait: (\d+)m", RECEIVERS.read_text())]
        self.assertEqual(len(waits), 2)
        self.assertLess(restarted, min(waits))


if __name__ == "__main__":
    from runner import main
    main()
