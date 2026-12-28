"""Start `mise bootstrap` the way a new machine, an old one and a new container do. The releases of mise are played."""

import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
ENTRYPOINT = REPOSITORY / "home/dot-config/docker-compose/local-dev/entrypoint.sh"
NEEDED = tomllib.loads((REPOSITORY / "mise.toml").read_text())["min_version"]
OLD = "2026.1.0"
# Like mise: an update to no version in particular skips a release that is too young, here the one the config needs.
MISE = f"""#!/bin/sh
version=$(cat "$HOME/version")
[ "$1" != -C ] || shift 2
case $1 in
  self-update) echo "${{3:-$version}}" > "$HOME/version" ;;
  trust) ;;
  *)
    if [ "$version" != {NEEDED} ]; then
      echo "mise ERROR mise version {NEEDED} is required, but you are using $version" >&2
      exit 1
    fi
    echo "$*" >> "$HOME/calls"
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
        self.checkout = self.home / ".dotfiles"
        self.checkout.mkdir()
        for name in ("install.sh", "mise.toml"):
            shutil.copy(REPOSITORY / name, self.checkout)
        self.program("release", MISE)
        # https://mise.run installs the version it is told, or a release that is old enough.
        self.program("stubs/curl", f"""#!/bin/sh
echo 'mkdir -p "$HOME/.local/bin"; cp "$HOME/release" "$HOME/.local/bin/mise"; v=${{MISE_VERSION:-{OLD}}}; echo "${{v#v}}" > "$HOME/version"'
""")
        # The real marker and the cgroups belong to the machine that runs the test.
        self.program("stubs/sudo", '#!/bin/sh\n[ "$1" != touch ] || exec "$@"\n')

    def program(self, name, text):
        file = self.home / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        file.chmod(0o755)

    def installed(self, version):
        self.program(".local/bin/mise", MISE)
        (self.home / "version").write_text(f"{version}\n")

    def run_sh(self, *command, **variables):
        ended = subprocess.run(["sh", *command], cwd=self.home, env=self.env | variables, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=15)
        self.assertEqual(ended.returncode, 0, ended.stderr)
        calls = self.home / "calls"
        return calls.read_text().splitlines() if calls.exists() else []

    def container(self, applied):
        marker = self.home / "bootstrapped"
        self.program("stubs/zsh", "#!/bin/sh\n[ \"$1\" != -c ] || exec sh -c \"$2\"\n")
        text = ENTRYPOINT.read_text()
        self.assertIn("bootstrapped=/var/lib/dotfiles-bootstrapped\n", text)
        self.program("entrypoint.sh", text.replace("=/var/lib/dotfiles-bootstrapped\n", f"={marker}\n"))
        if applied:
            (self.home / ".local/.dotfiles-applied").touch()
        calls = self.run_sh("entrypoint.sh", DOTFILES_BOOTSTRAP_CONTAINER="true")
        self.assertTrue(marker.exists())
        return calls

    # All files go before the bootstrap: a daemon that starts during it finds its settings.
    def test_a_new_machine_gets_the_version_the_config_needs(self):
        calls = self.run_sh(self.checkout / "install.sh", "--skip", "packages")
        self.assertEqual(calls, ["dot apply --yes", "bootstrap --yes --skip packages", "run bootstrap:atuin"])

    def test_an_old_mise_is_updated_to_the_version_the_config_needs(self):
        self.installed(OLD)
        self.assertIn("bootstrap --yes", self.run_sh(self.checkout / "install.sh"))
        self.assertEqual((self.home / "version").read_text().strip(), NEEDED)

    def test_a_new_volume_gets_the_dotfiles_and_then_the_keys_of_t3(self):
        calls = self.container(applied=False)
        self.assertEqual(calls[-1], f"dot apply --yes {self.home}/.t3/userdata")
        self.assertIn("bootstrap --yes", calls)

    def test_a_new_container_on_an_old_volume_finds_mise(self):
        self.installed(NEEDED)
        self.assertEqual(self.container(applied=True), ["bootstrap --yes", "run bootstrap:atuin"])


if __name__ == "__main__":
    unittest.main()
