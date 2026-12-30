import os
import json
import hashlib
import getpass
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

SOURCE = (
    Path.home() / "storage" / "downloads"
    / "NEXARA_GOVERNANCE_TRUST_ANCHOR_v114.json"
)

ROOT = Path.home() / ".nexara" / "owner_trust_v117"
PRIVATE_FILE = ROOT / "owner_private.pem"
PUBLIC_FILE = ROOT / "trusted_public.pem"
BUNDLE = (
    Path.home() / "storage" / "downloads"
    / "NEXARA_SIGNED_TRUST_ANCHOR_v117.json"
)


def canonical(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_checkpoint():
    with open(SOURCE, encoding="utf-8") as f:
        record = json.load(f)

    supplied = record.get("record_sha256")
    body = {k: v for k, v in record.items() if k != "record_sha256"}

    if supplied != sha256(canonical(body)):
        raise SystemExit("SOURCE CHECKPOINT INVALID")

    return record


def init():
    if PRIVATE_FILE.exists() or PUBLIC_FILE.exists():
        raise SystemExit(
            "TRUST KEY ALREADY EXISTS. REFUSING TO OVERWRITE."
        )

    password = getpass.getpass("Create owner key password: ")
    confirm = getpass.getpass("Confirm password: ")

    if len(password) < 12 or password != confirm:
        raise SystemExit("PASSWORD INVALID OR DOES NOT MATCH")

    ROOT.mkdir(parents=True, exist_ok=True)
    os.chmod(ROOT, 0o700)

    private = Ed25519PrivateKey.generate()

    private_pem = private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password.encode()),
    )

    public_pem = private.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    PRIVATE_FILE.write_bytes(private_pem)
    PUBLIC_FILE.write_bytes(public_pem)

    os.chmod(PRIVATE_FILE, 0o600)
    os.chmod(PUBLIC_FILE, 0o600)

    fingerprint = sha256(public_pem)

    print("OWNER ED25519 KEYPAIR: CREATED")
    print("PRIVATE KEY: ENCRYPTED")
    print("PUBLIC KEY FINGERPRINT:", fingerprint)
    print("V1.17 KEY INITIALIZATION: PASS")


def load_private():
    password = getpass.getpass("Owner key password: ")

    try:
        return serialization.load_pem_private_key(
            PRIVATE_FILE.read_bytes(),
            password=password.encode(),
        )
    except Exception:
        raise SystemExit("PRIVATE KEY LOAD FAILED")


def sign():
    record = read_checkpoint()
    private = load_private()

    message = record["record_sha256"].encode("ascii")
    signature = private.sign(message)

    public_pem = PUBLIC_FILE.read_bytes()

    bundle = {
        "format": "NEXARA-OWNER-SIGNED-TRUST-ANCHOR",
        "version": "1.17",
        "checkpoint": record,
        "public_key_sha256": sha256(public_pem),
        "signature_ed25519": signature.hex(),
    }

    temp = BUNDLE.with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(bundle, f, sort_keys=True, indent=2)
        f.flush()
        os.fsync(f.fileno())

    os.chmod(temp, 0o600)
    os.replace(temp, BUNDLE)

    print("CHECKPOINT SIGNATURE: CREATED")
    print("SIGNED BUNDLE:", BUNDLE)
    print("PUBLIC KEY FINGERPRINT:", sha256(public_pem))
    print("V1.17 SIGNING: PASS")


def verify_bundle(bundle):
    public_pem = PUBLIC_FILE.read_bytes()
    public = serialization.load_pem_public_key(public_pem)

    if not isinstance(public, type(
        Ed25519PrivateKey.generate().public_key()
    )):
        return False

    if bundle.get("format") != "NEXARA-OWNER-SIGNED-TRUST-ANCHOR":
        return False

    if bundle.get("version") != "1.17":
        return False

    if bundle.get("public_key_sha256") != sha256(public_pem):
        return False

    record = bundle.get("checkpoint")
    if not isinstance(record, dict):
        return False

    body = {k: v for k, v in record.items() if k != "record_sha256"}
    calculated = sha256(canonical(body))

    if record.get("record_sha256") != calculated:
        return False

    try:
        signature = bytes.fromhex(bundle["signature_ed25519"])
        public.verify(signature, calculated.encode("ascii"))
        return True
    except (InvalidSignature, ValueError, KeyError, TypeError):
        return False


def verify():
    with open(BUNDLE, encoding="utf-8") as f:
        bundle = json.load(f)

    if not verify_bundle(bundle):
        raise SystemExit("OWNER SIGNATURE VERIFICATION: FAIL")

    print("PINNED PUBLIC KEY: PASS")
    print("CHECKPOINT HASH: PASS")
    print("ED25519 SIGNATURE: PASS")
    print("OWNER TRUST VERIFICATION: PASS")


def test():
    with open(BUNDLE, encoding="utf-8") as f:
        original = json.load(f)

    results = []

    results.append((
        "AUTHENTIC SIGNATURE ACCEPTED",
        verify_bundle(original),
    ))

    altered = json.loads(json.dumps(original))
    altered["checkpoint"]["state_sha256"] = "0" * 64
    results.append((
        "ALTERED CHECKPOINT REJECTED",
        not verify_bundle(altered),
    ))

    forged = json.loads(json.dumps(original))
    forged["signature_ed25519"] = "00" * 64
    results.append((
        "FORGED SIGNATURE REJECTED",
        not verify_bundle(forged),
    ))

    wrong_key = json.loads(json.dumps(original))
    wrong_key["public_key_sha256"] = "0" * 64
    results.append((
        "UNTRUSTED PUBLIC KEY REJECTED",
        not verify_bundle(wrong_key),
    ))

    wrong_version = json.loads(json.dumps(original))
    wrong_version["version"] = "9.99"
    results.append((
        "ALTERED VERSION REJECTED",
        not verify_bundle(wrong_version),
    ))

    failed = 0
    for label, result in results:
        print(label + ": " + ("PASS" if result else "FAIL"))
        if not result:
            failed += 1

    print("Passed:", len(results) - failed)
    print("Failed:", failed)

    if failed:
        raise SystemExit("V1.17 SECURITY TESTS: FAIL")

    print("NEXARA GOVERNANCE v1.17: PASS")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: init | sign | verify | test")

    mode = sys.argv[1]

    if mode == "init":
        init()
    elif mode == "sign":
        sign()
    elif mode == "verify":
        verify()
    elif mode == "test":
        test()
    else:
        raise SystemExit("UNKNOWN MODE")
