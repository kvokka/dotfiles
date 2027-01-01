"""Deploy T3's settings and secrets with mise and fnox in an isolated home."""

import base64
import json
import tempfile
import unittest
from pathlib import Path

from dotfiles import Dotfiles


def encoded(value):
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


class T3Settings(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.dotfiles = Dotfiles(self.home)
        self.data = self.home / ".t3/userdata"
        self.secrets = self.data / "secrets"
        self.fnox = self.home / ".config/fnox/config.toml"
        self.fnox.parent.mkdir()
        self.fnox.write_text(
            '[providers]\nplain = { type = "plain" }\n[secrets]\n'
            'MY_CLI_LLM_PROXY_API_KEY = { default = "sample-api" }\n'
            'MY_CLI_PROXY_MANAGEMENT_PASSWORD = { default = "sample-management" }\n'
        )

    def apply(self):
        self.dotfiles.deploy(".t3/userdata")
        text = (self.data / "settings.json").read_text()
        self.assertNotIn("sample-api", text)
        self.assertNotIn("sample-management", text)
        return json.loads(text)

    def test_thread_groups_and_manual_sidebar_cleanup(self):
        self.data.mkdir(parents=True)
        (self.data / "settings.json").write_text(json.dumps({
            "threadGroupsEnabled": False, "sidebarAutoSettleAfterDays": 7,
            "sidebarAutoSettleOnMerge": True, "githubStarPromptDismissed": True,
        }))
        settings = self.apply()
        self.assertIs(settings["threadGroupsEnabled"], True)
        self.assertIsNone(settings["sidebarAutoSettleAfterDays"])
        self.assertIs(settings["sidebarAutoSettleOnMerge"], False)
        self.assertIs(settings["githubStarPromptDismissed"], True)

    def test_default_key_files_match_the_ids_in_settings(self):
        settings = self.apply()
        [(generator, entry)] = settings["textGenerators"].items()
        [(source, usage)] = settings["usageLimitSources"].items()
        self.assertEqual(entry["apiKey"], "••••••")
        self.assertEqual(usage["managementKey"], "••••••")
        self.assertEqual(
            {p.name: p.read_text() for p in self.secrets.iterdir()},
            {f"text-generator-{encoded(generator)}-{encoded('apiKey')}.bin": "sample-api",
             f"usage-limit-source-{encoded(source)}.bin": "sample-management"},
        )

    def test_renamed_settings_select_the_same_files_for_fnox_and_manual_keys(self):
        with (self.home / ".config/mise/config.local.toml").open("a") as config:
            config.write(
                't3_generator_id = "other"\nt3_generator_field = "token"\n'
                't3_usage_id = "aÿ?"\nt3_usage_field = "access"\n'
            )
        settings = self.apply()
        self.assertEqual(settings["textGenerators"]["other"]["token"], "••••••")
        self.assertEqual(settings["usageLimitSources"]["aÿ?"]["access"], "••••••")
        generator = self.secrets / f"text-generator-{encoded('other')}-{encoded('token')}.bin"
        usage = self.secrets / f"usage-limit-source-{encoded('aÿ?')}-{encoded('access')}.bin"
        files = list(self.secrets.iterdir())
        self.assertEqual({p: p.read_text() for p in files}, {generator: "sample-api", usage: "sample-management"})
        self.assertEqual({p.stat().st_mode & 0o777 for p in files}, {0o600})

        self.fnox.unlink()
        generator.write_text("entered in T3")
        settings = self.apply()
        self.assertEqual(settings["textGenerators"]["other"]["token"], "••••••")
        self.assertEqual(settings["usageLimitSources"]["aÿ?"]["access"], "••••••")
        self.assertEqual(generator.read_text(), "entered in T3")
        self.assertEqual(usage.read_text(), "sample-management")

    def test_without_keys_a_new_install_has_no_masks_or_files(self):
        self.fnox.unlink()
        settings = self.apply()
        self.assertNotIn("apiKey", next(iter(settings["textGenerators"].values())))
        self.assertNotIn("managementKey", next(iter(settings["usageLimitSources"].values())))
        self.assertEqual(list(self.secrets.iterdir()), [])


if __name__ == "__main__":
    from runner import main
    main()
