"""
NEXARA Trusted Registry Anchor v1.3
Detects registry modifications using a separately stored SHA-256 anchor.

Educational security lab only.
The local anchor is not protected against an attacker
who can modify both the registry and the anchor.
"""

import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

REGISTRY = Path(
    "blockchain/l1/tests/validator_registry_v12/registry.json"
)

ANCHOR = (
    Path.home()
    / ".nexara"
    / "trusted_registry_anchor_v13.json"
)


def canonical(data):
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_registry():
    if not REGISTRY.exists():
        raise SystemExit("Registry file not found.")

    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def registry_fingerprint(registry):
    return sha256(canonical(registry))


def create_anchor():
    if ANCHOR.exists():
        raise SystemExit(
            "Anchor already exists. Refusing to overwrite."
        )

    registry = load_registry()
    fingerprint = registry_fingerprint(registry)

    anchor_data = {
        "format": "NEXARA-TRUSTED-REGISTRY-ANCHOR",
        "version": 1,
        "algorithm": "SHA-256",
        "network": "NEXARA-LAB",
        "registry_fingerprint": fingerprint,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    ANCHOR.parent.mkdir(parents=True, exist_ok=True)
    ANCHOR.write_text(
        json.dumps(anchor_data, indent=2, sort_keys=True),
        encoding="utf-8"
    )

    ANCHOR.chmod(0o600)

    print("TRUSTED ANCHOR CREATED")
    print("Registry SHA-256:")
    print(fingerprint)
    print()
    print("IMPORTANT: Record this fingerprint offline.")
    print("Do not rely only on the local anchor file.")


def verify_anchor():
    if not ANCHOR.exists():
        raise SystemExit("Anchor missing. Run --create first.")

    registry = load_registry()
    anchor = json.loads(ANCHOR.read_text(encoding="utf-8"))

    if anchor.get("format") != "NEXARA-TRUSTED-REGISTRY-ANCHOR":
        raise SystemExit("Invalid anchor format.")

    if anchor.get("algorithm") != "SHA-256":
        raise SystemExit("Unsupported anchor algorithm.")

    actual = registry_fingerprint(registry)
    expected = anchor.get("registry_fingerprint")

    print("Expected:", expected)
    print("Actual:  ", actual)

    if actual != expected:
        raise SystemExit("REGISTRY INTEGRITY: FAILED")

    print("REGISTRY INTEGRITY: VALID")


def test_tampering():
    registry = load_registry()
    anchor = json.loads(ANCHOR.read_text(encoding="utf-8"))

    original = registry_fingerprint(registry)

    tampered = json.loads(json.dumps(registry))
    first_id = sorted(tampered)[0]

    tampered[first_id]["public_key_pem"] += "ALTERED"

    modified = registry_fingerprint(tampered)

    detected = (
        modified != anchor["registry_fingerprint"]
        and original == anchor["registry_fingerprint"]
    )

    print("Original registry:", original)
    print("Modified registry:", modified)
    print(
        "Tampering detection:",
        "PASS" if detected else "FAIL"
    )

    if not detected:
        raise SystemExit("Tampering test failed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--create", action="store_true")
    group.add_argument("--verify", action="store_true")
    group.add_argument("--test-tamper", action="store_true")

    args = parser.parse_args()

    if args.create:
        create_anchor()
    elif args.verify:
        verify_anchor()
    else:
        test_tampering()
