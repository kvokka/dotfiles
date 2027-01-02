"""Run cg-cmd with nono in a home of its own, without the cgroup tree and with a stand-in for it."""

import os
import resource
import secrets
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from dotfiles import kill, run_isolated

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "linux/dot-config/docker-compose/local-dev/cg-cmd"
PROFILE = REPO / "linux/dot-config/nono/profiles/agent-cmd.json"
TREE = "root=/sys/fs/cgroup/cmd\n"
SESSION = "11111111-1111-4111-8111-111111111111"


@unittest.skipUnless(sys.platform == "linux", "cg-cmd and Landlock are Linux only")
class CgCmd(unittest.TestCase):
    def setUp(self):
        # Not in /tmp: the profile opens it, and the home would be open as a whole.
        tmp = tempfile.TemporaryDirectory(prefix=".cg-cmd-", dir=REPO)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        profiles = self.home / ".config/nono/profiles"
        shutil.copytree(PROFILE.parent, profiles)
        self.profile = profiles / PROFILE.name
        self.project = self.home / "proj/work/sample"
        self.project.mkdir(parents=True)
        (self.home / ".ssh").mkdir()
        self.secret = self.home / ".ssh/id_test"
        self.secret.write_text("synthetic secret\n")
        self.env = {
            "HOME": str(self.home), "PATH": os.environ["PATH"], "SHELL": "/bin/bash",
            "NONO_PROFILE": "agent-cmd", "NONO_NO_UPDATE_CHECK": "1",
        }
        code = SCRIPT.read_text()
        self.assertEqual(code.count(TREE), 1)
        # The profile opens /tmp alone, so the folders of the sessions stay there, in one of this test.
        agents = tempfile.TemporaryDirectory()
        self.addCleanup(agents.cleanup)
        self.agents = Path(agents.name)
        code = code.replace("/tmp/agents/", f"{self.agents}/")
        self.scripts = {}
        # Plain folders take the writes of the tree. The kernel's files are missing, so its report on stderr is void.
        (self.home / "tree").mkdir()
        for name, root in {"no tree": self.home / "none/cmd", "tree": self.home / "tree"}.items():
            script = self.home / f"cg-cmd {name}"
            script.write_text(code.replace(TREE, f"root='{root}'\n"))
            script.chmod(0o755)
            self.scripts[name] = script

    def run_in(self, script, command, stdin="", **env):
        return run_isolated([script, command], cwd=self.project, env=self.env | env, input=stdin, timeout=10)

    def refused(self, script, command, unchanged=(), **env):
        """The command is refused by the sandbox, and each of these files is as before or still missing."""
        before = [Path(file).read_text() if Path(file).exists() else None for file in unchanged]
        result = self.run_in(script, command, **env)
        self.assertNotEqual(result.returncode, 0, command)
        self.assertIn("Permission denied", result.stderr, command)
        self.assertEqual([Path(file).read_text() if Path(file).exists() else None for file in unchanged], before, command)
        return result

    def test_profile_is_valid(self):
        subprocess.run(["nono", "profile", "validate", "--strict", PROFILE], check=True, capture_output=True)

    def test_interactive_t3_settings_are_read_only(self):
        settings = self.home / ".t3/userdata/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text('{"defaultAutoPull": true}\n')
        other = settings.with_name("private.json")
        other.write_text("{}")
        for command, allowed in (("cat ~/.t3/userdata/settings.json", True),
                                 ("echo x >> ~/.t3/userdata/settings.json", False),
                                 ("cat ~/.t3/userdata/private.json", False)):
            with self.subTest(command):
                result = run_isolated([SCRIPT, "--session", "sh", "-c", command], cwd=self.project,
                                      env=self.env | {"NONO_PROFILE": ""}, timeout=5)
                if allowed:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, settings.read_text())
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Permission denied", result.stderr)
        self.assertEqual(settings.read_text(), '{"defaultAutoPull": true}\n')

    def test_first_card_arrives_after_the_interactive_session_starts(self):
        folder = self.home / ".t3/userdata/secrets/files"
        child = subprocess.Popen(
            [SCRIPT, "--session", "/usr/bin/python3", "-I", "-c", """
import sys
from pathlib import Path
card = Path.home() / ".t3/userdata/secrets/files/card"
print("ready", flush=True)
expected = sys.stdin.buffer.read()
assert card.read_bytes() == expected
try:
    card.open("ab").close()
except PermissionError:
    pass
else:
    sys.exit("card is writable")
"""],
            cwd=self.project, env=self.env | {"NONO_PROFILE": ""}, start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.addCleanup(kill, child)
        self.assertTrue(select.select([child.stdout], [], [], 5)[0])
        self.assertEqual(child.stdout.readline(), b"ready\n")
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        value = secrets.token_bytes(32)
        partial = folder / "card.partial"
        partial.write_bytes(value)
        partial.chmod(0o600)
        partial.rename(folder / "card")
        out, err = child.communicate(value, timeout=5)
        self.assertFalse(value in out + err)
        self.assertEqual(child.returncode, 0, err)

    def test_card_folder_cannot_redirect_the_grant(self):
        folder = self.home / ".t3/userdata/secrets/files"
        folder.parent.mkdir(parents=True)
        folder.symlink_to(self.home / ".ssh")
        result = run_isolated([SCRIPT, "--session", "true"], cwd=self.project,
                              env=self.env | {"NONO_PROFILE": ""}, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr)

    def test_host_exchange_is_limited_to_out(self):
        share = self.home / "proj/share"
        (share / "out").mkdir(parents=True)
        script = self.scripts["no tree"]
        result = self.run_in(script, "echo exported > ~/proj/share/out/file")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((share / "out/file").read_text(), "exported\n")
        result = self.run_in(script, "echo private > ~/proj/share/file")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Permission denied", result.stderr)
        self.assertFalse((share / "file").exists())

    def test_host_exchange_cannot_redirect_the_grant(self):
        share = self.home / "proj/share"
        share.mkdir()
        (share / "out").symlink_to(share)
        result = self.run_in(self.scripts["no tree"], "echo x > ~/proj/share/file")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr)
        self.assertFalse((share / "file").exists())

    def test_command_arrives_whole(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                result = self.run_in(script, """printf '%s|' 'a  b' "it's" "\\$HOME"; cat; exit 7""", stdin="piped")
                self.assertEqual((result.stdout, result.returncode), ("a  b|it's|$HOME|piped", 7), result.stderr)

    def test_background_process_outlives_its_command_and_can_be_stopped(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                pid = int(self.run_in(script, "sleep 60 > /dev/null 2>&1 & echo $!").stdout)
                os.kill(pid, 0)
                self.assertEqual(self.run_in(script, f"kill {pid}").returncode, 0)

    def test_term_reaches_the_command(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                ready = self.project / "ready"
                child = subprocess.Popen(
                    [script, "trap 'echo stopped; exit 3' TERM; : > ready; while :; do sleep 0.1; done"],
                    cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                    start_new_session=True,
                )
                self.addCleanup(kill, child)
                deadline = time.monotonic() + 5
                while not ready.exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                child.send_signal(signal.SIGTERM)
                self.assertEqual((child.communicate(timeout=5)[0], child.returncode), ("stopped\n", 3))
                ready.unlink()

    def test_only_the_paths_of_the_profile_are_open(self):
        hook = self.home / ".dotfiles/.git/hooks/pre-commit"
        hook.parent.mkdir(parents=True)
        (self.home / ".dotfiles/.claude/worktrees/a").mkdir(parents=True)
        for name, script in self.scripts.items():
            with self.subTest(name):
                self.assertEqual(self.run_in(script, "echo kept > file && cat file").stdout, "kept\n")
                for command in (f"cat '{self.secret}'", "echo x > ~/planted", f"echo x > '{hook}'"):
                    result = self.refused(script, command, [self.home / "planted", hook])
                    self.assertNotIn("synthetic", result.stdout)
                self.assertEqual(self.run_in(script, "cd ~/.dotfiles/.claude/worktrees/a && echo x > f").returncode, 0)
                # The patches hk keeps while the hooks of a commit run.
                self.assertEqual(self.run_in(script, "echo x > ~/.dotfiles/.git/hk/patch").returncode, 0)
                # The working folder of a command opens nothing by itself.
                self.refused(script, "cd ~/.dotfiles && echo x > planted", [self.home / ".dotfiles/planted"])

    def test_placeholders_survive_while_cargo_and_ssh_stay_private(self):
        shown = ("echo ${SAMPLE_API_KEY-none} ${SSH_AUTH_SOCK-none} ${GITHUB_TOKEN-none} "
                 "${CARGO_REGISTRY_TOKEN-none} ${CARGO_REGISTRIES_SAMPLE_TOKEN-none}")
        for name, script in self.scripts.items():
            with self.subTest(name):
                result = self.run_in(script, shown, SAMPLE_API_KEY="fnox_proxy_synthetic", SSH_AUTH_SOCK="s", GITHUB_TOKEN="t",
                                     CARGO_REGISTRY_TOKEN="sample", CARGO_REGISTRIES_SAMPLE_TOKEN="sample")
                self.assertEqual(result.stdout, "fnox_proxy_synthetic none t none none\n")

    def test_mise_installs_only_missing_tools_in_the_agent_cache(self):
        # Stand in for the read-only volume and make the mise binary visible from the synthetic home.
        shared = self.home / ".local/share/mise/installs"
        profile = self.profile.read_text().replace("/opt/mise-shared", str(shared))
        self.profile.write_text(profile.replace('"read_file": [', f'"read_file": ["{shutil.which("mise")}",'))
        self.env.update(MISE_OFFLINE="1", MISE_CEILING_PATHS=str(self.home), MISE_TRUSTED_CONFIG_PATHS=str(self.project))
        with (self.project / "mise.toml").open("w") as config:
            config.write("[tools]\n")
            for name in ("sample", "extra"):
                tool = self.project / name
                tool.write_text(f"#!/bin/sh\necho {name}\n")
                tool.chmod(0o755)
                config.write(f'"http:{name}" = {{version = "1.0.0", url = "{tool.as_uri()}"}}\n')
        script = self.scripts["no tree"]
        owner = self.run_in(script, "mise install http:sample", NONO_PROFILE="")
        self.assertEqual(owner.returncode, 0, owner.stderr)
        result = self.run_in(script, "mise install && mise which sample && mise which extra")
        self.assertEqual(result.returncode, 0, result.stderr)
        sample, extra = result.stdout.splitlines()
        self.assertTrue(Path(sample).is_relative_to(shared))
        self.assertTrue(Path(extra).is_relative_to(self.home / ".cache"))
        self.assertIn("Permission denied", self.run_in(script, f"echo x > '{sample}'").stderr)

    def test_agent_and_workflow_share_packages_but_keep_separate_installs(self):
        script = self.scripts["no tree"]
        protected = (".cargo/bin", ".rustup", "go/bin", ".local/share/pnpm/global", ".bun/bin", ".local/share/uv/python")
        for directory in protected:
            (self.home / directory).mkdir(parents=True)
        credentials = self.home / ".cargo/credentials.toml"
        credentials.write_text("synthetic credentials\n")
        result = self.run_in(script, """
            set -eu
            for dir in "$CARGO_HOME"/{registry,git} "$PNPM_CONFIG_STORE_DIR" ~/go/pkg ~/.bun/install/cache ~/.npm ~/.hyperframes; do
                touch "$dir/package"
            done
            for dir in "$CARGO_HOME/bin" "$RUSTUP_HOME" "$UV_PYTHON_INSTALL_DIR"; do
                mkdir -p "$dir"
                touch "$dir/installed"
            done
            [[ "$CARGO_INSTALL_ROOT" == "$HOME/.cargo" ]]
        """, CARGO_HOME=str(self.home / ".cargo"), RUSTUP_HOME=str(self.home / ".rustup"))
        self.assertEqual(result.returncode, 0, result.stderr)
        for directory in (".cargo/registry", ".cargo/git", ".local/share/pnpm/store", "go/pkg", ".bun/install/cache", ".npm"):
            self.assertTrue((self.home / directory / "package").is_file(), directory)
        for lock in (".package-cache", ".package-cache-mutate"):
            self.assertTrue((self.home / ".cargo/agent" / lock).samefile(self.home / ".cargo" / lock))
        self.assertIn("Permission denied", self.run_in(script, "cat ~/.cargo/credentials.toml").stderr)
        self.assertEqual(self.run_in(script, "cat ~/.cargo/credentials.toml", NONO_PROFILE="").stdout,
                         credentials.read_text())
        for directory in protected:
            self.refused(script, f'touch "$HOME/{directory}/changed"', [self.home / directory / "changed"])

    def test_first_commands_at_once_share_one_cargo_cache(self):
        script = self.scripts["no tree"]
        started = []
        for _ in range(16):
            started.append(subprocess.Popen([script, 'touch "$CARGO_HOME/registry/$$"'], cwd=self.project, env=self.env,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True))
            self.addCleanup(kill, started[-1])
        self.assertEqual([(command.communicate(timeout=10)[0], command.returncode) for command in started], [("", 0)] * 16)
        self.assertEqual(len(list((self.home / ".cargo/registry").iterdir())), 16)

    def test_mbx_config_is_open_to_a_build_and_cannot_be_changed(self):
        # mbx stops the build when it cannot read this file.
        config = self.home / ".config/mbx/config.toml"
        config.parent.mkdir(parents=True)
        shutil.copyfile(REPO / "linux/dot-config/mbx/config.toml", config)
        script = self.scripts["no tree"]
        self.assertEqual(self.run_in(script, "cat ~/.config/mbx/config.toml").stdout, config.read_text())
        self.refused(script, "echo >> ~/.config/mbx/config.toml", [config])

    def test_coder_can_run_the_browser_and_read_but_not_change_video_skills(self):
        mise = self.home / ".config/mise"
        shutil.copytree(REPO / "home/dot-config/mise", mise)
        (self.home / ".local/state/mise").mkdir(parents=True)
        # Load the installed environment without installing the owner's other tools.
        self.profile.write_text(self.profile.read_text().replace('"read_file": [', f'"read_file": ["{shutil.which("mise")}",'))
        self.env.update(AGENT_CONTEXT="session", CODEX_TOOL_CALL_ID="sample", RUNNER_VERSION="1",
                        MISE_AUTO_INSTALL="false", MISE_OFFLINE="1", MISE_CEILING_PATHS=str(self.home))
        coder = self.home / ".t3/codex-coder"
        skill = coder / "plugins/cache/media/media/1/skills/movie/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("sample skill\n")
        claude = self.home / ".claude/plugins/cache/media/media/1/skills/movie/SKILL.md"
        claude.parent.mkdir(parents=True)
        claude.write_text("sample skill\n")
        config = coder / "config.toml"
        config.write_text("private\n")
        script = self.scripts["no tree"]
        chrome = self.home / ".agent-browser/browsers/chrome-100.0/chrome"
        chrome.parent.mkdir(parents=True)
        chrome.write_text("#!/bin/sh\necho chrome\n")
        chrome.chmod(0o755)
        command = '"$HYPERFRAMES_BROWSER_PATH" && cat "' + str(skill) + '"'
        result = self.run_in(script, command)
        self.assertEqual((result.returncode, result.stdout), (0, "chrome\nsample skill\n"), result.stderr)
        platform = {"aarch64": "linux-arm64", "x86_64": "linux64"}[os.uname().machine]
        for version in ("100.9", "100.10", "100.11"):
            shell = self.home / ".t3/tools/chrome-headless-shell" / platform / version / "chrome-headless-shell"
            shell.parent.mkdir(parents=True)
            shell.write_text(f"#!/bin/sh\necho {version}\n")
            if version != "100.11":
                shell.chmod(0o755)
        result = self.run_in(script, command)
        self.assertEqual((result.returncode, result.stdout), (0, "100.10\nsample skill\n"), result.stderr)
        guides = self.home / ".cache/project-video/revision"
        result = self.run_in(script, f'mkdir -p "{guides}" && cp "{claude}" "{guides}/SKILL.md" && cat "{guides}/SKILL.md"')
        self.assertEqual((result.returncode, result.stdout), (0, claude.read_text()), result.stderr)
        for blocked in (f'cat "{config}"', f'echo edit >> "{skill}"', f'echo edit >> "{claude}"', f'echo edit >> "{chrome}"'):
            self.refused(script, blocked, [config, skill, claude, chrome])

    def test_workflows_and_marketplaces_are_open_to_read_and_cannot_be_changed(self):
        for path in (".t3/workflows/a.sh", ".codex/.tmp/marketplaces/a.sh", ".t3/codex-coder/.tmp/marketplaces/a.sh"):
            program = self.home / path
            program.parent.mkdir(parents=True)
            program.write_text("echo ran\n")
            self.assertEqual(self.run_in(self.scripts["no tree"], f"sh ~/{path}").stdout, "ran\n")
            self.refused(self.scripts["no tree"], f"echo >> ~/{path}", [program])

    def test_session_is_left_for_the_log_of_refusals(self):
        commands = self.home / ".local/state/nono-denials/sessions/commands"
        commands.parent.mkdir(parents=True)
        for name, script in self.scripts.items():
            with self.subTest(name):
                commands.write_text("")
                pid = self.run_in(script, "echo $$", T3CODE_THREAD_ID="thread").stdout.strip()
                self.run_in(script, ":", T3CODE_THREAD_ID="stale", CODEX_THREAD_ID="codex-thread")
                self.run_in(script, ":", CLAUDE_PLUGIN_ROOT="/plugin")
                claude, codex = (line.split("\t") for line in commands.read_text().splitlines())
                self.assertEqual(claude[:5], [pid, "claude", "thread", str(self.project), "profile=agent-cmd"])
                self.assertEqual(codex[1:3], ["codex", "codex-thread"])

    def test_clients_and_interactive_commands_register_before_the_first_denial(self):
        script = self.home / ".config/docker-compose/local-dev/cg-cmd"
        script.parent.mkdir(parents=True)
        shutil.copy(self.scripts["no tree"], script)
        self.profile.write_text(self.profile.read_text().replace('"read_file": [', f'"read_file": ["{shutil.which("nono")}",'))
        # The runner may already be inside Landlock. Opening for write does not change the mask.
        mask = Path("/proc/self/coredump_filter")
        initial = mask.read_text().strip()
        hard = resource.getrlimit(resource.RLIMIT_CORE)[1]
        try:
            os.close(os.open(mask, os.O_WRONLY))
            can_set = True
        except PermissionError:
            can_set = False
        commands = self.home / ".local/state/nono-denials/sessions/commands"
        for name, agent in (("claude", "claude"), ("codex-trusted", "codex")):
            client = self.home / ".local/bin" / name
            client.parent.mkdir(parents=True, exist_ok=True)
            probe = 'echo $$ "$(< /proc/self/coredump_filter)" "$(ulimit -Hc)"'
            client.write_text('#!/bin/bash\n' + probe + '\nexport ' + (
                'CODEX_THREAD_ID=child' if agent == "codex" else 'CLAUDE_CODE_SESSION_ID=child'
            ) + f'\n"$1" \'{probe}\'\n')
            client.chmod(0o755)
            for profile in ("", "agent-cmd"):
                with self.subTest(agent=agent, profile=profile):
                    commands.unlink(missing_ok=True)
                    result = run_isolated([script, "--session", client, script], cwd=self.project, timeout=5,
                                          env=self.env | {"NONO_PROFILE": profile, "AGENT_CONTEXT": "session",
                                                          "T3CODE_THREAD_ID": "owner"})
                    self.assertEqual(result.returncode, 0, result.stderr)
                    outer, inner = (line.split() for line in result.stdout.splitlines())
                    expected = "00000000" if agent == "claude" and can_set else initial
                    self.assertEqual(outer[1], expected)
                    self.assertEqual(inner[1:], outer[1:])
                    if agent == "claude" and expected != "00000000":
                        self.assertEqual(outer[2], "0")
                    if agent == "codex":
                        self.assertEqual(outer[2], "unlimited" if hard == resource.RLIM_INFINITY else str(hard // 1024))
                    marker = ["core=0"] if agent == "claude" and expected == "00000000" else []
                    session, command = ("agent-session", profile) if profile else ("agent-interactive",) * 2
                    self.assertEqual([line.split("\t") for line in commands.read_text().splitlines()], [
                        [outer[0], agent, "owner", str(self.project), f"profile={session}", *marker],
                        [inner[0], agent, "child" if agent == "codex" else "owner", str(self.project), f"profile={command}", *marker],
                    ])

    def test_nested_claude_cannot_rely_on_a_file_limit_for_piped_dumps(self):
        # A terminal can read this folder but cannot change the simulated kernel settings.
        local = self.home / ".config/docker-compose/local-dev"
        local.mkdir(parents=True)
        script = local / "cg-cmd"
        code = self.scripts["no tree"].read_text().replace("/proc/self/coredump_filter", str(local / "mask"))
        script.write_text(code.replace("/proc/sys/kernel/core_pattern", str(local / "pattern")))
        script.chmod(0o755)
        (local / "mask").write_text("00000033\n")
        (local / "pattern").write_text("|/bin/collector\n")
        client = local / "claude"
        client.write_text("#!/bin/sh\necho started\n")
        client.chmod(0o755)
        result = run_isolated([script, "--session", "sh", "-c", 'exec "$1" --session "$2"', "test", script, client],
                              cwd=self.project, env=self.env | {"NONO_PROFILE": ""}, timeout=5)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("piped core dumps", result.stderr)
        self.assertEqual(result.stdout, "")
        # T3 enters Landlock through zsh. It must prepare the mask before Claude starts.
        self.profile.write_text(self.profile.read_text().replace('"read_file": [', f'"read_file": ["{shutil.which("nono")}",'))
        for pattern, expected in (("core", "00000033"), ("|/bin/collector", "0")):
            (local / "pattern").write_text(pattern + "\n")
            result = run_isolated([script, "--session", "/usr/bin/zsh", "-fc", 'exec "$1" --session "$2"', "test", script, client],
                                  cwd=self.project, env=self.env | {"NONO_PROFILE": ""}, timeout=5)
            self.assertEqual((result.returncode, result.stdout), (0, "started\n"), result.stderr)
            self.assertEqual((local / "mask").read_text(), expected + "\n")
            entries = (self.home / ".local/state/nono-denials/sessions/commands").read_text().splitlines()
            self.assertEqual([line.split("\t")[1] for line in entries[-2:]], ["terminal", "claude"])
        # A direct launch can set the mask even with the same pipe configured.
        (local / "mask").write_text("00000033\n")
        result = run_isolated([script, "--session", client], cwd=self.project, env=self.env, timeout=5)
        self.assertEqual((result.returncode, result.stdout), (0, "started\n"), result.stderr)
        self.assertEqual((local / "mask").read_text(), "0\n")

    def test_only_interactive_sessions_can_read_the_active_log(self):
        log = self.home / ".local/state/nono-denials/denials.log"

        def launch(command, profile=""):
            return run_isolated([SCRIPT, "--session", "sh", "-c", command], cwd=self.project,
                                env=self.env | {"NONO_PROFILE": profile}, timeout=5)

        read = "cat ~/.local/state/nono-denials/denials.log"
        first = launch(read)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, "")
        log.write_text("denied\n")
        self.assertEqual(launch(read).stdout, "denied\n")
        log.with_suffix(".log.1").touch()
        for result in (launch("echo changed >> ~/.local/state/nono-denials/denials.log"), launch(read, "agent-cmd"),
                       launch(read + ".1")):
            self.assertIn("Permission denied", result.stderr)
            self.assertNotEqual(result.returncode, 0)
        self.assertEqual(log.read_text(), "denied\n")
        self.refused(self.scripts["no tree"], 'cat ~/.local/state/nono-denials/denials.log')
        log.unlink()
        log.symlink_to(self.secret)
        result = run_isolated([SCRIPT, "--session", "true"], cwd=self.project, env=self.env | {"NONO_PROFILE": ""}, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr)

    def test_session_has_a_temporary_folder_of_its_own(self):
        own = str(self.agents / SESSION)
        for name, script in self.scripts.items():
            for profile in ("agent-cmd", ""):
                with self.subTest(name, profile=profile):
                    def tmpdir(**env):
                        return self.run_in(script, 'echo "$TMPDIR"', NONO_PROFILE=profile, **env).stdout.strip()
                    self.assertEqual(tmpdir(CLAUDE_CODE_SESSION_ID=SESSION), own)
                    self.assertEqual(tmpdir(CODEX_THREAD_ID=SESSION), own)
                    made = self.run_in(script, "mktemp -d", NONO_PROFILE=profile, CLAUDE_CODE_SESSION_ID=SESSION)
                    self.assertEqual(Path(made.stdout.strip()).parent, Path(own), made.stderr)
                    for env in ({}, {"CLAUDE_CODE_SESSION_ID": "../escape"},
                                {"CLAUDE_CODE_SESSION_ID": SESSION, "CLAUDE_PLUGIN_ROOT": "/plugin"}):
                        self.assertNotIn(str(self.agents), tmpdir(**env))
        self.assertEqual([path.name for path in self.agents.iterdir()], [SESSION])

    def test_disk_guard_finds_the_session_and_its_reason_is_reported(self):
        script = self.scripts["tree"]
        killed = self.home / ".local/state/disk-guard/killed"
        killed.mkdir(parents=True)
        # The command plays disk-guard: it leaves the reason under the name of its own cgroup.
        play = f"cd '{self.home}/tree' && echo * && echo 'the disk is full' > ~/.local/state/disk-guard/killed/$(echo *); exit 137"
        result = self.run_in(script, play, NONO_PROFILE="", CLAUDE_CODE_SESSION_ID=SESSION)
        self.assertRegex(result.stdout, rf"^\d+-\d+-{SESSION}\n$")
        self.assertIn("cg-cmd: this command was killed: the disk is full\n", result.stderr)
        self.assertEqual(result.returncode, 137)
        self.assertEqual(list(killed.iterdir()), [])

    def test_plugin_hooks_and_other_instances_run_without_nono(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                for env in ({"CLAUDE_PLUGIN_ROOT": "/plugin"}, {"NONO_PROFILE": ""}):
                    self.assertEqual(self.run_in(script, f"cat '{self.secret}'", **env).stdout, "synthetic secret\n")

    def test_never_runs_bare_when_nono_cannot_start(self):
        for name, script in self.scripts.items():
            with self.subTest(name):
                missing = self.run_in(script, "echo bare", PATH="/usr/bin:/bin")
                unknown = self.run_in(script, "echo bare", NONO_PROFILE="absent")
                self.profile.write_text("{ broken")
                broken = self.run_in(script, "echo bare")
                shutil.copyfile(PROFILE, self.profile)
                for result in (missing, unknown, broken):
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("nono", result.stderr)


if __name__ == "__main__":
    from runner import main
    main()
