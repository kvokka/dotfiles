"""Renovate reads every file with tools, waits as long for a release as mise does and moves both pins of a tool at once."""

import json
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RENOVATE = json.loads((ROOT / "renovate.json").read_text())
CONFIGS = {str(path.relative_to(ROOT)): tomllib.loads(path.read_text())
           for path in (ROOT / "home/dot-config/mise").rglob("*.toml")}
CHECKS = tomllib.loads((ROOT / "mise.toml").read_text())["tools"]
HOOKS = "home/dot-config/mise/conf.d/hooks.toml"


def version(pin):
    return pin["version"] if isinstance(pin, dict) else pin


class Renovate(unittest.TestCase):
    def test_every_file_with_tools_is_read(self):
        pattern, = RENOVATE["mise"]["managerFilePatterns"]
        files = [name for name, config in CONFIGS.items() if config.get("tools")]
        self.assertIn(HOOKS, files)
        for name in files:
            self.assertRegex(name, pattern.removeprefix("/").removesuffix("/"))

    def test_the_age_of_a_release_is_the_one_of_mise(self):
        settings = CONFIGS["home/dot-config/mise/config.toml"]["settings"]
        self.assertEqual(re.sub(r" days?$", "d", RENOVATE["minimumReleaseAge"]), settings["minimum_release_age"])
        exempt, = [rule["matchDepNames"] for rule in RENOVATE["packageRules"] if "minimumReleaseAge" in rule]
        self.assertEqual(sorted(exempt), sorted(settings["minimum_release_age_excludes"]))

    def test_every_tool_of_a_machine_has_a_version(self):
        for name, config in CONFIGS.items():
            for tool, pin in config.get("tools", {}).items():
                self.assertRegex(version(pin), r"^(v?\d|rev:[0-9a-f]{40}$)", f"{tool} in {name}")

    def test_the_checks_run_the_versions_of_the_machine(self):
        deployed = {tool: version(pin) for config in CONFIGS.values() for tool, pin in config.get("tools", {}).items()}
        shared = CHECKS.keys() & deployed.keys()
        self.assertLessEqual(CONFIGS[HOOKS]["tools"].keys(), shared)
        self.assertEqual({tool: version(CHECKS[tool]) for tool in shared}, {tool: deployed[tool] for tool in shared})

    def test_one_pull_request_moves_both_pins_of_a_hook_tool(self):
        first, second = [rule for rule in RENOVATE["packageRules"] if rule.get("groupName") == "tools of the Git hooks"]
        self.assertEqual((first["matchFileNames"], second["matchFileNames"]), ([HOOKS], ["mise.toml"]))
        self.assertEqual(set(second["matchDepNames"]), {tool.split("[")[0] for tool in CONFIGS[HOOKS]["tools"]})


if __name__ == "__main__":
    from runner import main
    main()
