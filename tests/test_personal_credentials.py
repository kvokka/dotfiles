"""Check private zsh, Git helpers and service credentials without a login."""

import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from dotfiles import Dotfiles, REPOSITORY


class PersonalCredentials(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "proj/work/o/sample"
        self.project.mkdir(parents=True)
        self.bin = self.home / ".local/bin"
        self.env = {"HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "FNOX_DAEMON": "off"}
        dot = Dotfiles(self.home)
        dot.deploy(".config/git/config", ".local/bin", ".config/zshrc.d")
        (self.home / ".zshrc").write_text("""
mise_active() { return 0; }
source ~/.config/zshrc.d/100-aliases.zsh
[[ $OSTYPE != linux* ]] || source ~/.config/zshrc.d/510-agents.zsh
source ~/.config/zshrc.d/800-secrets.zsh
""")
        config = self.home / ".config/fnox/config.toml"
        config.parent.mkdir(exist_ok=True)
        # Take only the global activation setting, never the owner's credentials.
        source = REPOSITORY / "home/dot-config/fnox/config.toml"
        settings = tomllib.loads(source.read_text())
        self.settings = settings
        mode = settings["env"]
        self.assertEqual(mode, "exec")
        config.write_text(f'env="{mode}"\n' + """
[providers.plain]
type="plain"
[secrets]
MY_CLI_LLM_PROXY_API_KEY = {provider="plain", env="exec", value="sample-llm"}
MISE_GITHUB_TOKEN = {provider="plain", env="exec", value="sample-mise"}
[profiles.agent.secrets]
GITHUB_TOKEN = {provider="plain", env="exec", value="sample-git"}
TOKSCALE_API_TOKEN = {provider="plain", env="exec", value="sample-usage"}
""")
        (self.project / "fnox.toml").write_text("""
[secrets]
MY_CLI_LLM_PROXY_API_KEY = {provider="plain", value="project-llm"}
EXPLICIT_PROJECT = {provider="plain", value="project", env=true}
""")

    def fake(self, name, script):
        path = self.bin / name
        path.write_text("#!/bin/sh\nset -eu\n" + script)
        path.chmod(0o755)

    def call(self, *args, stdin=None, **env):
        result = subprocess.run(args, env=self.env | env, cwd=self.project, text=True, input=stdin,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_owner_commands_select_their_key_and_keep_project_activation(self):
        self.fake("aicommit2", """
test "$MY_CLI_LLM_PROXY_API_KEY" = sample-llm
test -z "${GITHUB_TOKEN-}${MISE_GITHUB_TOKEN-}"
echo commit
""")
        self.fake("curl", """
test "$MY_CLI_LLM_PROXY_API_KEY" = sample-llm
test -z "${GITHUB_TOKEN-}${MISE_GITHUB_TOKEN-}"
case "$*" in *sample-llm*) exit 1;; esac
echo '["model"]'
""")
        output = self.call("zsh", "-ic", """
_fnox_hook
[[ $EXPLICIT_PROJECT = project && -z $MY_CLI_LLM_PROXY_API_KEY$MISE_GITHUB_TOKEN$GITHUB_TOKEN ]] || exit 1
ag && cli_llm_proxy_models && [[ -z $MY_CLI_LLM_PROXY_API_KEY ]] && echo clean
""", FNOX_PROFILE="agent", MY_CLI_LLM_PROXY_URL="https://example.invalid")
        self.assertEqual(output.split(), ["commit", "[", '"model"', "]", "clean"])

    def test_project_cannot_turn_on_personal_secrets(self):
        # Project-wide env=true overrides the global default, but cannot override
        # the injection mode on an individual credential.
        for group in (self.settings["secrets"], self.settings["profiles"]["agent"]["secrets"]):
            for name, entry in group.items():
                if "provider" in entry:
                    self.assertEqual(entry.get("env"), "exec", name)
        (self.project / "fnox.toml").write_text('env=true\n[secrets]\nPROJECT={default="project"}\n')
        output = self.call("zsh", "-ic", """
_fnox_hook
[[ $PROJECT = project ]] && echo project
[[ -z $MISE_GITHUB_TOKEN$GITHUB_TOKEN$MY_CLI_LLM_PROXY_API_KEY$TOKSCALE_API_TOKEN ]] && echo clean
""", FNOX_PROFILE="agent")
        self.assertEqual(output.splitlines(), ["project", "clean"])

    @unittest.skipUnless(sys.platform == "linux", "the container uses GitHub HTTPS")
    def test_gh_and_git_helper_use_the_same_identity(self):
        self.fake("gh", """
test -z "${MY_CLI_LLM_PROXY_API_KEY-}${MISE_GITHUB_TOKEN-}"
if [ "$*" = "auth git-credential get" ]; then
  cat >/dev/null
  echo username=fixture
  echo "password=$GITHUB_TOKEN"
else
  echo "$GITHUB_TOKEN"
fi
""")
        for env, expected in (({}, "sample-git"), ({"AGENT_SESSION": "1", "GITHUB_TOKEN": "fnox_proxy_sample"},
                                                   "fnox_proxy_sample")):
            self.assertEqual(self.call("zsh", "-ic", "gh api", **env), expected)
            result = self.call("git", "credential", "fill", stdin="protocol=https\nhost=github.com\n\n", **env)
            self.assertIn(f"password={expected}", result.splitlines())

    def test_mise_uses_personal_token_only_for_github(self):
        config = tomllib.loads((self.home / ".config/mise/config.toml").read_text())
        command = config["settings"]["github"]["credential_command"]
        self.assertEqual(self.call("sh", "-c", command, MISE_CREDENTIAL_HOST="github.com"), "sample-mise")
        refused = subprocess.run(["sh", "-c", command], cwd=self.home, capture_output=True, timeout=5,
                                 env=self.env | {"MISE_CREDENTIAL_HOST": "other.invalid"})
        self.assertNotEqual(refused.returncode, 0)
        self.assertFalse(refused.stdout)

    @unittest.skipUnless(sys.platform == "linux", "Linux usage daemon")
    def test_tokscale_only_receives_its_own_token(self):
        self.fake("tokscale", """
test "$TOKSCALE_API_TOKEN" = sample-usage
test -z "${GITHUB_TOKEN-}${MY_CLI_LLM_PROXY_API_KEY-}${MISE_GITHUB_TOKEN-}"
echo "$1"
""")
        config = tomllib.loads((self.home / ".config/mise/config.linux.toml").read_text())
        run = config["daemons"]["tokscale-submit"]["run"].replace("{{ env.HOME }}", str(self.home))
        self.assertEqual(self.call("sh", "-c", run), "submit")


if __name__ == "__main__":
    unittest.main()
