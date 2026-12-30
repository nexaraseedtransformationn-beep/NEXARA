"""
NEXARA Governance Engine v1.9
Unified validator membership governance laboratory.

Ed25519 signatures, multisignature authorization,
persistent event history, replay and tamper validation.

Educational laboratory. NOT production blockchain governance.
"""

import os
import sys
import json
import base64
import getpass
import argparse
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

TEST_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TEST_DIR))

import nexara_key_rotation_lab as v16
import nexara_revocation_recovery_lab as v18

STORE = Path.home() / ".nexara/governance_v19"
BASE_FILE = STORE / "base_state.json"
BASE_ANCHOR = STORE / "base_anchor.sha256"
STATE_FILE = STORE / "governance_state.json"

NETWORK = "NEXARA-LAB"
THRESHOLD = 3


def canonical(data):
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def digest(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def state_hash(state):
    return digest(canonical(state))


def report(label, passed, reason=""):
    print(f"{label}: {'PASS' if passed else 'FAIL'}")
    if reason:
        print("  Reason:", reason)
    return passed


def read_json(path):
    return json.loads(path.read_text())


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")

    with open(temporary, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())

    os.replace(temporary, path)

    directory_fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def verify_signature(public_pem, signature, message):
    try:
        key = serialization.load_pem_public_key(
            public_pem.encode("ascii")
        )
        if not isinstance(key, Ed25519PublicKey):
            return False

        key.verify(signature, message)
        return True
    except Exception:
        return False


def load_validator_keys(password, state):
    keys = v16.load_old_keys(password)

    # Use the already rotated V1 key.
    keys["V1"] = v16.load_encrypted_key(
        v16.KEY_FILE, password
    )

    # Use the recovered V5 key.
    keys["V5"] = v18.load_key(
        v18.KEY_FILE, password
    )

    # Verify private/public key correspondence.
    for validator_id, member in state["members"].items():
        if not member["active"]:
            continue

        if validator_id not in keys:
            raise ValueError(
                "Missing active validator key: " + validator_id
            )

        public_pem = v16.public_pem(
            keys[validator_id]
        )

        if v16.fingerprint(public_pem) != v16.fingerprint(
            member["public_key_pem"]
        ):
            raise ValueError(
                "Validator key mismatch: " + validator_id
            )

    return keys


def make_proposal(state, action, target):
    return {
        "network": state["network"],
        "sequence": state["sequence"] + 1,
        "previous_state_hash": state_hash(state),
        "action": action,
        "target": target
    }


def sign_proposal(proposal, signer_ids, keys):
    signatures = []

    for signer in signer_ids:
        signature = keys[signer].sign(canonical(proposal))

        signatures.append({
            "signer": signer,
            "signature": base64.b64encode(
                signature
            ).decode("ascii")
        })

    return signatures


def authorize(state, proposal, approvals):
    if proposal.get("network") != state["network"]:
        return False, "WRONG NETWORK"

    if proposal.get("sequence") != state["sequence"] + 1:
        return False, "INVALID SEQUENCE"

    if proposal.get("previous_state_hash") != state_hash(state):
        return False, "INVALID PREVIOUS STATE"

    action = proposal.get("action")
    target = proposal.get("target")

    if action not in ("ACTIVATE", "DEACTIVATE"):
        return False, "INVALID ACTION"

    if target not in state["members"]:
        return False, "UNKNOWN TARGET"

    current = state["members"][target]["active"]

    if action == "ACTIVATE" and current:
        return False, "TARGET ALREADY ACTIVE"

    if action == "DEACTIVATE" and not current:
        return False, "TARGET ALREADY INACTIVE"

    accepted = set()

    for item in approvals:
        signer = item.get("signer")

        if signer not in state["members"]:
            return False, "UNKNOWN SIGNER"

        if not state["members"][signer]["active"]:
            return False, "INACTIVE SIGNER"

        if signer in accepted:
            return False, "DUPLICATE SIGNER"

        try:
            signature = base64.b64decode(
                item["signature"], validate=True
            )
        except Exception:
            return False, "INVALID SIGNATURE"

        if not verify_signature(
            state["members"][signer]["public_key_pem"],
            signature,
            canonical(proposal)
        ):
            return False, "INVALID SIGNATURE"

        accepted.add(signer)

    if len(accepted) < THRESHOLD:
        return False, "INSUFFICIENT AUTHORIZATION"

    return True, "AUTHORIZED"


def apply_proposal(state, proposal, approvals):
    valid, reason = authorize(state, proposal, approvals)

    if not valid:
        return False, reason

    payload = {
        "proposal": proposal,
        "approval_signatures": approvals
    }

    event = dict(payload)
    event["event_hash"] = digest(canonical(payload))

    state["members"][proposal["target"]]["active"] = (
        proposal["action"] == "ACTIVATE"
    )

    state["sequence"] += 1
    state["events"].append(event)

    return True, "CHANGE APPLIED"


def verify_history(base, saved):
    if saved.get("network") != base.get("network"):
        return False, "WRONG NETWORK"

    if saved.get("events", [])[:len(base["events"])] != base["events"]:
        return False, "BASE HISTORY MISMATCH"

    replay = json.loads(json.dumps(base))
    new_events = saved["events"][len(base["events"]):]

    for event in new_events:
        proposal = event.get("proposal", {})
        approvals = event.get("approval_signatures", [])

        valid, reason = authorize(replay, proposal, approvals)
        if not valid:
            return False, reason

        payload = {
            "proposal": proposal,
            "approval_signatures": approvals
        }

        if event.get("event_hash") != digest(canonical(payload)):
            return False, "EVENT HASH MISMATCH"

        applied, reason = apply_proposal(
            replay, proposal, approvals
        )

        if not applied:
            return False, reason

    if replay != saved:
        return False, "REPLAY STATE MISMATCH"

    return True, "VALID"


def verify_legacy():
    base = read_json(v18.BASE_FILE)
    saved = read_json(v18.STATE_FILE)

    expected_anchor = digest(canonical(base))
    actual_anchor = v18.ANCHOR_FILE.read_text().strip()

    if expected_anchor != actual_anchor:
        raise ValueError("V1.8 BASE ANCHOR INVALID")

    valid, reason = v18.verify_history(base, saved)
    if not valid:
        raise ValueError("V1.8 HISTORY INVALID: " + reason)

    return saved


def initialize():
    if BASE_FILE.exists() or STATE_FILE.exists():
        raise SystemExit(
            "v1.9 already initialized. Refusing to overwrite."
        )

    print("=== NEXARA GOVERNANCE v1.9 INITIALIZATION ===")

    legacy_state = verify_legacy()

    print("Legacy v1.8 history: VALID")

    password = getpass.getpass("Lab key password: ")

    keys = load_validator_keys(password, legacy_state)

    print("Active validator keys: VERIFIED")

    STORE.mkdir(parents=True, exist_ok=True)
    os.chmod(STORE, 0o700)

    state_bytes = canonical(legacy_state)

    atomic_write(BASE_FILE, state_bytes)
    atomic_write(
        BASE_ANCHOR,
        (digest(state_bytes) + "\n").encode()
    )
    atomic_write(STATE_FILE, state_bytes)

    print("Governance base state: SAVED")
    print("Validator count:", len(legacy_state["members"]))
    print(
        "Active validators:",
        sum(1 for m in legacy_state["members"].values()
            if m["active"])
    )
    print("Sequence:", legacy_state["sequence"])
    print("Governance v1.9 initialization: PASS")


def verify_mode():
    base = read_json(BASE_FILE)
    saved = read_json(STATE_FILE)

    anchor_valid = (
        digest(canonical(base))
        == BASE_ANCHOR.read_text().strip()
    )

    results = []

    results.append(report("BASE ANCHOR", anchor_valid))

    valid, reason = verify_history(base, saved)
    results.append(report(
        "GOVERNANCE EVENT HISTORY",
        valid,
        reason if not valid else ""
    ))

    results.append(report(
        "SEQUENCE CONSISTENCY",
        saved["sequence"] == len(saved["events"])
    ) if base["sequence"] == 0 else report(
        "SEQUENCE CONSISTENCY",
        saved["sequence"] == base["sequence"]
        + len(saved["events"]) - len(base["events"])
    ))

    if all(results):
        print("GOVERNANCE v1.9 VERIFICATION: PASS")
    else:
        raise SystemExit("GOVERNANCE v1.9 VERIFICATION: FAIL")


def test_mode():
    base = read_json(BASE_FILE)
    keys_password = getpass.getpass("Lab key password: ")
    keys = load_validator_keys(keys_password, base)

    results = []

    print("=== GOVERNANCE v1.9 SECURITY TESTS ===")

    # Valid deactivation on a temporary copy.
    state = json.loads(json.dumps(base))
    proposal = make_proposal(state, "DEACTIVATE", "V2")
    approvals = sign_proposal(
        proposal, ["V1", "V3", "V5"], keys
    )

    applied, reason = apply_proposal(
        state, proposal, approvals
    )
    results.append(report("VALID MULTISIGNATURE", applied, reason if not applied else ""))

    valid, reason = verify_history(base, state)
    results.append(report("SIGNED EVENT REPLAY", valid, reason if not valid else ""))

    # Duplicate signer.
    duplicate = json.loads(json.dumps(base))
    duplicate_proposal = make_proposal(
        duplicate, "DEACTIVATE", "V2"
    )
    duplicate_approvals = sign_proposal(
        duplicate_proposal, ["V1", "V3", "V5"], keys
    )
    duplicate_approvals.append(duplicate_approvals[0])

    ok, reason = authorize(
        duplicate, duplicate_proposal, duplicate_approvals
    )
    results.append(report(
        "DUPLICATE SIGNER REJECTED",
        not ok and reason == "DUPLICATE SIGNER"
    ))

    # Insufficient authorization.
    insufficient = json.loads(json.dumps(base))
    p = make_proposal(insufficient, "DEACTIVATE", "V2")
    a = sign_proposal(p, ["V1", "V3"], keys)

    ok, reason = authorize(insufficient, p, a)
    results.append(report(
        "INSUFFICIENT SIGNATURES REJECTED",
        not ok and reason == "INSUFFICIENT AUTHORIZATION"
    ))

    # Replay.
    replay = json.loads(json.dumps(base))
    p = make_proposal(replay, "DEACTIVATE", "V2")
    a = sign_proposal(p, ["V1", "V3", "V5"], keys)
    apply_proposal(replay, p, a)

    ok, reason = authorize(replay, p, a)
    results.append(report(
        "REPLAYED PROPOSAL REJECTED",
        not ok
    ))

    # Tampering.
    tampered = json.loads(json.dumps(state))
    tampered["events"][-1]["approval_signatures"][0]["signature"] = (
        base64.b64encode(b"tampered").decode("ascii")
    )

    valid, reason = verify_history(base, tampered)
    results.append(report(
        "TAMPERED HISTORY REJECTED",
        not valid
    ))

    # Inactive signer.
    inactive = json.loads(json.dumps(base))
    p = make_proposal(inactive, "DEACTIVATE", "V2")
    a = sign_proposal(p, ["V1", "V3", "V5"], keys)

    inactive["members"]["V3"]["active"] = False
    ok, reason = authorize(inactive, p, a)
    results.append(report(
        "INACTIVE SIGNER REJECTED",
        not ok
    ))

    print("\n=== TEST SUMMARY ===")
    print("Passed:", sum(results))
    print("Failed:", len(results) - sum(results))

    if all(results):
        print("GOVERNANCE v1.9 SECURITY TESTS: PASS")
    else:
        raise SystemExit("GOVERNANCE v1.9 SECURITY TESTS: FAIL")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--init", action="store_true")
    group.add_argument("--verify", action="store_true")
    group.add_argument("--test", action="store_true")
    args = parser.parse_args()

    if args.init:
        initialize()
    elif args.verify:
        verify_mode()
    elif args.test:
        test_mode()


if __name__ == "__main__":
    main()
