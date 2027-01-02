"""Run programs in the sandbox of the agents, in a home of their own with synthetic secrets."""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sandbox
from dotfiles import kill
from sandbox import needs_sandbox

T3 = ".t3/userdata"


@needs_sandbox
class AgentSandbox(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.launcher = sandbox.install(self.home)
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"]}

    def write(self, path, text="synthetic secret\n"):
        file = self.home / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        return file

    def sh(self, script, **kwargs):
        return sandbox.run(self.home, "sh", "-c", script, **kwargs)

    def refused(self, script, message, **kwargs):
        result = self.sh(script, **kwargs)
        self.assertNotEqual(result.returncode, 0, script)
        self.assertIn(message, result.stderr, script)
        self.assertNotIn("synthetic", result.stdout)

    def spawn(self, *args, **kwargs):
        process = subprocess.Popen(args, env=self.env | kwargs.pop("env", {}), cwd=self.home, start_new_session=True,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kwargs)
        self.addCleanup(kill, process)
        return process

    def test_everything_is_open_without_a_rule(self):
        self.write(".config/newtool/token", "read\n")
        result = self.sh("cat ~/.config/newtool/token && mkdir -p ~/.brandnew/a && echo x > ~/.brandnew/a/b && "
                         "echo x > ~/file && ls ~ > /dev/null && echo written")
        self.assertEqual((result.returncode, result.stdout), (0, "read\nwritten\n"), result.stderr)

    def test_sessions_install_into_the_tools_of_the_owner(self):
        self.write(".cargo/credentials.toml")
        folders = (".cargo/bin", ".rustup", ".bun/bin", "go/bin", ".local/share/mise/installs", ".local/share/uv")
        for folder in folders:
            self.write(f"{folder}/tool", "old\n")
        for coder in (False, True):
            result = self.sh("".join(f"echo new > ~/{folder}/tool && " for folder in folders) + "echo written", coder=coder)
            self.assertEqual(result.stdout, "written\n", result.stderr)

    def test_keys_and_logins_are_closed_to_every_profile(self):
        files = [self.write(path) for path in (".secrets/ssh/key", ".ssh/id", ".config/gcloud/token", ".cargo/credentials.toml")]
        for coder in (False, True):
            for file in files:
                with self.subTest(file=file, coder=coder):
                    self.refused(f"cat {file}", "Permission denied", coder=coder)
            for command, message in (("ls ~/.secrets", "Permission denied"), ("echo x > ~/.secrets/new", "Permission denied"),
                                     ("chmod 755 ~/.secrets", "Read-only file system"), ("rm -rf ~/.secrets", "cannot remove"),
                                     ("mv ~/.secrets ~/moved", "cannot move")):
                with self.subTest(command, coder=coder):
                    self.refused(command, message, coder=coder)
        self.assertEqual({file.read_text() for file in files}, {"synthetic secret\n"})
        self.assertFalse((self.home / "moved").exists())

    @unittest.skipUnless(Path("/var/run/docker.sock").exists(), "this machine has no Docker")
    def test_docker_is_closed(self):
        connect = "import socket; socket.socket(socket.AF_UNIX).connect('/var/run/docker.sock')"
        result = sandbox.run(self.home, sys.executable, "-c", connect)
        self.assertIn("PermissionError", result.stderr)

    def test_a_path_that_became_a_folder_stays_closed(self):
        file = self.write(".netrc")
        self.refused("cat ~/.netrc", "Permission denied")
        file.unlink()
        self.write(".netrc/key")
        self.refused("cat ~/.netrc/key", "Permission denied")
        shutil.rmtree(file)
        self.write(".netrc")
        self.refused("cat ~/.netrc", "Permission denied")

    def test_what_runs_outside_is_read_only(self):
        for path in (".config/mise/config.toml", ".local/bin/tool", ".zshrc", ".dotfiles/.git/hooks/pre-commit"):
            file = self.write(path, "original\n")
            with self.subTest(path):
                self.assertEqual(self.sh(f"cat ~/{path}").stdout, "original\n")
                self.refused(f"echo x > ~/{path}", "Read-only file system")
                # A single file is a mount of its own, one in a folder is part of it.
                self.refused(f"echo x > ~/new && mv ~/new ~/{path}", "busy" if path == ".zshrc" else "Read-only file system")
                self.assertEqual(file.read_text(), "original\n")

    def test_a_secret_replaced_while_the_agent_runs_stays_closed(self):
        secret = self.write(".secrets/key")
        client = self.spawn(self.launcher, "sh", "-c", "echo ready; read -r _; cat ~/.secrets/key")
        self.assertEqual(client.stdout.readline(), "ready\n")
        self.write(".secrets/new").replace(secret)
        out, err = client.communicate("\n", timeout=5)
        self.assertEqual(out, "")
        self.assertIn("Permission denied", err)

    def test_host_exchange_is_limited_to_out(self):
        private = self.write("proj/share/private")
        result = self.sh("echo exported > ~/proj/share/out/file")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((private.parent / "out/file").read_text(), "exported\n")
        self.refused("ls ~/proj/share", "Permission denied")
        self.refused("cat ~/proj/share/private", "No such file")
        self.refused("echo x > ~/proj/share/new", "Read-only file system")
        self.assertEqual(sorted(path.name for path in private.parent.iterdir()), ["out", "private"])

    def test_an_open_folder_cannot_lead_elsewhere(self):
        self.write(".secrets/key")
        share = self.home / "proj/share"
        share.mkdir(parents=True)
        (share / "out").symlink_to(self.home / ".secrets")
        self.refused("echo ran", "symlink")

    def test_a_chat_sees_the_state_of_t3_and_a_coder_does_not(self):
        database = self.write(f"{T3}/statev2.sqlite")
        self.write(f"{T3}/attachments/image", "attached\n")
        self.write(f"{T3}/secrets/server-signing-key.bin", "signing\n")
        provider = self.write(f"{T3}/secrets/provider")
        log = self.write(".local/state/agent-sandbox/denials.log", "synthetic line\n")
        chat = self.spawn(self.launcher, "sh", "-c", f"echo ready; read -r _; cat ~/{T3}/secrets/files/card; echo x >> {database}")
        self.assertEqual(chat.stdout.readline(), "ready\n")
        # T3 writes a card after the chat has started.
        card = self.write(f"{T3}/secrets/files/card", "card\n")
        self.assertEqual(chat.communicate("\n", timeout=5), ("card\n", ""))
        self.assertEqual(database.read_text(), "synthetic secret\nx\n")
        self.assertEqual(self.sh(f"cat {log} ~/{T3}/secrets/server-signing-key.bin").stdout, "synthetic line\nsigning\n")
        self.refused(f"cat {provider}", "No such file")
        self.refused(f"echo x >> {log}", "Read-only file system")
        for file, message in ((card, "No such file"), (database, "No such file"), (log, "Permission denied")):
            self.refused(f"cat {file}", message, coder=True)
        self.refused(f"ls ~/{T3}", "Permission denied", coder=True)
        self.assertEqual(self.sh(f"cat ~/{T3}/attachments/image", coder=True).stdout, "attached\n")

    def test_the_client_keeps_the_pid_and_its_signals(self):
        client = self.spawn(self.launcher, "sh", "-c", "echo $$; exec sleep 60")
        self.assertEqual(int(client.stdout.readline()), client.pid)
        client.send_signal(signal.SIGTERM)
        self.assertEqual(client.wait(timeout=5), -signal.SIGTERM)
        self.assertEqual(self.sh("exit 7").returncode, 7)

    def test_the_client_cannot_undo_the_sandbox(self):
        self.write(".secrets/key")
        status = self.sh("grep -E 'CapEff|NoNewPrivs' /proc/self/status").stdout.split()
        self.assertEqual(status, ["CapEff:", "0" * 16, "NoNewPrivs:", "1"])
        self.refused("umount ~/.secrets && cat ~/.secrets/key", "unmount")
        other = self.spawn("sleep", "60", env={"SAMPLE": "synthetic"})
        self.assertIn(b"synthetic", Path(f"/proc/{other.pid}/environ").read_bytes())
        self.refused(f"cat /proc/{other.pid}/environ", "Permission denied")
        self.refused(f"cat /proc/{other.pid}/root{self.home}/.secrets/key", "Permission denied")

    def test_background_process_outlives_its_command_and_can_be_stopped(self):
        pid = int(self.sh("sleep 60 > /dev/null 2>&1 & echo $!").stdout)
        os.kill(pid, 0)
        self.assertEqual(self.sh(f"kill {pid}").returncode, 0)

    def test_a_client_in_a_terminal_keeps_its_sandbox(self):
        self.write(".secrets/key")
        self.write("proj/share/private")
        for coder in (False, True):
            result = self.sh(f"{self.launcher} sh -c 'echo x > ~/proj/share/out/file && echo inner && cat ~/.secrets/key'", coder=coder)
            self.assertEqual(result.stdout, "inner\n", result.stderr)
            self.assertIn("Permission denied", result.stderr)

    def test_first_sessions_at_once(self):
        self.write(".secrets/key")
        self.write("proj/share/private")
        started = [self.spawn(self.launcher, "sh", "-c", "echo x > ~/proj/share/out/$$; cat ~/.secrets/key") for _ in range(16)]
        for client in started:
            out, err = client.communicate(timeout=10)
            self.assertEqual(out, "")
            self.assertIn(".secrets/key: Permission denied", err)
        self.assertEqual(len(list((self.home / "proj/share/out").iterdir())), 16)

    def test_git_works_in_a_worktree_of_the_dotfiles(self):
        checkout = self.home / ".dotfiles"
        git = ["git", "-c", "user.name=sample", "-c", "user.email=sample@example.invalid"]
        for command in (["init", "-q", "-b", "master", checkout], ["-C", checkout, "commit", "-q", "--allow-empty", "-m", "a"],
                        ["-C", checkout, "worktree", "add", "-q", "-b", "sample", self.home / "tree"]):
            subprocess.run([*git, *command], env=self.env, check=True, capture_output=True, timeout=5)
        (checkout / ".git/hooks").mkdir(exist_ok=True)
        script = f"cd ~/tree && {' '.join(git)} commit -q --allow-empty -m b && git branch -q other && git pack-refs --all"
        result = self.sh(script)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        # It removes the branch, but can't clean its settings.
        result = self.sh("git -C ~/tree branch -q -d other")
        self.assertEqual(result.returncode, 0)
        self.assertIn("could not write config", result.stderr)
        self.refused("echo x > ~/.dotfiles/.git/hooks/pre-commit", "Read-only file system")
        self.refused("git -C ~/tree config core.hooksPath /tmp", "could not write config")

    def test_a_wrong_list_or_a_refusal_never_runs_the_client_bare(self):
        rules = self.launcher.with_name("sandbox.toml")
        good, code = rules.read_text(), self.launcher.read_text()
        for name, bad in (("list", good + 'hiden = [".new"]\n'), ("folder", good.replace('"proj/share/out/"', '"proj/out/"')),
                          ("syntax", "[session")):
            with self.subTest(name):
                rules.write_text(bad)
                self.assertEqual(self.sh("echo bare").stdout, "")
                self.assertNotEqual(self.sh("echo bare").returncode, 0)
        rules.write_text(good)
        self.assertNotEqual(sandbox.run(self.home, "sh", "-c", "echo bare", env={"AGENT_SANDBOX": "absent"}).returncode, 0)
        # As in a container without seccomp.json.
        self.assertEqual(code.count("os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS)"), 1)
        self.launcher.write_text(code.replace("os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS)", "raise PermissionError"))
        result = self.sh("echo bare")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("dcupb", result.stderr)


if __name__ == "__main__":
    from runner import main
    main()
