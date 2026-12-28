"""Start `mise bootstrap` the way a new machine and a new container do. The releases of mise are played."""

import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "homedir"
SCRIPT = SOURCE / ".chezmoiscripts/run_once_after_100_mise-bootstrap.sh"
ENTRYPOINT = SOURCE / "dot_config/docker-compose/local-dev/executable_entrypoint.sh"
# Like mise: an update to no version in particular skips a release that is too young, here 2.0, which the config needs.
MISE = """#!/bin/sh
version=$(cat "$HOME/version")
case $1 in
  self-update) echo "${3:-$version}" > "$HOME/version" ;;
  *)
    if [ "$version" != 2026.2.0 ]; then
      echo "mise ERROR mise version 2026.2.0 is required, but you are using $version" >&2
      exit 1
    fi
    echo "$1" >> "$HOME/calls"
    # The task `bootstrap` calls mise by its name.
    [ "$1" != bootstrap ] || sh -c 'mise run bootstrap:atuin' ;;
esac
"""


class BootstrapMise(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.env = {"HOME": str(self.home), "PATH": f"{self.home}/stubs:/usr/bin:/bin"}
        self.program("release", MISE)
        # https://mise.run installs a release that is old enough.
        self.program("stubs/curl", """#!/bin/sh
echo 'mkdir -p "$HOME/.local/bin"; cp "$HOME/release" "$HOME/.local/bin/mise"; echo 2026.1.0 > "$HOME/version"'
""")

    def program(self, name, text):
        file = self.home / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        file.chmod(0o755)

    def run_sh(self, *command, **variables):
        return subprocess.run(["sh", *command], cwd=self.home, env=self.env | variables, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=15)

    def calls(self):
        calls = self.home / "calls"
        return calls.read_text().split() if calls.exists() else []

    def test_a_new_machine_gets_the_version_the_config_needs(self):
        ended = self.run_sh(SCRIPT)
        self.assertEqual(ended.returncode, 0, ended.stderr)
        self.assertEqual((self.home / "version").read_text().strip(), "2026.2.0")
        self.assertIn("bootstrap", self.calls())

    def test_a_new_container_on_an_old_volume_finds_mise(self):
        self.program(".local/bin/mise", MISE)
        (self.home / "version").write_text("2026.2.0\n")
        (self.home / ".local/.dotfiles-applied").touch()
        marker = self.home / "bootstrapped"
        # The real marker and the cgroups belong to the machine that runs the test.
        self.program("stubs/sudo", '#!/bin/sh\n[ "$1" != touch ] || exec "$@"\n')
        self.program("stubs/zsh", "#!/bin/sh\n")
        text = ENTRYPOINT.read_text()
        self.assertIn("bootstrapped=/var/lib/dotfiles-bootstrapped\n", text)
        self.program("entrypoint.sh", text.replace("=/var/lib/dotfiles-bootstrapped\n", f"={marker}\n"))
        ended = self.run_sh("entrypoint.sh", DOTFILES_BOOTSTRAP_CONTAINER="true")
        self.assertEqual(self.calls(), ["bootstrap", "run"], ended.stderr)
        self.assertTrue(marker.exists())


if __name__ == "__main__":
    unittest.main()
