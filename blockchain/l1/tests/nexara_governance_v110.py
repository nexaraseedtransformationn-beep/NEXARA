import os
import sys
import json
import base64
import hashlib
import argparse
import getpass
import copy
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nexara_governance_v19 as v19

STORE = Path.home() / ".nexara/governance_v110"
BASE_FILE = STORE / "base_state.json"
ANCHOR_FILE = STORE / "base_anchor.sha256"
STATE_FILE = STORE / "governance_state.json"
THRESHOLD = v19.THRESHOLD


def canonical(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")

    with open(temp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

    os.replace(temp, path)

    fd = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def report(label, passed, reason=""):
    print(label + ": " + ("PASS" if passed else "FAIL"))
    if reason and not passed:
        print("  " + reason)
    return passed


def initialize():
    if any(p.exists() for p in (
        BASE_FILE, ANCHOR_FILE, STATE_FILE
    )):
        raise SystemExit(
            "v1.10 already exists. Refusing to overwrite."
        )

    print("=== GOVERNANCE v1.10 INITIALIZATION ===")

    source_base = v19.read_json(v19.BASE_FILE)
    source_state = v19.read_json(v19.STATE_FILE)

    anchor = v19.BASE_ANCHOR.read_text().strip()

    if digest(canonical(source_base)) != anchor:
        raise SystemExit("v1.9 BASE ANCHOR INVALID")

    valid, reason = v19.verify_history(
        source_base, source_state
    )

    if not valid:
        raise SystemExit("v1.9 HISTORY INVALID: " + reason)

    print("v1.9 BASE ANCHOR: VALID")
    print("v1.9 EVENT HISTORY: VALID")

    STORE.mkdir(parents=True, exist_ok=True)
    os.chmod(STORE, 0o700)

    snapshot = canonical(source_state)

    atomic_write(BASE_FILE, snapshot)
    atomic_write(
        ANCHOR_FILE,
        (digest(snapshot) + "\n").encode()
    )
    atomic_write(STATE_FILE, snapshot)

    print("Independent v1.10 snapshot: SAVED")
    print("Validator count:", len(source_state["members"]))
    print(
        "Active validators:",
        sum(1 for m in source_state["members"].values()
            if m["active"])
    )
    print("Sequence:", source_state["sequence"])
    print("GOVERNANCE v1.10 INITIALIZATION: PASS")


def verify_mode():
    base = read_json(BASE_FILE)
    saved = read_json(STATE_FILE)

    anchor_valid = (
        digest(canonical(base))
        == ANCHOR_FILE.read_text().strip()
    )

    results = []
    results.append(report("BASE ANCHOR", anchor_valid))

    valid, reason = v19.verify_history(base, saved)
    results.append(report(
        "GOVERNANCE EVENT HISTORY",
        valid,
        reason
    ))

    sequence_valid = (
        saved["sequence"]
        == base["sequence"]
        + len(saved["events"])
        - len(base["events"])
    )

    results.append(report(
        "SEQUENCE CONSISTENCY", sequence_valid
    ))

    if all(results):
        print("GOVERNANCE v1.10 VERIFICATION: PASS")
    else:
        raise SystemExit(
            "GOVERNANCE v1.10 VERIFICATION: FAIL"
        )


def test_mode():
    print("=== GOVERNANCE v1.10 SECURITY TESTS ===")

    base = read_json(BASE_FILE)
    state = copy.deepcopy(base)

    password = getpass.getpass("Lab key password: ")
    keys = v19.load_validator_keys(password, state)

    target = "V2"

    proposal = v19.make_proposal(
        state, "DEACTIVATE", target
    )

    approvals = v19.sign_proposal(
        proposal, ["V1", "V3", "V5"], keys
    )

    valid, reason = v19.authorize(
        state, proposal, approvals
    )
    results = []
    results.append(report("VALID MULTISIGNATURE", valid, reason))

    applied, reason = v19.apply_proposal(
        state, proposal, approvals
    )
    results.append(report("MEMBERSHIP CHANGE", applied, reason))

    valid, reason = v19.verify_history(base, state)
    results.append(report("SIGNED EVENT REPLAY", valid, reason))

    duplicate = v19.sign_proposal(
        proposal, ["V1", "V1", "V3"], keys
    )
    valid, reason = v19.authorize(
        base, proposal, duplicate
    )
    results.append(report(
        "DUPLICATE SIGNER REJECTED",
        not valid and reason == "DUPLICATE SIGNER",
        reason
    ))

    insufficient = v19.sign_proposal(
        proposal, ["V1", "V3"], keys
    )
    valid, reason = v19.authorize(
        base, proposal, insufficient
    )
    results.append(report(
        "INSUFFICIENT SIGNATURES REJECTED",
        not valid and reason == "INSUFFICIENT AUTHORIZATION",
        reason
    ))

    tampered = copy.deepcopy(state)
    tampered["events"][-1]["proposal"]["target"] = "V5"

    valid, reason = v19.verify_history(base, tampered)
    results.append(report(
        "TAMPERED EVENT REJECTED", not valid, reason
    ))

    replay = copy.deepcopy(state)
    valid, reason = v19.apply_proposal(
        replay, proposal, approvals
    )
    results.append(report(
        "REPLAYED PROPOSAL REJECTED",
        not valid, reason
    ))

    print("\n=== TEST SUMMARY ===")
    passed = sum(results)
    failed = len(results) - passed
    print("Passed:", passed)
    print("Failed:", failed)

    if failed:
        raise SystemExit(
            "GOVERNANCE v1.10 SECURITY TESTS: FAIL"
        )

    print("GOVERNANCE v1.10 SECURITY TESTS: PASS")


def commit_mode():
    base = read_json(BASE_FILE)
    state = read_json(STATE_FILE)

    valid, reason = v19.verify_history(base, state)
    if not valid:
        raise SystemExit("CURRENT HISTORY INVALID: " + reason)

    password = getpass.getpass("Lab key password: ")
    keys = v19.load_validator_keys(password, state)

    proposal = v19.make_proposal(
        state, "DEACTIVATE", "V2"
    )
    approvals = v19.sign_proposal(
        proposal, ["V1", "V3", "V5"], keys
    )

    applied, reason = v19.apply_proposal(
        state, proposal, approvals
    )
    if not applied:
        raise SystemExit("GOVERNANCE REJECTED: " + reason)

    valid, reason = v19.verify_history(base, state)
    if not valid:
        raise SystemExit("PRE-SAVE VERIFICATION FAILED: " + reason)

    atomic_write(STATE_FILE, canonical(state))

    print("Signed governance event: SAVED")
    print("Target: V2")
    print("Action: DEACTIVATE")
    print("Sequence:", state["sequence"])
    print("V1.10 SANDBOX COMMIT: PASS")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--init", action="store_true")
    group.add_argument("--verify", action="store_true")
    group.add_argument("--test", action="store_true")
    group.add_argument("--commit", action="store_true")
    args = parser.parse_args()

    if args.init:
        initialize()
    elif args.verify:
        verify_mode()
    elif args.test:
        test_mode()
    elif args.commit:
        commit_mode()


if __name__ == "__main__":
    main()
