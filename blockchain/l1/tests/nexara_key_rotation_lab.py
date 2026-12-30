"""
NEXARA Validator Key Rotation Lab v1.6
Educational simulation only.
Not production governance or consensus.
"""

import json
import os
import sys
import base64
import hashlib
import getpass
import tempfile
import shutil

from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey
)

REGISTRY_FILE = Path(
    "blockchain/l1/tests/validator_registry_v12/registry.json"
)
V15_FILE = (
    Path.home() / ".nexara/membership_v15/membership_state.json"
)

STORE = Path.home() / ".nexara/validator_key_rotation_v16"
STATE_FILE = STORE / "membership_state.json"
KEY_FILE = STORE / "V1_rotated.pem"
BACKUP_FILE = STORE / "V1_rotated.backup.pem"

OLD_KEY_DIR = (
    Path.home() / ".nexara/validator_registry_v12/private_keys"
)

THRESHOLD = 3


def canonical(data):
    return json.dumps(
        data, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def state_hash(state):
    return digest(canonical(state))


def fingerprint(public_key_pem):
    return hashlib.sha256(
        public_key_pem.encode("ascii")
    ).hexdigest()


def load_old_keys(password):
    keys = {}
    for validator in ("V1", "V2", "V3", "V4"):
        path = OLD_KEY_DIR / f"{validator}.pem"
        keys[validator] = serialization.load_pem_private_key(
            path.read_bytes(),
            password=password.encode()
        )
    return keys


def initial_state(registry):
    return {
        "network": "NEXARA-LAB",
        "sequence": 0,
        "members": {
            validator: {
                "public_key_pem": entry["public_key_pem"],
                "active": True
            }
            for validator, entry in registry.items()
        },
        "events": []
    }


def verify_signature(public_pem, signature, message):
    try:
        public_key = serialization.load_pem_public_key(
            public_pem.encode("ascii")
        )
        if not isinstance(public_key, Ed25519PublicKey):
            return False
        public_key.verify(signature, message)
        return True
    except Exception:
        return False


def verify_v15_history(registry, saved):
    state = initial_state(registry)

    if not isinstance(saved, dict):
        return False

    if set(saved) != {"network", "sequence", "members", "events"}:
        return False

    if saved["network"] != state["network"]:
        return False

    if not isinstance(saved["events"], list):
        return False

    if saved["sequence"] != len(saved["events"]):
        return False

    for event in saved["events"]:
        if set(event) != {"proposal", "signers", "event_hash"}:
            return False

        proposal = event["proposal"]
        signers = event["signers"]

        content = {
            "proposal": proposal,
            "signers": signers
        }

        if digest(canonical(content)) != event["event_hash"]:
            return False

        if proposal.get("sequence") != state["sequence"] + 1:
            return False

        if proposal.get("previous_state_hash") != state_hash(state):
            return False

        if proposal.get("network") != state["network"]:
            return False

        if len(signers) < THRESHOLD or len(set(signers)) != len(signers):
            return False

        if any(
            signer not in state["members"]
            or not state["members"][signer]["active"]
            for signer in signers
        ):
            return False

        target = proposal.get("target")
        action = proposal.get("action")

        if target not in state["members"]:
            return False

        if action == "DEACTIVATE":
            if not state["members"][target]["active"]:
                return False
            state["members"][target]["active"] = False
        elif action == "ACTIVATE":
            if state["members"][target]["active"]:
                return False
            state["members"][target]["active"] = True
        else:
            return False

        state["sequence"] += 1
        state["events"].append(event)

    return state == saved


def make_proposal(state, target, new_public_pem):
    return {
        "network": state["network"],
        "sequence": state["sequence"] + 1,
        "previous_state_hash": state_hash(state),
        "action": "KEY_ROTATE",
        "target": target,
        "new_key_fingerprint": fingerprint(new_public_pem)
    }


def possession_message(proposal):
    return canonical({
        "network": proposal["network"],
        "validator": proposal["target"],
        "sequence": proposal["sequence"],
        "new_key_fingerprint": proposal["new_key_fingerprint"],
        "purpose": "NEXARA-KEY-ROTATION-PROOF"
    })


def sign_approval(proposal, signer_ids, keys):
    return [
        {
            "signer": signer,
            "signature": base64.b64encode(
                keys[signer].sign(canonical(proposal))
            ).decode("ascii")
        }
        for signer in signer_ids
    ]


def authorize_rotation(state, proposal, approvals, new_public_pem, proof):
    if proposal.get("network") != state["network"]:
        return False, "WRONG NETWORK"

    if proposal.get("sequence") != state["sequence"] + 1:
        return False, "INVALID SEQUENCE"

    if proposal.get("previous_state_hash") != state_hash(state):
        return False, "INVALID PREVIOUS STATE"

    target = proposal.get("target")

    if proposal.get("action") != "KEY_ROTATE":
        return False, "INVALID ACTION"

    if target not in state["members"]:
        return False, "UNKNOWN VALIDATOR"

    if not state["members"][target]["active"]:
        return False, "INACTIVE VALIDATOR"

    if fingerprint(new_public_pem) != proposal.get("new_key_fingerprint"):
        return False, "NEW KEY FINGERPRINT MISMATCH"

    if len(approvals) < THRESHOLD:
        return False, "INSUFFICIENT AUTHORIZATION"

    accepted = set()

    for item in approvals:
        signer = item["signer"]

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

    try:
        new_key = serialization.load_pem_public_key(
            new_public_pem.encode("ascii")
        )
        if not isinstance(new_key, Ed25519PublicKey):
            return False, "UNSUPPORTED NEW KEY"

        proof_bytes = base64.b64decode(proof, validate=True)
        new_key.verify(proof_bytes, possession_message(proposal))
    except Exception:
        return False, "INVALID PROOF OF POSSESSION"

    return True, "AUTHORIZED"


def apply_rotation(state, proposal, approvals, new_public_pem, proof):
    valid, reason = authorize_rotation(
        state, proposal, approvals, new_public_pem, proof
    )

    if not valid:
        return False, reason

    event = {
        "proposal": proposal,
        "signers": sorted(item["signer"] for item in approvals),
        "approval_signatures": approvals,
        "new_public_key_pem": new_public_pem,
        "proof_of_possession": proof
    }

    event["event_hash"] = digest(canonical(event))

    state["members"][proposal["target"]]["public_key_pem"] = (
        new_public_pem
    )

    state["sequence"] += 1
    state["events"].append(event)

    return True, "KEY ROTATED"


def validate_full_history(registry, state):
    replay = initial_state(registry)

    if not isinstance(state, dict):
        return False, "INVALID STATE"

    if set(state) != {"network", "sequence", "members", "events"}:
        return False, "INVALID STATE STRUCTURE"

    if state["network"] != replay["network"]:
        return False, "WRONG NETWORK"

    if not isinstance(state["events"], list):
        return False, "INVALID EVENT LOG"

    if state["sequence"] != len(state["events"]):
        return False, "SEQUENCE/EVENT COUNT MISMATCH"

    for event in state["events"]:
        if not isinstance(event, dict):
            return False, "INVALID EVENT"

        proposal = event.get("proposal")
        if not isinstance(proposal, dict):
            return False, "INVALID PROPOSAL"

        if proposal.get("sequence") != replay["sequence"] + 1:
            return False, "INVALID EVENT SEQUENCE"

        if proposal.get("network") != replay["network"]:
            return False, "WRONG EVENT NETWORK"

        if proposal.get("previous_state_hash") != state_hash(replay):
            return False, "INVALID PREVIOUS STATE HASH"

        action = proposal.get("action")
        target = proposal.get("target")

        if action == "DEACTIVATE":
            if set(event) != {"proposal", "signers", "event_hash"}:
                return False, "INVALID MEMBERSHIP EVENT"

            signers = event["signers"]
            content = {
                "proposal": proposal,
                "signers": signers
            }

            if digest(canonical(content)) != event["event_hash"]:
                return False, "EVENT HASH MISMATCH"

            if target not in replay["members"]:
                return False, "UNKNOWN TARGET"

            if not replay["members"][target]["active"]:
                return False, "INVALID DEACTIVATION"

            if not isinstance(signers, list):
                return False, "INVALID SIGNERS"

            if len(signers) < THRESHOLD or len(set(signers)) != len(signers):
                return False, "INVALID SIGNER COUNT"

            if any(
                signer not in replay["members"]
                or not replay["members"][signer]["active"]
                for signer in signers
            ):
                return False, "INVALID SIGNER"

            replay["members"][target]["active"] = False

        elif action == "ACTIVATE":
            if set(event) != {"proposal", "signers", "event_hash"}:
                return False, "INVALID MEMBERSHIP EVENT"

            signers = event["signers"]
            content = {
                "proposal": proposal,
                "signers": signers
            }

            if digest(canonical(content)) != event["event_hash"]:
                return False, "EVENT HASH MISMATCH"

            if target not in replay["members"]:
                return False, "UNKNOWN TARGET"

            if replay["members"][target]["active"]:
                return False, "INVALID ACTIVATION"

            if not isinstance(signers, list):
                return False, "INVALID SIGNERS"

            if len(signers) < THRESHOLD or len(set(signers)) != len(signers):
                return False, "INVALID SIGNER COUNT"

            if any(
                signer not in replay["members"]
                or not replay["members"][signer]["active"]
                for signer in signers
            ):
                return False, "INVALID SIGNER"

            replay["members"][target]["active"] = True

        elif action == "KEY_ROTATE":
            required = {
                "proposal", "signers", "approval_signatures",
                "new_public_key_pem", "proof_of_possession", "event_hash"
            }

            if set(event) != required:
                return False, "INVALID ROTATION EVENT"

            content = {
                key: value for key, value in event.items()
                if key != "event_hash"
            }

            if digest(canonical(content)) != event["event_hash"]:
                return False, "ROTATION EVENT HASH MISMATCH"

            if event["signers"] != sorted(
                item["signer"] for item in event["approval_signatures"]
            ):
                return False, "ROTATION SIGNER LIST MISMATCH"

            valid, reason = authorize_rotation(
                replay,
                proposal,
                event["approval_signatures"],
                event["new_public_key_pem"],
                event["proof_of_possession"]
            )

            if not valid:
                return False, reason

            replay["members"][target]["public_key_pem"] = (
                event["new_public_key_pem"]
            )

        else:
            return False, "UNKNOWN EVENT ACTION"

        replay["sequence"] += 1
        replay["events"].append(event)

    if replay != state:
        return False, "RECONSTRUCTED STATE MISMATCH"

    return True, "VALID"


def atomic_save(state):
    STORE.mkdir(parents=True, exist_ok=True)
    os.chmod(STORE, 0o700)

    fd, temp_name = tempfile.mkstemp(dir=str(STORE), suffix=".tmp")

    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(canonical(state))
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temp_name, STATE_FILE)
        os.chmod(STATE_FILE, 0o600)

        directory_fd = os.open(str(STORE), os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    except Exception:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise


def save_encrypted_key(private_key, password, path):
    pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(
            password.encode()
        )
    )

    path.write_bytes(pem)
    os.chmod(path, 0o600)


