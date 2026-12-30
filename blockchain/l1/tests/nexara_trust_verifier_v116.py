import json
import copy
import hashlib
from pathlib import Path

SOURCE = (
    Path.home() / "storage" / "downloads"
    / "NEXARA_GOVERNANCE_TRUST_ANCHOR_v114.json"
)

TRUSTED = "44081b577f5f1fd4cb87a38a3c0ae2171127e615ec967b7fe37c4141d6feb24a"


def canonical(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def validate(record, trusted_hash):
    if not isinstance(record, dict):
        return False

    body = {
        k: v for k, v in record.items()
        if k != "record_sha256"
    }

    calculated = sha256(canonical(body))

    return (
        record.get("format") == "NEXARA-EXTERNAL-TRUST-ANCHOR"
        and record.get("version") == "1.14"
        and record.get("source") == "NEXARA-GOVERNANCE-v1.13"
        and isinstance(record.get("base_sha256"), str)
        and len(record["base_sha256"]) == 64
        and isinstance(record.get("state_sha256"), str)
        and len(record["state_sha256"]) == 64
        and isinstance(record.get("local_anchor_sha256"), str)
        and len(record["local_anchor_sha256"]) == 64
        and record.get("record_sha256") == calculated
        and calculated == trusted_hash.lower()
    )


def check(label, result):
    print(label + ": " + ("PASS" if result else "FAIL"))
    return bool(result)


def main():
    print("=== NEXARA TRUST VERIFIER v1.16 ===")

    original = json.loads(SOURCE.read_text())
    original_bytes = SOURCE.read_bytes()

    results = []

    results.append(check(
        "AUTHENTIC CHECKPOINT ACCEPTED",
        validate(original, TRUSTED)
    ))

    results.append(check(
        "WRONG TRUSTED HASH REJECTED",
        not validate(original, "0" * 64)
    ))

    altered = copy.deepcopy(original)
    altered["state_sha256"] = "0" * 64
    results.append(check(
        "ALTERED STATE REJECTED",
        not validate(altered, TRUSTED)
    ))

    forged = copy.deepcopy(original)
    forged["record_sha256"] = "0" * 64
    results.append(check(
        "FORGED INTERNAL HASH REJECTED",
        not validate(forged, TRUSTED)
    ))

    wrong_version = copy.deepcopy(original)
    wrong_version["version"] = "9.99"
    results.append(check(
        "ALTERED VERSION REJECTED",
        not validate(wrong_version, TRUSTED)
    ))

    missing = copy.deepcopy(original)
    del missing["base_sha256"]
    results.append(check(
        "MISSING FIELD REJECTED",
        not validate(missing, TRUSTED)
    ))

    results.append(check(
        "ORIGINAL FILE UNCHANGED",
        SOURCE.read_bytes() == original_bytes
    ))

    passed = sum(results)
    failed = len(results) - passed

    print("\nPassed:", passed)
    print("Failed:", failed)

    if failed:
        raise SystemExit("V1.16 SECURITY TESTS: FAIL")

    print("NEXARA TRUST VERIFIER v1.16: PASS")


if __name__ == "__main__":
    main()
