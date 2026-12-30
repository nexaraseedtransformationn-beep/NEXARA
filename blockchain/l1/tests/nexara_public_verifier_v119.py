import sys
import json
import hashlib
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

TRUSTED_FINGERPRINT = (
    "a498ee548f35c609afb8cebc7692189abf1cb6b41b19743358256e06ae4ba862"
)

BUNDLE = (
    Path.home() / "storage" / "downloads"
    / "NEXARA_PUBLIC_TRUST_BUNDLE_v118.json"
)


def canonical(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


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
        if not isinstance(checkpoint, dict):
            return False

        body = {
            k: v for k, v in checkpoint.items()
            if k != "record_sha256"
        }

        digest = sha256(canonical(body))

        if checkpoint.get("record_sha256") != digest:
            return False

        signature = bytes.fromhex(bundle["signature_ed25519"])
        public.verify(signature, digest.encode("ascii"))

        return True

    except (
        ValueError, TypeError, KeyError, InvalidSignature,
        UnicodeError, AttributeError
    ):
        return False


def test():
    original = json.loads(BUNDLE.read_text(encoding="utf-8"))
    tests = []

    tests.append(("AUTHENTIC BUNDLE", verify_bundle(original)))

    altered = json.loads(json.dumps(original))
    altered["checkpoint"]["state_sha256"] = "0" * 64
    tests.append(("ALTERED CHECKPOINT REJECTED", not verify_bundle(altered)))

    forged = json.loads(json.dumps(original))
    forged["signature_ed25519"] = "00" * 64
    tests.append(("FORGED SIGNATURE REJECTED", not verify_bundle(forged)))

    wrong_key = json.loads(json.dumps(original))
    wrong_key["public_key_sha256"] = "0" * 64
    tests.append(("WRONG KEY FINGERPRINT REJECTED", not verify_bundle(wrong_key)))

    wrong_version = json.loads(json.dumps(original))
    wrong_version["version"] = "9.99"
    tests.append(("WRONG VERSION REJECTED", not verify_bundle(wrong_version)))

    failed = 0
    for label, result in tests:
        print(label + ": " + ("PASS" if result else "FAIL"))
        if not result:
            failed += 1

    print("Passed:", len(tests) - failed)
    print("Failed:", failed)

    if failed:
        raise SystemExit("V1.19 TESTS: FAIL")

    print("NEXARA OFFLINE VERIFIER v1.19: PASS")


def verify_file(path):
    bundle = json.loads(Path(path).read_text(encoding="utf-8"))

    if not verify_bundle(bundle):
        raise SystemExit("TRUST VERIFICATION: FAIL")

    print("PINNED PUBLIC KEY: PASS")
    print("CHECKPOINT HASH: PASS")
    print("ED25519 SIGNATURE: PASS")
    print("NEXARA TRUST: VERIFIED")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--test":
        test()
    elif len(sys.argv) == 2:
        verify_file(sys.argv[1])
    else:
        verify_file(BUNDLE)