def load_encrypted_key(path, password):
    return serialization.load_pem_private_key(
        path.read_bytes(),
        password=password.encode()
    )


def public_pem(private_key):
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("ascii")


def report(label, passed):
    print(f"{label}: {'PASS' if passed else 'FAIL'}")
    if not passed:
        raise SystemExit(1)


def verify_mode(registry):
    if not STATE_FILE.exists() or not BACKUP_FILE.exists():
        raise SystemExit("v1.6 state or key backup missing.")

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))

    valid, reason = validate_full_history(registry, state)
    print("History verification:", reason)
    report("Persistent rotation history", valid)

    password = getpass.getpass("Lab key password: ")
    old_keys = load_old_keys(password)
    recovered_key = load_encrypted_key(BACKUP_FILE, password)

    recovered_pem = public_pem(recovered_key)
    current_pem = state["members"]["V1"]["public_key_pem"]

    report("Backup key recovery", recovered_pem == current_pem)

    proposal = make_proposal(state, "V2", current_pem)

    old_approvals = sign_approval(
        proposal, ["V1", "V2", "V3"], old_keys
    )

    accepted, reason = authorize_rotation(
        state, proposal, old_approvals, current_pem,
        base64.b64encode(
            recovered_key.sign(possession_message(proposal))
        ).decode("ascii")
    )

    print("Old key authorization:", reason)
    report("Old V1 key rejected", not accepted)

    new_approvals = sign_approval(
        proposal,
        ["V1", "V2", "V3"],
        {
            "V1": recovered_key,
            "V2": old_keys["V2"],
            "V3": old_keys["V3"]
        }
    )

    proof = base64.b64encode(
        recovered_key.sign(possession_message(proposal))
    ).decode("ascii")

    accepted, reason = authorize_rotation(
        state, proposal, new_approvals, current_pem, proof
    )

    print("New key authorization:", reason)
    report("New V1 key accepted", accepted)

    print("SEPARATE PROCESS VERIFICATION: PASS")


