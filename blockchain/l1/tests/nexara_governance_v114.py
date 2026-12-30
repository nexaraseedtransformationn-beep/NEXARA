import os
import sys
import json
import copy
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nexara_governance_v113 as v113

EXPORT = Path.home() / "storage" / "downloads" / "NEXARA_GOVERNANCE_TRUST_ANCHOR_v114.json"


def canonical(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def make_record():
    trusted = v113.load_checkpoint()
    current = v113.current_fingerprints()

    for key in ("base_sha256", "state_sha256", "local_anchor_sha256"):
        if trusted[key] != current[key]:
            raise SystemExit("TRUST CHECKPOINT MISMATCH: " + key)

    record = {
        "format": "NEXARA-EXTERNAL-TRUST-ANCHOR",
        "version": "1.14",
        "source": "NEXARA-GOVERNANCE-v1.13",
        "base_sha256": current["base_sha256"],
        "state_sha256": current["state_sha256"],
        "local_anchor_sha256": current["local_anchor_sha256"],
    }
    record["record_sha256"] = sha256(canonical(record))
    return record


def export_record():
    record = make_record()
    EXPORT.parent.mkdir(parents=True, exist_ok=True)

    temp = EXPORT.with_suffix(".tmp")
    with open(temp, "w") as f:
        json.dump(record, f, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())

    os.chmod(temp, 0o600)
    os.replace(temp, EXPORT)

    print("EXTERNAL TRUST ANCHOR: EXPORTED")
    print("FILE:", EXPORT)
    print("RECORD SHA256:", record["record_sha256"])
    print("BASE SHA256:", record["base_sha256"])
    print("STATE SHA256:", record["state_sha256"])
    print("V1.14 EXPORT: PASS")


def verify_external(path):
    with open(path) as f:
        external = json.load(f)

    supplied_hash = external.get("record_sha256")
    body = {
        key: value for key, value in external.items()
        if key != "record_sha256"
    }

    if supplied_hash != sha256(canonical(body)):
        raise SystemExit("EXTERNAL RECORD INTEGRITY: FAIL")

    current = v113.current_fingerprints()

    checks = [
        ("EXTERNAL BASE MATCH",
         external.get("base_sha256") == current["base_sha256"]),
        ("EXTERNAL STATE MATCH",
         external.get("state_sha256") == current["state_sha256"]),
        ("EXTERNAL ANCHOR MATCH",
         external.get("local_anchor_sha256") == current["local_anchor_sha256"]),
    ]

    failed = 0
    for label, result in checks:
        print(label + ": " + ("PASS" if result else "FAIL"))
        if not result:
            failed += 1

    if failed:
        raise SystemExit("EXTERNAL TRUST VERIFICATION: FAIL")

    print("EXTERNAL TRUST VERIFICATION: PASS")


def test():
    record = make_record()
    original = record["record_sha256"]

    altered = copy.deepcopy(record)
    altered["state_sha256"] = "0" * 64

    altered_body = {
        key: value for key, value in altered.items()
        if key != "record_sha256"
    }

    detected = altered["record_sha256"] != sha256(canonical(altered_body))
    unchanged = record["record_sha256"] == original

    print("ALTERED EXTERNAL RECORD DETECTED:",
          "PASS" if detected else "FAIL")
    print("ORIGINAL RECORD UNCHANGED:",
          "PASS" if unchanged else "FAIL")

    if not detected or not unchanged:
        raise SystemExit("V1.14 SECURITY TESTS: FAIL")

    print("V1.14 SECURITY TESTS: PASS")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["export", "verify", "test"])
    parser.add_argument("file", nargs="?")
    args = parser.parse_args()

    if args.mode == "export":
        export_record()
    elif args.mode == "verify":
        if not args.file:
            raise SystemExit("Provide external checkpoint file path")
        verify_external(args.file)
    else:
        test()
