"""Start the entrypoint of the dev container on a home of its own, with mise, sudo and the installer played."""

import subprocess
import tempfile
import unittest
from pathlib import Path

ENTRYPOINT = Path(__file__).resolve().parents[1] / "macos/dot-config/docker-compose/local-dev/entrypoint.sh"


class Entrypoint(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        config = self.home / ".dotfiles/home/dot-config/mise"
        config.mkdir(parents=True)
        (config / "config.toml").touch()
        self.program("mise", 'cat "$HOME/.config/mise/config.toml" && echo "$*" >> "$HOME/calls"\nexit "${MISE_FAILS:-0}"\n')
        self.program("curl", 'echo \'mkdir -p "$HOME/.local/bin" && cp "$HOME/bin/mise" "$HOME/.local/bin/mise"\'\n')
        # The marker and the cgroups are those of the machine that runs the test: neither is touched.
        self.marker = self.home / "bootstrapped"
        self.program("sudo", '[ "$1" != touch ] || exec "$@"\n')
        self.program("zsh", "")
        text = ENTRYPOINT.read_text()
        self.assertIn("bootstrapped=/var/lib/dotfiles-bootstrapped\n", text)
        self.script = self.home / "entrypoint.sh"
        self.script.write_text(text.replace("=/var/lib/dotfiles-bootstrapped\n", f"={self.marker}\n"))

    def program(self, name, text):
        file = self.home / "bin" / name
        file.parent.mkdir(exist_ok=True)
        file.write_text(f"#!/bin/sh\n{text}")
        file.chmod(0o755)

    def start(self, **variables):
        """Start a container and return the calls of mise since the first one."""
        env = {"HOME": str(self.home), "PATH": f"{self.home}/bin:/usr/bin:/bin", "DOTFILES_BOOTSTRAP_CONTAINER": "true"}
        subprocess.run(["sh", self.script, "true"], cwd=self.home, env=env | variables, stdin=subprocess.DEVNULL,
                       capture_output=True, check=True, timeout=15)
        calls = self.home / "calls"
        return calls.read_text().splitlines() if calls.exists() else []

    def test_each_new_console_bootstraps_once(self):
        self.assertEqual(self.start(), ["bootstrap --yes"])
        self.assertEqual(self.start(), ["bootstrap --yes"])

    def test_a_new_container_keeps_the_dotfiles_of_an_old_volume(self):
        self.start()
        (self.home / ".dotfiles/home/dot-config/mise/config.toml").write_text("mistake = [\n")
        self.marker.unlink()
        self.assertEqual(self.start()[1:], ["bootstrap --yes --skip dotfiles"])
        self.assertEqual((self.home / ".config/mise/config.toml").read_text(), "")

    def test_a_failed_bootstrap_is_tried_again(self):
        self.start(MISE_FAILS="1")
        self.assertFalse(self.marker.exists())
        self.assertEqual(len(self.start()), 2)

    def test_the_other_services_do_not_bootstrap(self):
        self.assertEqual(self.start(DOTFILES_BOOTSTRAP_CONTAINER=""), [])


if __name__ == "__main__":
    unittest.main()
