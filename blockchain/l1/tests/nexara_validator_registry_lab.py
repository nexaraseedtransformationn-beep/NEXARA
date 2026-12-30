"""
NEXARA Persistent Validator Registry Lab v1.2
Encrypted private keys, persistent public registry,
signed votes and restart verification.

Educational simulation only.
Not production key management or consensus.
"""

import argparse
import base64
import hashlib
import json
import os
import getpass

from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey
)

BASE = Path("blockchain/l1/tests/validator_registry_v12")
KEY_DIR = Path.home() / ".nexara" / "validator_registry_v12" / "private_keys"
REGISTRY_FILE = BASE / "registry.json"
VOTES_FILE = BASE / "votes.json"

VALIDATOR_IDS = ["V1", "V2", "V3", "V4"]


def canonical(data):
    return json.dumps(
        data, sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def fingerprint(public_pem):
    return hashlib.sha256(public_pem).hexdigest()


def save_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True),
        encoding="utf-8"
    )


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def init_lab():
    if REGISTRY_FILE.exists():
        raise SystemExit(
            "Registry already exists. Refusing to overwrite."
        )

    password = getpass.getpass("Create lab key password: ")
    confirm = getpass.getpass("Confirm password: ")

    if len(password) < 12 or password != confirm:
        raise SystemExit("Password mismatch or too short (minimum 12).")

    KEY_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(BASE, 0o700)
    os.chmod(KEY_DIR, 0o700)

    registry = {}
    votes = []

    for validator_id in VALIDATOR_IDS:
        private_key = Ed25519PrivateKey.generate()
        public_pem = private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo
        )

        private_pem = private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(
                password.encode("utf-8")
            )
        )

        key_path = KEY_DIR / f"{validator_id}.pem"
        key_path.write_bytes(private_pem)
        os.chmod(key_path, 0o600)

        registry[validator_id] = {
            "public_key_pem": public_pem.decode("ascii"),
            "fingerprint_sha256": fingerprint(public_pem)
        }

        vote = {
            "validator": validator_id,
            "network": "NEXARA-LAB",
            "height": 1,
            "round": 1,
            "block_hash": "NEXARA-V12-BLOCK-001",
            "decision": "APPROVE"
        }

        signature = private_key.sign(canonical(vote))

        votes.append({
            "vote": vote,
            "signature": base64.b64encode(
                signature
            ).decode("ascii")
        })

        print(f"{validator_id}: ENCRYPTED KEY CREATED")

    save_json(REGISTRY_FILE, registry)
    save_json(VOTES_FILE, votes)

    os.chmod(REGISTRY_FILE, 0o600)
    os.chmod(VOTES_FILE, 0o600)

    print("\nREGISTRY CREATED")
    print("Encrypted private keys: 4")
    print("Public registry entries: 4")
    print("Signed votes saved: 4")
    print("Run --verify in a separate process.")


def verify_lab():
    if not REGISTRY_FILE.exists() or not VOTES_FILE.exists():
        raise SystemExit("Registry or votes missing. Run --init first.")

    password = getpass.getpass("Lab key password: ")

    registry = load_json(REGISTRY_FILE)
    votes = load_json(VOTES_FILE)

    print("\n=== TEST 1: PERSISTENT KEY RELOAD ===")

    loaded_public_keys = {}

    for validator_id in VALIDATOR_IDS:
        key_path = KEY_DIR / f"{validator_id}.pem"

        try:
            private_key = serialization.load_pem_private_key(
                key_path.read_bytes(),
                password=password.encode("utf-8")
            )
        except Exception:
            raise SystemExit(
                f"{validator_id}: PRIVATE KEY LOAD FAILED"
            )

        public_pem = private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo
        )

        loaded_public_keys[validator_id] = (
            private_key.public_key()
        )

        expected = registry[validator_id]["fingerprint_sha256"]
        actual = fingerprint(public_pem)

        if actual != expected:
            raise SystemExit(
                f"{validator_id}: KEY IDENTITY MISMATCH"
            )

        print(f"{validator_id}: KEY RELOADED AND MATCHED")

    print("\n=== TEST 2: REGISTRY FINGERPRINT ===")

    registry_valid = True

    for validator_id, entry in registry.items():
        public_pem = entry["public_key_pem"].encode("ascii")

        if fingerprint(public_pem) != entry["fingerprint_sha256"]:
            registry_valid = False

    print(
        "Registry fingerprints:",
        "PASS" if registry_valid else "FAIL"
    )

    if not registry_valid:
        raise SystemExit("Registry integrity check failed.")

    print("\n=== TEST 3: PERSISTED SIGNED VOTES ===")

    accepted = set()

    for item in votes:
        vote = item["vote"]
        validator_id = vote["validator"]

        if validator_id not in registry:
            raise SystemExit("UNKNOWN VALIDATOR")

        public_pem = registry[validator_id][
            "public_key_pem"
        ].encode("ascii")

        public_key = serialization.load_pem_public_key(
            public_pem
        )

        signature = base64.b64decode(item["signature"])

        public_key.verify(signature, canonical(vote))

        if validator_id in accepted:
            raise SystemExit("DUPLICATE VALIDATOR VOTE")

        accepted.add(validator_id)
        print(f"{validator_id}: SIGNATURE VALID")

    print(f"Accepted votes: {len(accepted)}/4")

    print("\n=== TEST 4: IDENTITY SUBSTITUTION ===")

    first_vote = votes[0]
    original_id = first_vote["vote"]["validator"]
    substituted_key = loaded_public_keys["V2"]

    try:
        substituted_key.verify(
            base64.b64decode(first_vote["signature"]),
            canonical(first_vote["vote"])
        )
        substitution_rejected = False
    except InvalidSignature:
        substitution_rejected = True

    print(
        "Substituted validator key:",
        "REJECTED" if substitution_rejected else "ACCEPTED"
    )

    if not substitution_rejected:
        raise SystemExit("Identity substitution test failed.")

    print("\n=== TEST 5: WRONG PASSWORD ===")

    try:
        serialization.load_pem_private_key(
            (KEY_DIR / "V1.pem").read_bytes(),
            password=b"definitely-wrong-password"
        )
        wrong_password_rejected = False
    except (ValueError, TypeError):
        wrong_password_rejected = True

    print(
        "Wrong password:",
        "REJECTED" if wrong_password_rejected else "ACCEPTED"
    )

    if not wrong_password_rejected:
        raise SystemExit("Wrong password test failed.")

    print("\n======================================")
    print(" ALL REGISTRY TESTS PASSED")
    print(" PERSISTENT IDENTITY VERIFIED")
    print("======================================")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--init", action="store_true",
        help="Create persistent validator identities"
    )
    parser.add_argument(
        "--verify", action="store_true",
        help="Reload and verify persistent identities"
    )
    args = parser.parse_args()

    if args.init == args.verify:
        parser.error("Choose exactly one: --init or --verify")

    if args.init:
        init_lab()
    else:
        verify_lab()
