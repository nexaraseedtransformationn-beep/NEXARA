import sys
import copy
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nexara_governance_v19 as v19
import nexara_governance_v110 as v110


def fingerprint(data):
    return hashlib.sha256(v19.canonical(data)).hexdigest()


def check(label, condition):
    print(label + ": " + ("PASS" if condition else "FAIL"))
    return bool(condition)


def run_tests():
    print("=== NEXARA GOVERNANCE v1.12 ===")

    base = v110.read_json(v110.BASE_FILE)
    saved = v110.read_json(v110.STATE_FILE)
    original_hash = fingerprint(saved)

    valid, reason = v19.verify_history(base, saved)
    if not valid:
        raise SystemExit("ORIGINAL HISTORY INVALID: " + reason)

    print("ORIGINAL HISTORY: VALID")

    events = saved.get("events", [])
    if not events:
        raise SystemExit("NO GOVERNANCE EVENTS")

    last = events[-1]
    proposal = last.get("proposal", {})

    revocation_valid = (
        proposal.get("action") == "DEACTIVATE"
        and proposal.get("target") == "V2"
        and saved["members"]["V2"]["active"] is False
    )

    results = []
    results.append(check(
        "V2 REVOCATION RECORDED", revocation_valid
    ))

    valid, reason = v19.verify_history(base, saved)
    results.append(check(
        "REVOCATION HISTORY VALID", valid
    ))

    # Test removal of the last event.
    removed = copy.deepcopy(saved)
    removed["events"].pop()

    valid, reason = v19.verify_history(base, removed)
    results.append(check(
        "EVENT DELETION DETECTED", not valid
    ))

    # Test unauthorized reactivation.
    reactivated = copy.deepcopy(saved)
    reactivated["members"]["V2"]["active"] = True

    valid, reason = v19.verify_history(base, reactivated)
    results.append(check(
        "UNAUTHORIZED REACTIVATION DETECTED", not valid
    ))

    # Test modification of the revocation target.
    altered = copy.deepcopy(saved)
    altered["events"][-1]["proposal"]["target"] = "V5"

    valid, reason = v19.verify_history(base, altered)
    results.append(check(
        "ALTERED REVOCATION EVENT DETECTED", not valid
    ))

    # Test local anchor comparison without modifying its file.
    stored_anchor = v110.ANCHOR_FILE.read_text().strip()
    calculated_anchor = fingerprint(base)

    anchor_valid = stored_anchor == calculated_anchor
    results.append(check(
        "BASE ANCHOR MATCH", anchor_valid
    ))

    # Simulate an altered base and a forged matching local anchor.
    forged_base = copy.deepcopy(base)
    forged_base["members"]["V2"]["active"] = not forged_base["members"]["V2"]["active"]
    forged_anchor = fingerprint(forged_base)

    independent_trust = (
        forged_anchor == stored_anchor
    )

    results.append(check(
        "ALTERED BASE REJECTED BY ORIGINAL ANCHOR",
        not independent_trust
    ))

    # Confirm the real persistent state was not modified.
    current = v110.read_json(v110.STATE_FILE)
    results.append(check(
        "PERSISTENT STATE UNCHANGED",
        fingerprint(current) == original_hash
    ))

    print("\n=== TEST SUMMARY ===")
    passed = sum(results)
    failed = len(results) - passed

    print("Passed:", passed)
    print("Failed:", failed)

    if failed:
        raise SystemExit("GOVERNANCE v1.12 TESTS: FAIL")

    print("GOVERNANCE v1.12 TESTS: PASS")


if __name__ == "__main__":
    run_tests()
