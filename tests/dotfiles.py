"""Deploy a copy of the dotfiles with the real mise into a home of a test."""

import os
import shutil
import subprocess
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
# The values of a machine that is nobody's.
MACHINE = """[vars]
name = "sample"
email = "sample@example.invalid"
github_login = "sample"
proxy_host = "https://example.invalid"
proxy_url = "https://example.invalid/v1"
"""


class Dotfiles:
    def __init__(self, home):
        self.home, checkout = home, home / ".dotfiles"
        for folder in ("home", "linux", "macos", "merge", "parts"):
            shutil.copytree(REPOSITORY / folder, checkout / folder, symlinks=True)
        config = checkout / "home/dot-config/mise"
        (config / "config.local.toml").write_text(MACHINE)
        (home / ".config").mkdir(exist_ok=True)
        (home / ".config/mise").symlink_to(config)
        # As in CI: without the daemons of the container.
        self.env = {"HOME": str(home), "PATH": os.environ["PATH"], "RUNNER_VERSION": "1"}

    def deploy(self, *targets):
        """Deploy these targets, or everything, and return the text of the first if it is a file."""
        paths = [str(self.home / target) for target in targets]
        subprocess.run(["mise", "dot", "apply", "--yes", *paths], cwd=self.home, env=self.env,
                       check=True, capture_output=True, text=True, timeout=20)
        return Path(paths[0]).read_text() if paths and Path(paths[0]).is_file() else None
