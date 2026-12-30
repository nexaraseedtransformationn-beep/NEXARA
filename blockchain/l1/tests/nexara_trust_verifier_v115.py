import sys
import json
import hashlib
from pathlib import Path


def canonical(data):
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify(path, trusted_hash):
    with open(path, "r", encoding="utf-8") as f:
        record = json.load(f)

    supplied = record.get("record_sha256")
    body = {
        key: value
        for key, value in record.items()
        if key != "record_sha256"
    }

    calculated = sha256(canonical(body))

    checks = [
        ("FILE FORMAT",
         record.get("format") == "NEXARA-EXTERNAL-TRUST-ANCHOR"),
        ("INTERNAL HASH",
         supplied == calculated),
        ("EXTERNAL TRUSTED HASH",
         calculated == trusted_hash.lower()),
        ("VERSION",
         record.get("version") == "1.14"),
    ]

    failed = 0
    for label, result in checks:
        print(label + ": " + ("PASS" if result else "FAIL"))
        if not result:
            failed += 1

    if failed:
        raise SystemExit("OFFLINE TRUST VERIFICATION: FAIL")

    print("VERIFIED RECORD HASH:", calculated)
    print("OFFLINE TRUST VERIFICATION: PASS")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(
            "Usage: python nexara_trust_verifier_v115.py "
            "checkpoint.json TRUSTED_SHA256"
        )

    verify(Path(sys.argv[1]), sys.argv[2])
