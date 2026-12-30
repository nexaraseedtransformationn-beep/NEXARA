import os
import json
import hashlib
import getpass
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROOT = Path.home() / ".nexara" / "owner_trust_v117"
PRIVATE_FILE = ROOT / "owner_private.pem"
PUBLIC_FILE = ROOT / "trusted_public.pem"

SOURCE = (
    Path.home() / "storage" / "downloads"
    / "NEXARA_GOVERNANCE_TRUST_ANCHOR_v114.json"
)

OUTPUT = (
    Path.home() / "storage" / "downloads"
    / "NEXARA_PUBLIC_TRUST_BUNDLE_v118.json"
)

TRUSTED_FINGERPRINT = (
    "a498ee548f35c609afb8cebc7692189abf1cb6b41b19743358256e06ae4ba862"
)


def canonical(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_checkpoint():
    record = json.loads(SOURCE.read_text(encoding="utf-8"))
    body = {k: v for k, v in record.items() if k != "record_sha256"}

    if record.get("record_sha256") != sha256(canonical(body)):
        raise SystemExit("SOURCE CHECKPOINT INVALID")

    return record


def create_bundle():
    password = getpass.getpass("Owner private key password: ")

    try:
        private = serialization.load_pem_private_key(
            PRIVATE_FILE.read_bytes(),
            password=password.encode()
        )
    except Exception:
        raise SystemExit("PRIVATE KEY LOAD FAILED")

    public_pem = PUBLIC_FILE.read_bytes()
    public = private.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo
    )

    if public != public_pem:
        raise SystemExit("PRIVATE/PUBLIC KEY MISMATCH")

    fingerprint = sha256(public_pem)

    if fingerprint != TRUSTED_FINGERPRINT:
        raise SystemExit("PUBLIC KEY FINGERPRINT MISMATCH")

    checkpoint = load_checkpoint()
    signature = private.sign(
        checkpoint["record_sha256"].encode("ascii")
    )

    bundle = {
        "format": "NEXARA-PUBLIC-TRUST-BUNDLE",
        "version": "1.18",
        "checkpoint": checkpoint,
        "public_key_pem": public_pem.decode("ascii"),
        "public_key_sha256": fingerprint,
        "signature_ed25519": signature.hex(),
    }

    temp = OUTPUT.with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(bundle, f, sort_keys=True, indent=2)
        f.flush()
        os.fsync(f.fileno())

    os.chmod(temp, 0o644)
    os.replace(temp, OUTPUT)
    os.chmod(OUTPUT, 0o644)

    print("PUBLIC KEY INCLUDED: PASS")
    print("PRIVATE KEY EXCLUDED: PASS")
    print("PUBLIC KEY FINGERPRINT:", fingerprint)
    print("PUBLIC BUNDLE:", OUTPUT)
    print("PUBLIC BUNDLE EXPORT: PASS")


def verify_bundle(bundle):
    try:
        if bundle.get("format") != "NEXARA-PUBLIC-TRUST-BUNDLE":
            return False

        if bundle.get("version") != "1.18":
            return False

        public_pem = bundle["public_key_pem"].encode("ascii")

        if sha256(public_pem) != TRUSTED_FINGERPRINT:
            return False

        if bundle.get("public_key_sha256") != TRUSTED_FINGERPRINT:
            return False

        public = serialization.load_pem_public_key(public_pem)

        if not isinstance(public, Ed25519PublicKey):
            return False

        checkpoint = bundle["checkpoint"]
        body = {
            k: v for k, v in checkpoint.items()
            if k != "record_sha256"
        }

        calculated = sha256(canonical(body))

        if checkpoint.get("record_sha256") != calculated:
            return False

        signature = bytes.fromhex(bundle["signature_ed25519"])
        public.verify(signature, calculated.encode("ascii"))

        return True

    except (
        ValueError, TypeError, KeyError, InvalidSignature,
        UnicodeError, AttributeError
    ):
        return False


def verify():
    bundle = json.loads(OUTPUT.read_text(encoding="utf-8"))

    if not verify_bundle(bundle):
        raise SystemExit("PUBLIC BUNDLE VERIFICATION: FAIL")

    print("PUBLIC KEY FINGERPRINT: PASS")
    print("CHECKPOINT INTEGRITY: PASS")
    print("ED25519 SIGNATURE: PASS")
    print("PUBLIC BUNDLE VERIFICATION: PASS")


def test():
    original = json.loads(OUTPUT.read_text(encoding="utf-8"))

    tests = []

    tests.append((
        "AUTHENTIC PUBLIC BUNDLE ACCEPTED",
        verify_bundle(original)
    ))

    altered = json.loads(json.dumps(original))
    altered["checkpoint"]["state_sha256"] = "0" * 64
    tests.append((
        "ALTERED CHECKPOINT REJECTED",
        not verify_bundle(altered)
    ))

    forged = json.loads(json.dumps(original))
    forged["signature_ed25519"] = "00" * 64
    tests.append((
        "FORGED SIGNATURE REJECTED",
        not verify_bundle(forged)
    ))

    swapped = json.loads(json.dumps(original))
    swapped["public_key_pem"] = (
        swapped["public_key_pem"].replace(
            "BEGIN PUBLIC KEY", "BEGIN FAKE KEY"
        )
    )
    tests.append((
        "ALTERED PUBLIC KEY REJECTED",
        not verify_bundle(swapped)
    ))

    wrong_fp = json.loads(json.dumps(original))
    wrong_fp["public_key_sha256"] = "0" * 64
    tests.append((
        "WRONG FINGERPRINT REJECTED",
        not verify_bundle(wrong_fp)
    ))

    failed = 0

    for label, result in tests:
        print(label + ": " + ("PASS" if result else "FAIL"))
        if not result:
            failed += 1

    print("Passed:", len(tests) - failed)
    print("Failed:", failed)

    if failed:
        raise SystemExit("V1.18 SECURITY TESTS: FAIL")

    print("NEXARA GOVERNANCE v1.18: PASS")


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        raise SystemExit("Usage: export | verify | test")

    mode = sys.argv[1]

    if mode == "export":
        create_bundle()
    elif mode == "verify":
        verify()
    elif mode == "test":
        test()
    else:
        raise SystemExit("UNKNOWN MODE")
