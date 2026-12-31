"""Run the mise task `bootstrap:atuin` from a bare environment, with the real fnox, a throwaway key and a made-up atuin."""

import os
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "home/dot-config/mise"
# Logged in once `session` exists. A login takes the secrets from the environment alone.
ATUIN = """#!/bin/sh
echo "$1" >> "$HOME/calls"
case $1 in
  status | sync) [ -f "$HOME/session" ] ;;
  login) [ "$ATUIN_PASSWORD/$ATUIN_ENCRYPTION_KEY" = made-up-password/made-up-key ] && touch "$HOME/session" ;;
esac
"""


class BootstrapAtuin(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.key = self.home / "key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.key], check=True, timeout=10)
        recipient = " ".join(self.key.with_suffix(".pub").read_text().split()[:2])
        (self.home / ".zshenv").write_text(f"export FNOX_AGE_KEY_FILE={self.key}\n")

        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        (bin_dir / "atuin").write_text(ATUIN)
        (bin_dir / "atuin").chmod(0o755)
        for tool in ("mise", "fnox"):
            real = subprocess.run(["mise", "which", tool], capture_output=True, text=True, timeout=10).stdout.strip()
            (bin_dir / tool).symlink_to(real or shutil.which(tool))
        self.env = {"HOME": str(self.home), "PATH": f"{bin_dir}:/usr/bin:/bin"}

        fnox = self.home / ".config/fnox/config.toml"
        fnox.parent.mkdir(parents=True)
        fnox.write_text(f'[providers]\nage = {{ type = "age", recipients = ["{recipient}"] }}\n[secrets]\n')
        for name, value in (("ATUIN_PASSWORD", "made-up-password"), ("ATUIN_ENCRYPTION_KEY", "made-up-key")):
            subprocess.run(["fnox", "set", name, "--config", fnox, "--provider", "age"], input=value, text=True,
                           env=self.env, check=True, capture_output=True, timeout=10)

        # The task alone: with the tools of the config, mise would install them first.
        (self.home / ".config/mise").mkdir()
        run = tomllib.loads((CONFIG / "config.toml").read_text())["tasks"]["bootstrap:atuin"]["run"]
        (self.home / ".config/mise/config.toml").write_text(f"[tasks.\"bootstrap:atuin\"]\nrun = '{run}'\n")
        shutil.copy(CONFIG / "bootstrap-atuin", self.home / ".config/mise")

    def bootstrap(self):
        # As the entrypoint of the container does: from sh, with nothing of ~/.zshenv.
        ended = subprocess.run(["sh", "-c", "mise run bootstrap:atuin"], cwd=self.home, env=self.env,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
        calls = self.home / "calls"
        return ended, calls.read_text().split() if calls.exists() else []

    def test_logs_in_once(self):
        ended, calls = self.bootstrap()
        self.assertEqual((ended.returncode, calls), (0, ["status", "login", "gen-completions", "sync"]), ended.stderr)
        _, calls = self.bootstrap()
        self.assertEqual(calls.count("login"), 1)

    def test_a_machine_without_the_key_skips_and_says_so(self):
        self.key.unlink()
        ended, calls = self.bootstrap()
        self.assertEqual((ended.returncode, calls), (0, []), ended.stderr)
        self.assertIn("skip: no key of fnox", ended.stdout)

    def test_a_refused_login_fails_the_bootstrap(self):
        (self.home / "bin/atuin").write_text(ATUIN.replace("made-up-key", "another-key"))
        ended, calls = self.bootstrap()
        self.assertNotEqual(ended.returncode, 0)
        self.assertEqual(calls, ["status", "login"])


if __name__ == "__main__":
    from runner import main
    main()
