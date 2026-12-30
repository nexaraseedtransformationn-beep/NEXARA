import os
import sys
import json
import copy
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nexara_governance_v19 as v19
import nexara_governance_v110 as v110

TRUST_DIR = Path.home() / ".nexara" / "trusted_checkpoints_v113"
CHECKPOINT = TRUST_DIR / "governance_checkpoint.json"


def digest(data):
    return hashlib.sha256(v19.canonical(data)).hexdigest()


def save_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    temp = path.with_suffix(".tmp")

    with open(temp, "w") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.flush()
        os.fsync(f.fileno())

    os.chmod(temp, 0o600)
    os.replace(temp, path)

    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def load_checkpoint():
    with open(CHECKPOINT) as f:
        return json.load(f)


def current_fingerprints():
    base = v110.read_json(v110.BASE_FILE)
    state = v110.read_json(v110.STATE_FILE)
    anchor = v110.ANCHOR_FILE.read_text().strip()

    valid, reason = v19.verify_history(base, state)
    if not valid:
        raise SystemExit("GOVERNANCE HISTORY INVALID: " + reason)

    if digest(base) != anchor:
        raise SystemExit("GOVERNANCE BASE ANCHOR INVALID")

    return {
        "base_sha256": digest(base),
        "state_sha256": digest(state),
        "local_anchor_sha256": anchor,
    }


def initialize():
    values = current_fingerprints()

    checkpoint = {
        "format": "NEXARA-TRUST-CHECKPOINT",
        "version": "1.13",
        **values,
    }

    save_atomic(CHECKPOINT, checkpoint)

    print("GOVERNANCE HISTORY: VALID")
    print("SEPARATE CHECKPOINT: SAVED")
    print("BASE SHA256:", values["base_sha256"])
    print("STATE SHA256:", values["state_sha256"])
    print("LOCAL ANCHOR SHA256:", values["local_anchor_sha256"])
    print("V1.13 INITIALIZATION: PASS")


def verify():
    trusted = load_checkpoint()
    current = current_fingerprints()

    checks = [
        ("BASE CHECKPOINT", trusted["base_sha256"] == current["base_sha256"]),
        ("STATE CHECKPOINT", trusted["state_sha256"] == current["state_sha256"]),
        ("LOCAL ANCHOR CHECKPOINT",
         trusted["local_anchor_sha256"] == current["local_anchor_sha256"]),
    ]

    failed = 0
    for label, result in checks:
        print(label + ": " + ("PASS" if result else "FAIL"))
        if not result:
            failed += 1

    if failed:
        raise SystemExit("V1.13 TRUST VERIFICATION: FAIL")

    print("V1.13 TRUST VERIFICATION: PASS")


def test():
    trusted = load_checkpoint()
    base = v110.read_json(v110.BASE_FILE)
    state = v110.read_json(v110.STATE_FILE)

    original_base = digest(base)
    original_state = digest(state)

    fake_base = copy.deepcopy(base)
    fake_base["members"]["V2"]["active"] = not fake_base["members"]["V2"]["active"]

    fake_state = copy.deepcopy(state)
    fake_state["members"]["V2"]["active"] = not fake_state["members"]["V2"]["active"]

    checks = [
        ("ALTERED BASE DETECTED",
         digest(fake_base) != trusted["base_sha256"]),
        ("ALTERED STATE DETECTED",
         digest(fake_state) != trusted["state_sha256"]),
        ("ORIGINAL BASE MATCH",
         original_base == trusted["base_sha256"]),
        ("ORIGINAL STATE MATCH",
         original_state == trusted["state_sha256"]),
    ]

    failed = 0
    for label, result in checks:
        print(label + ": " + ("PASS" if result else "FAIL"))
        if not result:
            failed += 1

    if failed:
        raise SystemExit("V1.13 SECURITY TESTS: FAIL")

    print("V1.13 SECURITY TESTS: PASS")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["init", "verify", "test"])
    args = parser.parse_args()

    if args.mode == "init":
        initialize()
    elif args.mode == "verify":
        verify()
    else:
        test()
