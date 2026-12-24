"""Run identity.mjs with the real fnox and chezmoi on a home of its own, a made-up identity and a throwaway key."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "homedir/dot_t3/identity.mjs"
FNOX = ROOT / "homedir/dot_config/fnox/config.toml"
ID = "00000000-0000-4000-8000-000000000001"
LINK = {
    "cloud-link-ed25519-key-pair": '{"privateKey":"line one\\nline two","publicKey":"p"}',
    "cloud-relay-url": "https://relay.invalid",
    "cloud-relay-issuer": "https://relay.invalid",
    "cloud-relay-environment-credential": "made-up-credential",
    "cloud-mint-ed25519-public-key": "-----BEGIN PUBLIC KEY-----\nx\n-----END PUBLIC KEY-----\n",
    "cloud-endpoint-runtime-config": '{"providerKind":"cloudflare_tunnel","connectorToken":"c"}',
    "cloud-linked-user-id": "user_made_up",
}


class Identity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.key = self.home / "key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.key], check=True, timeout=10)
        recipient = " ".join(self.key.with_suffix(".pub").read_text().split()[:2])
        # The entry as this repository declares it, without a value it may hold by now.
        entry = next(line for line in FNOX.read_text().splitlines() if line.startswith("T3_ENVIRONMENT = "))
        entry = entry.split(', value = "')[0].removesuffix(" }") + " }"
        self.source = self.home / "source/dot_config/fnox/config.toml"
        self.source.parent.mkdir(parents=True)
        self.source.write_text(
            'default_provider = "age_agent"\nif_missing = "ignore"\nenv = true\n[providers]\n'
            f'age_agent = {{ type = "age", recipients = ["{recipient}"] }}\n[secrets]\n[profiles.agent.secrets]\n{entry}\n'
        )
        chezmoi = self.home / ".config/chezmoi/chezmoi.toml"
        chezmoi.parent.mkdir(parents=True)
        chezmoi.write_text(f'sourceDir = "{self.home}/source"\n')
        self.userdata = self.home / ".t3/userdata"
        self.apply()

    def env(self):
        return {"HOME": str(self.home), "PATH": os.environ["PATH"], "FNOX_PROFILE": "agent", "FNOX_AGE_KEY_FILE": str(self.key)}

    def run_script(self, command):
        return subprocess.run(["node", SCRIPT, command], cwd=self.home, env=self.env(), capture_output=True, text=True, timeout=20)

    def apply(self):
        target = self.home / ".config/fnox/config.toml"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.source.read_text())

    def linked(self):
        (self.userdata / "secrets").mkdir(parents=True)
        (self.userdata / "environment-id").write_text(f"{ID}\n")
        for name, value in {**LINK, "cloud-cli-desired-link": "managed"}.items():
            (self.userdata / f"secrets/{name}.bin").write_text(value)

    def saved(self):
        self.linked()
        ended = self.run_script("save")
        self.assertEqual(ended.returncode, 0, ended.stderr)
        self.apply()
        self.userdata.rename(self.home / "old-volume")
        return ended

    def test_new_volume_gets_the_saved_identity(self):
        said = self.saved()
        self.assertFalse((self.home / "old-volume/secrets/cloud-cli-desired-link.bin").exists())
        ended = self.run_script("restore")
        self.assertEqual(ended.returncode, 0, ended.stderr)
        self.assertEqual((self.userdata / "environment-id").read_text(), f"{ID}\n")
        files = sorted((self.userdata / "secrets").iterdir())
        self.assertEqual({f.stem: f.read_text() for f in files}, LINK)
        self.assertEqual({f.stat().st_mode & 0o777 for f in files}, {0o600})
        for text in (said.stdout, said.stderr, ended.stdout, ended.stderr, self.source.read_text()):
            self.assertNotIn(LINK["cloud-relay-environment-credential"], text)

    def test_agents_do_not_get_the_identity(self):
        self.saved()
        shown = subprocess.run(["fnox", "exec", "--", "env"], cwd=self.home, env=self.env(), capture_output=True, text=True, timeout=20)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertNotIn("T3_ENVIRONMENT", shown.stdout)

    def test_a_t3_with_an_identity_keeps_it(self):
        self.saved()
        self.userdata.mkdir()
        (self.userdata / "environment-id").write_text("another\n")
        self.assertEqual(self.run_script("restore").returncode, 0)
        self.assertEqual([f.name for f in self.userdata.iterdir()], ["environment-id"])
        self.assertEqual((self.userdata / "environment-id").read_text(), "another\n")

    def test_nothing_saved_is_a_new_environment(self):
        ended = self.run_script("restore")
        self.assertEqual(ended.returncode, 0, ended.stderr)
        self.assertIn("new environment", ended.stderr)
        self.assertFalse(self.userdata.exists())

    def test_a_failure_leaves_no_identity(self):
        self.saved()
        self.key.unlink()
        self.assertNotEqual(self.run_script("restore").returncode, 0)
        self.assertFalse(self.userdata.exists())

    def test_a_broken_secret_is_refused_without_its_value(self):
        broken = json.dumps({"environmentId": ID, "link": {**LINK, "cloud-relay-url": ""}})
        subprocess.run(
            ["fnox", "set", "T3_ENVIRONMENT", "--global"], cwd=self.home, env=self.env(), input=broken, text=True, check=True, capture_output=True, timeout=20
        )
        ended = self.run_script("restore")
        self.assertNotEqual(ended.returncode, 0)
        self.assertNotIn("made-up-credential", ended.stdout + ended.stderr)
        self.assertFalse(self.userdata.exists())

    def test_an_unlinked_t3_is_not_saved(self):
        self.linked()
        (self.userdata / "secrets/cloud-linked-user-id.bin").unlink()
        before = self.source.read_text()
        self.assertNotEqual(self.run_script("save").returncode, 0)
        self.assertEqual(self.source.read_text(), before)
        self.assertTrue((self.userdata / "secrets/cloud-cli-desired-link.bin").exists())


if __name__ == "__main__":
    unittest.main()
