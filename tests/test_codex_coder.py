"""Render the coder profile against Codex's saved trust, without applying dotfiles."""

import os
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path


class CoderProfile(unittest.TestCase):
    def test_hook_declaration_and_saved_trust(self):
        template = (
            Path(__file__).resolve().parents[1]
            / "homedir/dot_t3/codex-coder/modify_private_config.toml"
        )
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            project = home / "o/sample"
            project.mkdir(parents=True)
            config = home / "chezmoi.toml"
            config.write_text(
                '[data.my_cli_llm_proxy]\nurl = "https://example.invalid/v1"\n'
            )

            def render(previous):
                return subprocess.check_output(
                    [
                        "chezmoi",
                        "-S",
                        project,
                        "-c",
                        config,
                        "execute-template",
                        "--with-stdin",
                        "-f",
                        template,
                    ],
                    cwd=project,
                    env={"HOME": str(home), "PATH": os.environ["PATH"]},
                    text=True,
                    input=previous,
                )

            # A plugin can sort after the pinned hook and inherit its command in a malformed render.
            plugin_hash = "sha256:" + "a" * 64
            previous = f"""
[projects."{project}"]
trust_level = "untrusted"
[hooks.state."z:pre_tool_use:0:0"]
trusted_hash = "{plugin_hash}"
enabled = false
type = "command"
command = "exit 2"
"""
            first = render(previous)
            self.assertEqual(render(first), first)
            profile = tomllib.loads(first)
            self.assertEqual(
                profile["projects"][str(project)], {"trust_level": "untrusted"}
            )
            hooks = profile["hooks"]
            (group,) = hooks["PreToolUse"]
            self.assertEqual(group["matcher"], "mcp__t3_code__t3_mcp_server_update")
            (handler,) = group["hooks"]
            self.assertEqual(handler["type"], "command")
            self.assertIn("exit 2", handler["command"])
            self.assertEqual(
                hooks["state"]["z:pre_tool_use:0:0"],
                {"trusted_hash": plugin_hash, "enabled": False},
            )
            key = f"{home}/.t3/codex-coder/config.toml:pre_tool_use:0:0"
            self.assertEqual(
                hooks["state"][key],
                {
                    "trusted_hash": "sha256:db9f272aeedf7c446fe836e5ceab23f2dc61efffbaaee6146dfdb04f50abf622"
                },
            )


if __name__ == "__main__":
    unittest.main()
