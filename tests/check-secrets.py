"""Check without a decryption key that each secret of these fnox files is encrypted with age for the recipients of its
provider and for nobody else. Exits with 1 and names the secrets that are not."""

import base64
import binascii
import hashlib
import sys
import tomllib
from pathlib import Path

HEADER = b"age-encryption.org/v1"


def fingerprint(recipient):
    """The kind of an SSH key and its tag in an age header: the start of the hash of the key."""
    kind, key = recipient.split()[:2]
    return kind, base64.b64encode(hashlib.sha256(base64.b64decode(key)).digest()[:4]).decode().rstrip("=")


def recipients(value):
    """Whom an age file is encrypted for, by its header."""
    try:
        lines = base64.b64decode(value, validate=True).split(b"\n")
    except (binascii.Error, ValueError):
        return None
    end = next((number for number, line in enumerate(lines) if line.startswith(b"--- ")), None)
    if lines[0] != HEADER or end is None or not b"\n".join(lines[end + 1:]):
        return None
    stanzas = [line.decode(errors="replace").split() for line in lines[1:end] if line.startswith(b"-> ")]
    # age adds a stanza of noise, which opens nothing.
    return sorted(tuple(stanza[1:3]) for stanza in stanzas if not stanza[1].endswith("-grease"))


def problem(secret, providers, default):
    if "value" not in secret:
        return None if "default" in secret else "has neither an encrypted value nor a public default"
    provider = providers.get(secret.get("provider", default))
    if not provider or provider.get("type") != "age":
        return "names no age provider"
    found = recipients(secret["value"])
    if found is None:
        return "is not encrypted: `value` has to be a base64 age file"
    if found != sorted(fingerprint(recipient) for recipient in provider["recipients"]):
        return "is encrypted for other recipients than its provider lists"
    return None


def main():
    failed = False
    for file in sys.argv[1:]:
        config = tomllib.loads(Path(file).read_text())
        tables = {("secrets", "fnox set"): config.get("secrets", {})}
        for name, profile in config.get("profiles", {}).items():
            tables[f"profiles.{name}.secrets", f"fnox -P {name} set"] = profile.get("secrets", {})
        for (table, command), secrets in tables.items():
            for name, secret in secrets.items():
                if reason := problem(secret, config.get("providers", {}), config.get("default_provider")):
                    failed = True
                    print(f"{file}: {table}.{name} {reason}. Set it again: {command} {name}", file=sys.stderr)
    return failed


if __name__ == "__main__":
    sys.exit(main())
