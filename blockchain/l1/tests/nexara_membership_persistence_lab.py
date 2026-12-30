"""
NEXARA Membership Persistence Lab v1.5
Persistent membership state and event log.
Educational simulation only.
Not production governance or consensus.
"""

import json
import os
import sys
import hashlib
import tempfile
import getpass
import base64

from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

BASE = Path("blockchain/l1/tests/validator_registry_v12")
REGISTRY_FILE = BASE / "registry.json"
KEY_DIR = Path.home() / ".nexara" / "validator_registry_v12" / "private_keys"

STORE_DIR = Path.home() / ".nexara" / "membership_v15"
STATE_FILE = STORE_DIR / "membership_state.json"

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
        signature = private_keys[signer_id].sign(canonical(proposal))
        signatures.append({
            "signer": signer_id,
            "signature": base64.b64encode(signature).decode("ascii")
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

    if target not in state["members"]:
        return False, "UNKNOWN TARGET"

    if action == "DEACTIVATE" and not state["members"][target]["active"]:
        return False, "TARGET ALREADY INACTIVE"

    if action == "ACTIVATE" and state["members"][target]["active"]:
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

        try:
            signature = base64.b64decode(
                item["signature"], validate=True
            )
            public_key = serialization.load_pem_public_key(
                member["public_key_pem"].encode("ascii")
            )
            public_key.verify(signature, canonical(proposal))
        except (InvalidSignature, ValueError, TypeError):
            return False, "INVALID SIGNATURE"

        accepted.add(signer)

    if len(accepted) < THRESHOLD:
        return False, "INSUFFICIENT AUTHORIZATION"

    return True, "AUTHORIZED"


def apply_proposal(state, proposal, signatures):
    valid, reason = authorize_proposal(state, proposal, signatures)
    if not valid:
        return False, reason

    state["members"][proposal["target"]]["active"] = (
        proposal["action"] == "ACTIVATE"
    )

    event = {
        "proposal": proposal,
        "signers": sorted(item["signer"] for item in signatures)
    }
    event["event_hash"] = digest(canonical(event))

    state["events"].append(event)
    state["sequence"] += 1

    return True, "CHANGE APPLIED"


def validate_state(state):
    required = {"network", "sequence", "members", "events"}

    if not isinstance(state, dict) or set(state) != required:
        return False, "INVALID STATE STRUCTURE"

    if state["network"] != "NEXARA-LAB":
        return False, "INVALID NETWORK"

    if not isinstance(state["sequence"], int) or state["sequence"] < 0:
        return False, "INVALID SEQUENCE"

    if not isinstance(state["members"], dict) or not state["members"]:
        return False, "INVALID MEMBERS"

    if not isinstance(state["events"], list):
        return False, "INVALID EVENTS"

    if state["sequence"] != len(state["events"]):
        return False, "SEQUENCE/EVENT COUNT MISMATCH"

    for validator_id, member in state["members"].items():
        if not isinstance(validator_id, str):
            return False, "INVALID MEMBER ID"
        if not isinstance(member, dict):
            return False, "INVALID MEMBER"
        if set(member) != {"public_key_pem", "active"}:
            return False, "INVALID MEMBER FIELDS"
        if not isinstance(member["public_key_pem"], str):
            return False, "INVALID PUBLIC KEY"
        if not isinstance(member["active"], bool):
            return False, "INVALID ACTIVE FLAG"

        try:
            key = serialization.load_pem_public_key(
                member["public_key_pem"].encode("ascii")
            )
            if not isinstance(key, Ed25519PublicKey):
                return False, "UNSUPPORTED PUBLIC KEY"
        except Exception:
            return False, "INVALID PUBLIC KEY"

    previous_hash = None

    for index, event in enumerate(state["events"], start=1):
        if not isinstance(event, dict):
            return False, "INVALID EVENT"

        if set(event) != {"proposal", "signers", "event_hash"}:
            return False, "INVALID EVENT FIELDS"

        proposal = event["proposal"]
        signers = event["signers"]

        if not isinstance(proposal, dict) or not isinstance(signers, list):
            return False, "INVALID EVENT CONTENT"

        if proposal.get("sequence") != index:
            return False, "INVALID EVENT SEQUENCE"

        if proposal.get("network") != state["network"]:
            return False, "INVALID EVENT NETWORK"

        if previous_hash is not None:
            if proposal.get("previous_state_hash") != previous_hash:
                return False, "INVALID EVENT STATE LINK"

        content = {
            "proposal": proposal,
            "signers": signers
        }

        if digest(canonical(content)) != event["event_hash"]:
            return False, "EVENT HASH MISMATCH"

        previous_hash = None

    # Reconstruct membership by replaying authorized event decisions.
    reconstructed = {}
    if state["events"]:
        first_event = state["events"][0]
        # Initial membership is supplied by the separately trusted registry.
        # Full reconstruction is checked by verify_against_registry.

    return True, "VALID"


def validate_against_registry(state, registry):
    valid, reason = validate_state(state)
    if not valid:
        return False, reason

    expected_ids = set(registry)
    if set(state["members"]) != expected_ids:
        return False, "REGISTRY MEMBERSHIP MISMATCH"

    for validator_id, entry in registry.items():
        if state["members"][validator_id]["public_key_pem"] != entry["public_key_pem"]:
            return False, "REGISTRY KEY MISMATCH"

    replay_members = {
        validator_id: {
            "public_key_pem": entry["public_key_pem"],
            "active": True
        }
        for validator_id, entry in registry.items()
    }

    previous_state = {
        "network": state["network"],
        "sequence": 0,
        "members": {
            key: dict(value) for key, value in replay_members.items()
        },
        "events": []
    }

    for event in state["events"]:
        proposal = event["proposal"]

        if proposal["previous_state_hash"] != state_hash(previous_state):
            return False, "EVENT PREVIOUS STATE HASH MISMATCH"

        target = proposal.get("target")
        action = proposal.get("action")

        if target not in replay_members:
            return False, "EVENT UNKNOWN TARGET"

        if action == "DEACTIVATE":
            if not replay_members[target]["active"]:
                return False, "INVALID DEACTIVATION HISTORY"
            replay_members[target]["active"] = False
        elif action == "ACTIVATE":
            if replay_members[target]["active"]:
                return False, "INVALID ACTIVATION HISTORY"
            replay_members[target]["active"] = True
        else:
            return False, "INVALID EVENT ACTION"

        previous_state["sequence"] += 1
        previous_state["members"] = {
            key: dict(value) for key, value in replay_members.items()
        }
        previous_state["events"].append(event)

    if replay_members != state["members"]:
        return False, "RECONSTRUCTED MEMBERSHIP MISMATCH"

    return True, "VALID"


def atomic_save(state):
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    payload = canonical(state)

    fd, temp_name = tempfile.mkstemp(
        prefix="membership_",
        suffix=".tmp",
        dir=str(STORE_DIR)
    )

    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temp_name, STATE_FILE)

        directory_fd = os.open(str(STORE_DIR), os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def load_state():
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def report(name, passed):
    print(f"{name}: {'PASS' if passed else 'FAIL'}")
    if not passed:
        raise SystemExit(1)


def verify_mode(registry):
    if not STATE_FILE.exists():
        raise SystemExit("Persistent state not found.")

    state = load_state()
    valid, reason = validate_against_registry(state, registry)

    print("Reloaded sequence:", state["sequence"])
    print("Event records:", len(state["events"]))
    print("Persistence verification:", reason)
    report("Persistent state integrity", valid)

    proposal = state["events"][0]["proposal"]
    old_signers = [
        {"signer": signer, "signature": ""}
        for signer in state["events"][0]["signers"]
    ]

    accepted, reason = authorize_proposal(
        state, proposal, old_signers
    )

    print("Old proposal replay result:", reason)
    report("Replay rejected after reload", not accepted)

    print("PERSISTENT MEMBERSHIP: LOADED")
    print("SEPARATE PROCESS VERIFICATION: PASS")


def main():
    if not REGISTRY_FILE.exists():
        raise SystemExit("v1.2 registry not found.")

    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))

    if "--verify" in sys.argv:
        verify_mode(registry)
        return

    password = getpass.getpass("Lab key password: ")
    private_keys = load_private_keys(password)

    state = initial_state(registry)

    print("\n=== TEST 1: INITIAL STATE ===")
    report("Initial membership", len(state["members"]) == 4)

    print("\n=== TEST 2: APPLY MEMBERSHIP CHANGE ===")
    proposal = make_proposal(state, "DEACTIVATE", "V4")
    signatures = sign_proposal(
        proposal, ["V1", "V2", "V3"], private_keys
    )

    accepted, reason = apply_proposal(state, proposal, signatures)
    print("Authorization:", reason)
    report("Authorized membership change", accepted)
    report("V4 inactive", not state["members"]["V4"]["active"])

    print("\n=== TEST 3: SAVE PERSISTENT STATE ===")
    atomic_save(state)
    report("Atomic JSON save", STATE_FILE.exists())

    print("\n=== TEST 4: VALIDATE SAVED STATE ===")
    valid, reason = validate_against_registry(state, registry)
    print("Validation:", reason)
    report("State and event validation", valid)

    print("\n=== TEST 5: TAMPER DETECTION ===")
    tampered = json.loads(json.dumps(state))
    tampered["members"]["V4"]["active"] = True

    valid, reason = validate_against_registry(tampered, registry)
    print("Tampered state result:", reason)
    report("Membership tampering detected", not valid)

    print("\n======================================")
    print(" v1.5 SAVE TESTS PASSED")
    print("======================================")
    print("State file:", STATE_FILE)
    print("Sequence:", state["sequence"])
    print("Events:", len(state["events"]))
    print("Threshold 3/4: EXPERIMENTAL ONLY")
    print("\nNEXT: RUN --verify IN A SEPARATE PROCESS")


if __name__ == "__main__":
    main()
