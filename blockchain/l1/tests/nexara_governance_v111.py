import sys
import copy
import argparse
import getpass
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nexara_governance_v19 as v19
import nexara_governance_v110 as v110


def fingerprint(data):
    return hashlib.sha256(v19.canonical(data)).hexdigest()


def run_tests():
    print("=== NEXARA GOVERNANCE v1.11 ===")

    base = v110.read_json(v110.BASE_FILE)
    state = v110.read_json(v110.STATE_FILE)

    valid, reason = v19.verify_history(base, state)
    if not valid:
        raise SystemExit("v1.10 HISTORY INVALID: " + reason)

    print("v1.10 HISTORY: VALID")

    if state["members"]["V2"]["active"]:
        raise SystemExit("V2 unexpectedly active")

    print("V2 INACTIVE STATE: CONFIRMED")

    password = getpass.getpass("Lab key password: ")
    keys = v19.load_validator_keys(password, state)

    original_hash = fingerprint(state)

    proposal = v19.make_proposal(
        state, "DEACTIVATE", "V3"
    )

    print("\n=== INACTIVE VALIDATOR TEST ===")

    inactive_approvals = v19.sign_proposal(
        proposal, ["V2", "V3", "V5"], keys
    )

    accepted, reason = v19.authorize(
        state, proposal, inactive_approvals
    )

    inactive_rejected = (
        not accepted and reason == "INACTIVE SIGNER"
    )

    print(
        "INACTIVE V2 SIGNATURE REJECTED:",
        "PASS" if inactive_rejected else "FAIL"
    )

    if not inactive_rejected:
        print("Reason:", reason)

    print("\n=== ACTIVE VALIDATOR TEST ===")

    active_approvals = v19.sign_proposal(
        proposal, ["V1", "V3", "V5"], keys
    )

    accepted, reason = v19.authorize(
        state, proposal, active_approvals
    )

    active_accepted = accepted

    print(
        "ACTIVE VALIDATORS ACCEPTED:",
        "PASS" if active_accepted else "FAIL"
    )

    if not active_accepted:
        print("Reason:", reason)

    print("\n=== STATE IMMUTABILITY TEST ===")

    unchanged = fingerprint(state) == original_hash

    print(
        "v1.10 STATE UNCHANGED:",
        "PASS" if unchanged else "FAIL"
    )

    results = [
        inactive_rejected,
        active_accepted,
        unchanged
    ]

    print("\n=== TEST SUMMARY ===")
    print("Passed:", sum(results))
    print("Failed:", len(results) - sum(results))

    if not all(results):
        raise SystemExit("GOVERNANCE v1.11 TESTS: FAIL")

    print("GOVERNANCE v1.11 TESTS: PASS")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", required=True)
    parser.parse_args()
    run_tests()


if __name__ == "__main__":
    main()
