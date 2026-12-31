"""Give check-secrets.py secrets that are encrypted, and ones that only look so."""

import base64
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).with_name("check-secrets.py")


def key(kind, seed):
    return f"{kind} {base64.b64encode(kind.encode() + seed).decode()} sample@example.invalid"


ONE, TWO, OTHER = key("ssh-ed25519", b"1"), key("ssh-rsa", b"2"), key("ssh-ed25519", b"3")


class Secrets(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(CHECK.parent))
        self.addCleanup(sys.path.remove, str(CHECK.parent))
        self.fingerprint = __import__("check-secrets").fingerprint

    def encrypted(self, *keys, body=b"sample"):
        """A file with the header age writes. Nothing here opens it, so the rest is filler."""
        stanzas = [f"-> {kind} {tag} c2FtcGxl\nc2FtcGxl" for kind, tag in map(self.fingerprint, keys)]
        header = "\n".join(["age-encryption.org/v1", *stanzas, "-> x-grease a\nc2FtcGxl", "--- c2FtcGxl", ""])
        return base64.b64encode(header.encode() + body).decode()

    def check(self, secret, profile=""):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "config.toml")
            file.write_text(f'default_provider = "both"\n[providers]\none = {{ type = "age", recipients = ["{ONE}"] }}\n'
                            f'both = {{ type = "age", recipients = ["{ONE}", "{TWO}"] }}\nplain = {{ type = "plain" }}\n'
                            f"[{profile}secrets]\nSAMPLE = {{ {secret} }}\n")
            result = subprocess.run([sys.executable, "-B", CHECK, file], capture_output=True, text=True)
        self.assertNotIn("Traceback", result.stderr)
        return result.returncode, result.stderr

    def test_encrypted_secrets_and_public_defaults_pass(self):
        for secret in (f'value = "{self.encrypted(TWO, ONE)}"', f'provider = "one", value = "{self.encrypted(ONE)}"',
                       'default = "https://example.invalid"'):
            with self.subTest(secret):
                self.assertEqual(self.check(secret), (0, ""))

    def test_the_rest_is_refused_without_its_value(self):
        plain = base64.b64encode(b"synthetic-secret").decode()
        for reason, secret in (
            ("is not encrypted", 'value = "synthetic-secret"'),
            ("is not encrypted", f'value = "{plain}"'),
            ("is not encrypted", f'value = "{self.encrypted(ONE, TWO, body=b"")}"'),
            ("other recipients", f'value = "{self.encrypted(ONE)}"'),
            ("other recipients", f'provider = "one", value = "{self.encrypted(ONE, OTHER)}"'),
            ("other recipients", f'provider = "one", value = "{self.encrypted(OTHER)}"'),
            ("no age provider", f'provider = "plain", value = "{plain}"'),
            ("no age provider", f'provider = "absent", value = "{self.encrypted(ONE)}"'),
            ("neither", 'description = "sample"'),
        ):
            for profile in ("", "profiles.agent."):
                with self.subTest(reason, secret=secret, profile=profile):
                    code, errors = self.check(secret, profile)
                    self.assertEqual(code, 1)
                    self.assertIn(f"{profile}secrets.SAMPLE", errors)
                    self.assertIn(reason, errors)
                    self.assertNotIn("synthetic-secret", errors)
                    self.assertNotIn(plain, errors)


if __name__ == "__main__":
    from runner import main
    main()
