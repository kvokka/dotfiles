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
        self.marker = self.home / "bootstrapped"
        self.mounts = self.home / "mounts"
        self.mounts.touch()
        self.program("sudo", 'case "$1" in touch) exec "$@" ;; sh) echo "$*" >> "$HOME/setup" ;; *) exit 1 ;; esac\n')
        self.program("zsh", "")
        text = ENTRYPOINT.read_text()
        self.assertIn("bootstrapped=/var/lib/dotfiles-bootstrapped\n", text)
        self.script = self.home / "entrypoint.sh"
        self.script.write_text(text.replace("=/var/lib/dotfiles-bootstrapped\n", f"={self.marker}\n")
                               .replace("/proc/mounts", str(self.mounts)))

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
        # The first one may have stopped before the dotfiles, and what it copied may be old by now.
        (self.home / ".dotfiles/home/dot-config/mise/config.toml").write_text("# corrected\n")
        self.assertEqual(self.start(), ["bootstrap --yes", "bootstrap --yes"])
        self.assertTrue(self.marker.exists())
        self.assertEqual((self.home / ".config/mise/config.toml").read_text(), "# corrected\n")
        self.assertFalse((self.home / ".config/mise/mise").exists())
        self.marker.unlink()
        self.assertEqual(self.start()[2:], ["bootstrap --yes --skip dotfiles"])

    def test_without_the_installer_nothing_counts_as_done(self):
        self.start()
        self.marker.unlink()
        self.program("curl", "exit 22\n")
        self.assertEqual(self.start(), ["bootstrap --yes"])
        self.assertFalse(self.marker.exists())

    def test_the_other_services_do_not_bootstrap(self):
        self.assertEqual(self.start(DOTFILES_BOOTSTRAP_CONTAINER=""), [])

    def test_writable_cgroup2_mount_starts_setup_whatever_its_source(self):
        setup = self.home / "setup"
        self.mounts.write_text("none /sys/fs/cgroup cgroup2 ro,nosuid 0 0\nnone /other cgroup2 rw 0 0\n")
        self.start()
        self.assertFalse(setup.exists())
        for count, source in enumerate(("none", "cgroup"), 1):
            self.mounts.write_text(f"{source} /sys/fs/cgroup cgroup2 rw,nosuid,nodev,noexec,relatime,nsdelegate 0 0\n")
            self.start()
            self.assertTrue(setup.exists(), source)
            self.assertEqual(setup.read_text().count("mkdir main cmd"), count)


if __name__ == "__main__":
    from runner import main
    main()