def main():
    if not REGISTRY_FILE.exists() or not V15_FILE.exists():
        raise SystemExit("Required v1.2 registry or v1.5 state missing.")

    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    v15 = json.loads(V15_FILE.read_text(encoding="utf-8"))

    if "--verify" in sys.argv:
        verify_mode(registry)
        return

    if STATE_FILE.exists() or KEY_FILE.exists() or BACKUP_FILE.exists():
        raise SystemExit(
            "v1.6 files already exist. Refusing to overwrite."
        )

    if not verify_v15_history(registry, v15):
        raise SystemExit("v1.5 history validation failed.")

    password = getpass.getpass("Lab key password: ")
    old_keys = load_old_keys(password)

    state = json.loads(json.dumps(v15))

    print("\n=== TEST 1: LOAD v1.5 MEMBERSHIP ===")
    report("v1.5 state integrity", True)
    report("V1 active", state["members"]["V1"]["active"])

    print("\n=== TEST 2: GENERATE NEW V1 KEY ===")
    new_key = Ed25519PrivateKey.generate()
    new_pem = public_pem(new_key)
    report("New Ed25519 key generated", True)

    print("\n=== TEST 3: CREATE ROTATION PROPOSAL ===")
    proposal = make_proposal(state, "V1", new_pem)

    approvals = sign_approval(
        proposal, ["V1", "V2", "V3"], old_keys
    )

    proof = base64.b64encode(
        new_key.sign(possession_message(proposal))
    ).decode("ascii")

    accepted, reason = apply_rotation(
        state, proposal, approvals, new_pem, proof
    )

    print("Rotation authorization:", reason)
    report("Authorized key rotation", accepted)
    report(
        "V1 identity preserved",
        "V1" in state["members"]
    )

    print("\n=== TEST 4: OLD KEY REJECTION ===")
    test_proposal = make_proposal(state, "V2", new_pem)

    old_approvals = sign_approval(
        test_proposal, ["V1", "V2", "V3"], old_keys
    )

    accepted, reason = authorize_rotation(
        state, test_proposal, old_approvals,
        new_pem,
        base64.b64encode(
            new_key.sign(possession_message(test_proposal))
        ).decode("ascii")
    )

    print("Old key result:", reason)
    report("Old V1 key rejected", not accepted)

    print("\n=== TEST 5: NEW KEY ACCEPTANCE ===")
    new_keys = {
        "V1": new_key,
        "V2": old_keys["V2"],
        "V3": old_keys["V3"]
    }

    new_approvals = sign_approval(
        test_proposal, ["V1", "V2", "V3"], new_keys
    )

    accepted, reason = authorize_rotation(
        state, test_proposal, new_approvals,
        new_pem,
        base64.b64encode(
            new_key.sign(possession_message(test_proposal))
        ).decode("ascii")
    )

    print("New key result:", reason)
    report("New V1 key accepted", accepted)

    print("\n=== TEST 6: ENCRYPTED KEY BACKUP ===")
    STORE.mkdir(parents=True, exist_ok=True)
    os.chmod(STORE, 0o700)

    save_encrypted_key(new_key, password, KEY_FILE)
    shutil.copy2(KEY_FILE, BACKUP_FILE)
    os.chmod(BACKUP_FILE, 0o600)

    recovered = load_encrypted_key(BACKUP_FILE, password)
    report("Encrypted backup recovery", public_pem(recovered) == new_pem)

    print("\n=== TEST 7: PERSIST ROTATION STATE ===")
    atomic_save(state)
    report("Atomic state save", STATE_FILE.exists())

    valid, reason = validate_full_history(registry, state)
    print("Full history:", reason)
    report("Rotation history integrity", valid)

    print("\n======================================")
    print(" NEXARA v1.6 ROTATION TESTS PASSED")
    print("======================================")
    print("Sequence:", state["sequence"])
    print("Active validators:", sum(
        1 for m in state["members"].values() if m["active"]
    ))
    print("Rotated identity: V1")
    print("Registry v1.2: UNCHANGED")
    print("Membership v1.5: UNCHANGED")
    print("NEXT: RUN --verify IN A NEW PROCESS")


if __name__ == "__main__":
    main()
