"""Run identity.mjs with the real fnox on a home of its own, a made-up identity and a throwaway key."""

import json
import os
import re
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "home/dot-t3/identity.mjs"
SECRET = re.sub(r"^(?=\d)", "_", re.sub(r"[^A-Z0-9]", "_", socket.gethostname().upper()))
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
        self.source = self.home / ".dotfiles/home/dot-config/fnox/config.toml"
        self.source.parent.mkdir(parents=True)
        self.source.write_text(
            'default_provider = "age_agent"\nif_missing = "ignore"\nenv = "exec"\n[providers]\n'
            f'age_agent = {{ type = "age", recipients = ["{recipient}"] }}\n[secrets]\n'
            '[profiles.agent.secrets]\nOF_AN_AGENT = { default = "x" }\n'
        )
        self.userdata = self.home / ".t3/userdata"
        self.apply()

    def run_tool(self, *command, **options):
        env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "FNOX_PROFILE": "agent", "FNOX_AGE_KEY_FILE": str(self.key)}
        return subprocess.run(command, cwd=self.home, env=env, capture_output=True, text=True, timeout=20, **options)

    def run_script(self, command):
        return self.run_tool("bun", SCRIPT, command)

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

    def assert_new_environment(self):
        ended = self.run_script("restore")
        self.assertIn("T3 starts as a new environment", ended.stderr)
        self.assertFalse(self.userdata.exists())
        self.assertNotIn(LINK["cloud-relay-environment-credential"], ended.stdout + ended.stderr)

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
        shown = self.run_tool("fnox", "exec", "--", "env").stdout
        self.assertIn("OF_AN_AGENT=", shown)
        self.assertNotIn(f"{SECRET}=", shown)
        # Even a project with shell activation enabled must not export T3 Connect.
        (self.home / "fnox.toml").write_text("env = true\n")
        exposed = self.run_tool("fnox", "-P", "t3", "hook-env", "-s", "zsh")
        self.assertEqual(exposed.returncode, 0, exposed.stderr)
        self.assertNotIn(SECRET, exposed.stdout)

    def test_a_t3_linked_by_hand_is_left_alone(self):
        self.saved()
        (self.userdata / "secrets").mkdir(parents=True)
        by_hand = {"environment-id": "another\n", "secrets/cloud-relay-environment-credential.bin": "by hand"}
        for name, value in by_hand.items():
            (self.userdata / name).write_text(value)
        ended = self.run_script("restore")
        self.assertEqual((ended.returncode, ended.stderr), (0, ""))
        found = {str(f.relative_to(self.userdata)): f.read_text() for f in self.userdata.rglob("*") if f.is_file()}
        self.assertEqual(found, by_hand)

    def test_an_environment_without_a_saved_identity_is_new(self):
        self.assert_new_environment()

    def test_another_environment_does_not_get_this_identity(self):
        self.saved()
        target = self.home / ".config/fnox/config.toml"
        target.write_text(target.read_text().replace(SECRET, "ANOTHER_NAME"))
        self.assert_new_environment()

    def test_without_the_key_the_environment_is_new(self):
        self.saved()
        self.key.write_text("")
        self.assert_new_environment()
        self.key.unlink()
        self.assert_new_environment()

    def test_a_broken_secret_is_refused_without_its_value(self):
        broken = json.dumps({"environmentId": ID, "link": {**LINK, "cloud-relay-url": ""}})
        stored = self.run_tool("fnox", "set", SECRET, "--global", "--profile", "t3", input=broken)
        self.assertEqual(stored.returncode, 0, stored.stderr)
        self.assert_new_environment()

    def test_a_failed_save_leaves_t3_as_it_was(self):
        self.linked()
        self.source.write_text("broken = [\n")
        self.assertNotEqual(self.run_script("save").returncode, 0)
        self.assertTrue((self.userdata / "secrets/cloud-cli-desired-link.bin").exists())

    def test_an_unlinked_t3_is_not_saved(self):
        self.linked()
        (self.userdata / "secrets/cloud-linked-user-id.bin").unlink()
        before = self.source.read_text()
        self.assertNotEqual(self.run_script("save").returncode, 0)
        self.assertEqual(self.source.read_text(), before)
        self.assertTrue((self.userdata / "secrets/cloud-cli-desired-link.bin").exists())


if __name__ == "__main__":
    from runner import main
    main()
