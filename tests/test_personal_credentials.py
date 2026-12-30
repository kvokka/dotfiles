"""Check private zsh, Git helpers and service credentials without a login."""

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from dotfiles import Dotfiles, REPOSITORY, run_isolated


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
source ~/.config/zshrc.d/510-agents.zsh
source ~/.config/zshrc.d/800-secrets.zsh
""")
        config = self.home / ".config/fnox/config.toml"
        config.parent.mkdir(exist_ok=True)
        # Use the injection settings alone. All credentials below are synthetic.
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
[profiles.agent.secrets]
GITHUB_TOKEN = {provider="plain", value="project-git"}
EXPLICIT_PROJECT = {provider="plain", value="project", env=true}
""")

    def test_agent_hub_access_is_limited_to_runner_bootstrap(self):
        routes = [r for r in self.settings["proxy"]["rules"] if r["secret"] == "HF_TOKEN"]
        spaces = [f"/api/spaces/Oleg4803/umum-runner-{i}" for i in range(1, 5)]
        publishers = [f"{path}/settings/trusted-publishers" for path in spaces]
        self.assertEqual(routes, [
            {"secret": "HF_TOKEN", "domain": "huggingface.co", "methods": ["GET"],
             "paths": ["/api/whoami-v2", *spaces, *publishers]},
            {"secret": "HF_TOKEN", "domain": "huggingface.co", "methods": ["POST"],
             "paths": ["/api/repos/create", *publishers]},
        ])

    def fake(self, name, script):
        path = self.bin / name
        path.write_text("#!/bin/sh\nset -eu\n" + script)
        path.chmod(0o755)

    def call(self, *args, stdin=None, **env):
        result = run_isolated(args, env=self.env | env, cwd=self.project, input=stdin, timeout=5)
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

    def test_agent_keeps_the_model_placeholder_across_projects(self):
        self.fake("aicommit2", 'test "$MY_CLI_LLM_PROXY_API_KEY" = fnox_proxy_sample')
        self.fake("curl", 'test "$MY_CLI_LLM_PROXY_API_KEY" = fnox_proxy_sample && echo "[]"')
        (self.project / "fnox.toml").write_text('[secrets]\nMY_CLI_LLM_PROXY_API_KEY={default="project",env=true}\n')
        output = self.call("zsh", "-ic", 'cd ~ && cd - >/dev/null && ag && cli_llm_proxy_models',
                           AGENT_CONTEXT="session", MY_CLI_LLM_PROXY_API_KEY="fnox_proxy_sample")
        self.assertEqual(output, "[]")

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

    def test_new_personal_keys_stay_private_after_rotation(self):
        (self.project / "fnox.toml").write_text('env=true\n')
        for profile in ("default", "agent"):
            key = f"NEW_{profile.upper()}"
            add = ("fnox", "-P", profile, "set", "--global", key, "--provider", "plain")
            self.call(*add, "--env", "exec", stdin="first")
            self.call(*add, stdin="second")
            self.assertEqual(self.call("zsh", "-ic", f'_fnox_hook; [[ -z "${key}" ]] && echo clean',
                                       FNOX_PROFILE=profile), "clean")
            self.assertEqual(self.call("fnox", "-P", profile, "exec", "--only", key, "--", "printenv", key), "second")

    @unittest.skipUnless(sys.platform == "linux", "the container uses GitHub HTTPS")
    def test_gh_and_git_helper_use_the_same_identity(self):
        self.assertEqual(self.call("git", "ls-remote", "--get-url", "git@github.com:o/sample.git"),
                         "https://github.com/o/sample.git")
        self.fake("gh", 'test -z "${MY_CLI_LLM_PROXY_API_KEY-}${MISE_GITHUB_TOKEN-}"\n'
                        f'exec "{shutil.which("gh")}" "$@"')
        for context in (None, "session", "server"):
            expected = "fnox_proxy_sample" if context else "sample-git"
            env = {"AGENT_CONTEXT": context, "GITHUB_TOKEN": expected} if context else {}
            for host in ("github.com", "gist.github.com"):
                request = f"protocol=https\nhost={host}\n\n"
                for command in (("zsh", "-ic", "gh auth git-credential get"), ("git", "credential", "fill")):
                    result = self.call(*command, stdin=request, **env)
                    self.assertIn(f"password={expected}", result.splitlines())

    def test_mise_uses_personal_token_only_for_github(self):
        command = ("mise", "token", "github", "--raw")
        self.assertEqual(self.call(*command), "sample-mise")
        self.assertEqual(self.call(*command, MISE_GITHUB_TOKEN="fnox_proxy_sample"), "fnox_proxy_sample")
        refused = subprocess.run([*command, "other.invalid"], cwd=self.project, env=self.env,
                                 capture_output=True, timeout=5)
        self.assertEqual((refused.returncode, refused.stdout), (1, b""))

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
    from runner import main
    main()
