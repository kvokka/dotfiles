"""Renovate reads every file with tools and waits as long for a release as mise does."""

import json
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RENOVATE = json.loads((ROOT / "renovate.json").read_text())
CONFIGS = {str(path.relative_to(ROOT)): tomllib.loads(path.read_text())
           for path in (ROOT / "home/dot-config/mise").rglob("*.toml") if path.name != "miserc.toml"}  # a template


class Renovate(unittest.TestCase):
    def test_every_file_with_tools_is_read(self):
        pattern, = RENOVATE["mise"]["managerFilePatterns"]
        files = [name for name, config in CONFIGS.items() if config.get("tools")]
        self.assertIn("home/dot-config/mise/conf.d/hooks.toml", files)
        for name in files:
            self.assertRegex(name, pattern.removeprefix("/").removesuffix("/"))

    def test_the_age_of_a_release_is_the_one_of_mise(self):
        settings = CONFIGS["home/dot-config/mise/config.toml"]["settings"]
        self.assertEqual(re.sub(r" days?$", "d", RENOVATE["minimumReleaseAge"]), settings["minimum_release_age"])
        exempt, = [rule["matchDepNames"] for rule in RENOVATE["packageRules"] if "minimumReleaseAge" in rule]
        self.assertEqual(sorted(exempt), sorted(settings["minimum_release_age_excludes"]))


if __name__ == "__main__":
    from runner import main
    main()
