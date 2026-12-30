"""
NEXARA Validator Membership Lab v1.4
Authorized validator membership changes.
Educational simulation only.
Not production governance or consensus.
"""

import json
import getpass
import hashlib
import base64

from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization

BASE = Path("blockchain/l1/tests/validator_registry_v12")
REGISTRY_FILE = BASE / "registry.json"
KEY_DIR = Path.home() / ".nexara" / "validator_registry_v12" / "private_keys"

THRESHOLD = 3


def canonical(data):
    return json.dumps(
        data, sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def state_hash(state):
    return digest(canonical(state))


def load_private_keys(password):
    keys = {}

    for validator_id in ["V1", "V2", "V3", "V4"]:
        path = KEY_DIR / f"{validator_id}.pem"

        keys[validator_id] = serialization.load_pem_private_key(
            path.read_bytes(),
            password=password.encode("utf-8")
        )

    return keys


def initial_state(registry):
    return {
        "network": "NEXARA-LAB",
        "sequence": 0,
        "members": {
            validator_id: {
                "public_key_pem": entry["public_key_pem"],
                "active": True
            }
            for validator_id, entry in registry.items()
        },
        "events": []
    }


def make_proposal(state, action, target):
    return {
        "network": state["network"],
        "sequence": state["sequence"] + 1,
        "previous_state_hash": state_hash(state),
        "action": action,
        "target": target
    }


def sign_proposal(proposal, signer_ids, private_keys):
    signatures = []

    for signer_id in signer_ids:
        signature = private_keys[signer_id].sign(
            canonical(proposal)
        )

        signatures.append({
            "signer": signer_id,
            "signature": base64.b64encode(
                signature
            ).decode("ascii")
        })

    return signatures


def authorize_proposal(state, proposal, signatures):
    if proposal["network"] != state["network"]:
        return False, "WRONG NETWORK"

    if proposal["sequence"] != state["sequence"] + 1:
        return False, "INVALID SEQUENCE"

    if proposal["previous_state_hash"] != state_hash(state):
        return False, "INVALID PREVIOUS STATE"

    target = proposal["target"]
    action = proposal["action"]

    if action not in ("ACTIVATE", "DEACTIVATE"):
        return False, "INVALID ACTION"

    if action == "DEACTIVATE":
        if target not in state["members"]:
            return False, "UNKNOWN TARGET"
        if not state["members"][target]["active"]:
            return False, "TARGET ALREADY INACTIVE"

    if action == "ACTIVATE":
        if target not in state["members"]:
            return False, "TARGET NOT REGISTERED"
        if state["members"][target]["active"]:
            return False, "TARGET ALREADY ACTIVE"

    accepted = set()

    for item in signatures:
        signer = item["signer"]

        if signer not in state["members"]:
            return False, "UNKNOWN SIGNER"

        member = state["members"][signer]

        if not member["active"]:
            return False, "INACTIVE SIGNER"

        if signer in accepted:
            return False, "DUPLICATE SIGNER"

        public_key = serialization.load_pem_public_key(
            member["public_key_pem"].encode("ascii")
        )

        try:
            public_key.verify(
                base64.b64decode(item["signature"]),
                canonical(proposal)
            )
        except (InvalidSignature, ValueError):
            return False, "INVALID SIGNATURE"

        accepted.add(signer)

    if len(accepted) < THRESHOLD:
        return False, "INSUFFICIENT AUTHORIZATION"

    return True, "AUTHORIZED"


def apply_proposal(state, proposal, signatures):
    valid, reason = authorize_proposal(
        state, proposal, signatures
    )

    if not valid:
        return False, reason

    target = proposal["target"]

    state["members"][target]["active"] = (
        proposal["action"] == "ACTIVATE"
    )

    event = {
        "proposal": proposal,
        "signers": sorted(
            item["signer"] for item in signatures
        )
    }

    event["event_hash"] = digest(canonical(event))

    state["events"].append(event)
    state["sequence"] += 1

    return True, "CHANGE APPLIED"


def report(name, passed):
    print(f"{name}: {'PASS' if passed else 'FAIL'}")
    if not passed:
        raise SystemExit(1)


def main():
    if not REGISTRY_FILE.exists():
        raise SystemExit("v1.2 registry not found.")

    registry = json.loads(
        REGISTRY_FILE.read_text(encoding="utf-8")
    )

    password = getpass.getpass("Lab key password: ")
    private_keys = load_private_keys(password)

    state = initial_state(registry)

    print("\n=== TEST 1: INITIAL MEMBERSHIP ===")

    active = sum(
        1 for member in state["members"].values()
        if member["active"]
    )

    print(f"Active validators: {active}/4")
    report("Initial registry loaded", active == 4)

    print("\n=== TEST 2: AUTHORIZED DEACTIVATION ===")

    proposal = make_proposal(
        state, "DEACTIVATE", "V4"
    )

    signatures = sign_proposal(
        proposal, ["V1", "V2", "V3"], private_keys
    )

    accepted, reason = apply_proposal(
        state, proposal, signatures
    )

    print("Authorization:", reason)
    report("Authorized deactivation", accepted)
    report("V4 becomes inactive", not state["members"]["V4"]["active"])

    print("\n=== TEST 3: INSUFFICIENT SIGNATURES ===")

    proposal2 = make_proposal(
        state, "ACTIVATE", "V4"
    )

    insufficient = sign_proposal(
        proposal2, ["V1", "V2"], private_keys
    )

    accepted, reason = authorize_proposal(
        state, proposal2, insufficient
    )

    print("Authorization:", reason)
    report("Insufficient authorization rejected", not accepted)

    print("\n=== TEST 4: UNKNOWN SIGNER ===")

    unknown_signatures = sign_proposal(
        proposal2, ["V1", "V2", "V3"], private_keys
    )

    unknown_signatures[2]["signer"] = "V5"

    accepted, reason = authorize_proposal(
        state, proposal2, unknown_signatures
    )

    print("Authorization:", reason)
    report("Unknown signer rejected", not accepted)

    print("\n=== TEST 5: INACTIVE SIGNER ===")

    inactive_signatures = sign_proposal(
        proposal2, ["V1", "V2", "V4"], private_keys
    )

    accepted, reason = authorize_proposal(
        state, proposal2, inactive_signatures
    )

    print("Authorization:", reason)
    report("Inactive signer rejected", not accepted)

    print("\n=== TEST 6: REPLAY OLD PROPOSAL ===")

    accepted, reason = authorize_proposal(
        state, proposal, signatures
    )

    print("Replay result:", reason)
    report("Old proposal rejected", not accepted)

    print("\n=== TEST 7: EVENT HISTORY INTEGRITY ===")

    history_valid = True

    for event in state["events"]:
        recorded_hash = event["event_hash"]

        content = {
            "proposal": event["proposal"],
            "signers": event["signers"]
        }

        if digest(canonical(content)) != recorded_hash:
            history_valid = False

    print(
        "Event history:",
        "VALID" if history_valid else "INVALID"
    )
    report("Event history integrity", history_valid)

    print("\n=== TEST 8: TAMPER DETECTION ===")

    tampered = json.loads(json.dumps(state))
    tampered["events"][0]["proposal"]["target"] = "V5"

    event = tampered["events"][0]
    content = {
        "proposal": event["proposal"],
        "signers": event["signers"]
    }

    tampering_detected = (
        digest(canonical(content)) != event["event_hash"]
    )

    report("Modified event detected", tampering_detected)

    print("\n======================================")
    print(" ALL MEMBERSHIP TESTS PASSED")
    print("======================================")
    print("Final active validators: 3/4")
    print("Membership changes in this lab: 1")
    print("Threshold 3/4: EXPERIMENTAL ONLY")


if __name__ == "__main__":
    main()
