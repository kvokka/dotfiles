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
        self.home, self.checkout = home, home / ".dotfiles"
        self.checkout.mkdir()
        for path in REPOSITORY.iterdir():
            if path.name in (".miserc.toml", "home", "linux", "macos", "merge", "parts"):
                (shutil.copytree if path.is_dir() else shutil.copy)(path, self.checkout / path.name, **({"symlinks": True} if path.is_dir() else {}))
            elif path.match("mise*.toml") and path.name != "mise.local.toml":
                shutil.copy(path, self.checkout)
        (self.checkout / "mise.local.toml").write_text(MACHINE)
        # As in CI: without the daemons of the container.
        self.env = {"HOME": str(home), "PATH": os.environ["PATH"], "RUNNER_VERSION": "1",
                    "MISE_TRUSTED_CONFIG_PATHS": str(self.checkout)}

    def deploy(self, *targets):
        """Deploy these targets, or everything, and return the text of the first if it is a file."""
        paths = [str(self.home / target) for target in targets]
        subprocess.run(["mise", "-C", self.checkout, "dot", "apply", "--yes", *paths], cwd=self.home, env=self.env,
                       check=True, capture_output=True, text=True, timeout=20)
        return Path(paths[0]).read_text() if paths and Path(paths[0]).is_file() else None
