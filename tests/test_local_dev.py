"""Run the dc commands of the zsh aliases with a docker-compose that prints what it is given."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ALIASES = Path(__file__).resolve().parents[1] / "homedir/dot_config/zshrc.d/executable_100-aliases.zsh"
KEYS = ("kvokka-agent", "kvokka-agent.pub", "known_hosts", "cat", "cat.pub")


class LocalDev(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        compose = self.home / "bin/docker-compose"
        compose.parent.mkdir()
        compose.write_text('#!/bin/sh\nshift 2\necho "$DEV_ENV|$DEV_SUFFIX|$DEV_PORTS|$DEV_SSH_AGENT|$DEV_SSH_CAT_PUB|$*"\n')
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

    def test_default_environment(self):
        ended = self.zsh("dcup")
        self.assertEqual((ended.stdout, ended.stderr), ("MacDevContainer|||||up -d\n", ""))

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
        self.assertEqual(ended.stdout, "MacDevContainer|||/dev/null||up -d\nunset\n")
        self.assertIn("kvokka-agent on this host", ended.stderr)

    def test_a_name_that_is_no_hostname_is_refused(self):
        for name in ("my env", "a_b", "-a", "a/b", "ш", "a" * 43):
            ended = self.zsh("dcup", DEV_ENV=name)
            self.assertNotEqual(ended.returncode, 0, name)
            self.assertEqual(ended.stdout, "", name)


if __name__ == "__main__":
    unittest.main()
