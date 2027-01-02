"""Check how the dc commands select an environment and the prompt identifies it."""

import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALIASES = ROOT / "macos/dot-config/zshrc.d/110-local-dev.zsh"
THEME = ROOT / "home/dot-config/oh-my-posh/config.toml"
COMPOSE = ROOT / "macos/dot-config/docker-compose/local-dev/docker-compose.yml"
KEYS = ("kvokka-agent", "kvokka-agent.pub", "known_hosts")


class LocalDev(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        compose = self.home / "bin/docker-compose"
        compose.parent.mkdir()
        compose.write_text('#!/bin/sh\nshift 2\necho "$DEV_ENV|$DEV_SUFFIX|$DEV_PORTS|$DEV_SSH_AGENT|$*"\n')
        compose.chmod(0o755)
        self.keys = self.home / ".secrets/ssh"
        self.keys.mkdir(parents=True)
        for name in KEYS:
            (self.keys / name).touch()

    def zsh(self, commands, **variables):
        env = {"HOME": str(self.home), "PATH": f"{self.home}/bin:{os.environ['PATH']}", **variables}
        # eval: an alias is known only to what is read after it.
        script = f"source {ALIASES}; eval {commands!r}"
        return subprocess.run(["zsh", "-f", "-o", "aliases", "-c", script], env=env, capture_output=True, text=True, timeout=10)

    def test_docker_limits_the_log_of_every_service_that_prints(self):
        query = '.services | to_entries | map(select(.key != "console" and .value.logging.driver != "local")) | map(.key)'
        ended = subprocess.run(["yq", "-o=json", "-I=0", query, COMPOSE], check=True, capture_output=True, text=True, timeout=5)
        self.assertEqual(ended.stdout, "[]\n")

    def test_default_environment(self):
        ended = self.zsh("dcup")
        self.assertEqual((ended.stdout, ended.stderr), ("MacDevContainer||||up -d\n", ""))

    def test_prompt_shows_the_environment_only_inside_the_container(self):
        # Give the theme a synthetic Docker marker and hostname, including in CI outside Docker.
        theme = self.home / "theme.toml"
        theme.write_text(THEME.read_text().replace("/.dockerenv", "./.dockerenv"))
        data = self.home / "session.json"
        data.write_text('{"version":1,"env":{"HostName":"Build-Box"}}')
        for inside in (False, True):
            with self.subTest(inside=inside):
                if inside:
                    (self.home / ".dockerenv").touch()
                prompt = subprocess.run(
                    [shutil.which("oh-my-posh"), "print", "primary", "--plain", "--config", theme, "--data", data],
                    cwd=self.home, env={"HOME": str(self.home), "PATH": str(self.home / "bin")},
                    check=True, capture_output=True, text=True, timeout=5,
                )
                self.assertEqual("build-box" in prompt.stdout, inside)

    def test_another_environment_until_the_default_is_chosen_again(self):
        ended = self.zsh("dcenv Second 1; dcup; dcrebuild; dcenv; dcps")
        lines = [line.split("|") for line in ended.stdout.splitlines()]
        self.assertEqual([line[:3] for line in lines], [["Second", "-second", "1"]] * 3 + [["MacDevContainer", "", ""]])
        self.assertIn("--volumes", lines[1][-1])

    def test_a_host_chooses_its_environment(self):
        self.assertTrue(self.zsh("dcup", DEV_ENV="vps").stdout.startswith("vps|-vps||"))

    def test_a_missing_key_is_empty_in_the_container(self):
        (self.keys / "kvokka-agent").unlink()
        ended = self.zsh("dcup; echo ${DEV_SSH_AGENT-unset}")
        self.assertEqual(ended.stdout, "MacDevContainer|||/dev/null|up -d\nunset\n")
        self.assertIn("kvokka-agent on this host", ended.stderr)

    def test_a_name_that_is_no_hostname_is_refused(self):
        for name in ("my env", "a_b", "-a", "a/b", "ш", "a" * 43):
            ended = self.zsh("dcup", DEV_ENV=name)
            self.assertNotEqual(ended.returncode, 0, name)
            self.assertEqual(ended.stdout, "", name)

    def dce(self, setting_up, bootstrapped, running=True):
        """dce on a container in the given state, played by docker-compose."""
        (self.home / "bin/docker-compose").write_text(f"""#!/bin/sh
shift 2
case "$*" in
  *" true") exit {0 if running else 1} ;;
  *"while pgrep"*) until [ -s "$HOME/logs.pid" ]; do sleep 0.01; done; echo waited ;;
  *pgrep*) exit {0 if setting_up else 1} ;;
  *"test -f"*) exit {0 if bootstrapped else 1} ;;
  logs*) echo "installing"; echo $$ > "$HOME/logs.pid"; exec sleep 60 ;;
  *) echo "$*" ;;
esac
""")
        return self.zsh("dce")

    def test_dce_opens_a_ready_container_at_once(self):
        ended = self.dce(setting_up=False, bootstrapped=True)
        self.assertEqual((ended.stdout, ended.stderr), ("exec -it console zsh\n", ""))

    def test_dce_blames_no_bootstrap_for_a_stopped_container(self):
        ended = self.dce(setting_up=False, bootstrapped=False, running=False)
        self.assertEqual((ended.returncode, ended.stdout, ended.stderr), (1, "", ""))

    def test_dce_shows_the_log_until_the_container_is_set_up(self):
        ended = self.dce(setting_up=True, bootstrapped=True)
        self.assertEqual(ended.stdout, "installing\nwaited\nexec -it console zsh\n")
        self.assertIn("still being set up", ended.stderr)
        self.assertNotIn("did not finish", ended.stderr)
        # The log is followed no longer. dce ends the program without waiting for it.
        pid, deadline = int((self.home / "logs.pid").read_text()), time.monotonic() + 10
        with self.assertRaises(ProcessLookupError):
            while time.monotonic() < deadline:
                os.kill(pid, 0)
                time.sleep(0.02)

    def test_dce_says_that_the_bootstrap_failed_and_opens_the_shell(self):
        ended = self.dce(setting_up=False, bootstrapped=False)
        self.assertEqual(ended.stdout, "exec -it console zsh\n")
        self.assertIn("did not finish", ended.stderr)


if __name__ == "__main__":
    from runner import main
    main()
