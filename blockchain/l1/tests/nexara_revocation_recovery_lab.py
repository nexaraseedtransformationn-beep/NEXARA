"""
NEXARA Revocation & Recovery Security Lab v1.8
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

from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey
)

import nexara_key_rotation_lab as v16
import nexara_validator_onboarding_lab as v17

STORE = Path.home() / ".nexara/validator_revocation_v18"
BASE_FILE = STORE / "base_state.json"
STATE_FILE = STORE / "membership_state.json"
ANCHOR_FILE = STORE / "base_anchor.sha256"
KEY_FILE = STORE / "V5_recovered.pem"
BACKUP_FILE = STORE / "V5_recovered.backup.pem"

THRESHOLD = 3
TARGET = "V5"


def canonical(data):
    return json.dumps(
        data, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(public_pem):
    return hashlib.sha256(public_pem.encode("ascii")).hexdigest()


def public_pem(key):
    return key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("ascii")


def verify_signature(public_pem_text, signature, message):
    try:
        key = serialization.load_pem_public_key(
            public_pem_text.encode("ascii")
        )
        if not isinstance(key, Ed25519PublicKey):
            return False
        key.verify(signature, message)
        return True
    except Exception:
        return False


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        os.chmod(path, 0o600)
    except Exception:
        if os.path.exists(temp):
            os.unlink(temp)
        raise


def save_key(key, password, path):
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(
            password.encode()
        )
    )
    path.write_bytes(pem)
    os.chmod(path, 0o600)


def load_key(path, password):
    return serialization.load_pem_private_key(
        path.read_bytes(), password=password.encode()
    )


def make_proposal(state, action, new_public=None):
    proposal = {
        "network": state["network"],
        "sequence": state["sequence"] + 1,
        "previous_state_hash": digest(canonical(state)),
        "action": action,
        "target": TARGET
    }
    if new_public is not None:
        proposal["new_key_fingerprint"] = fingerprint(new_public)
    return proposal


def possession_message(proposal):
    return canonical({
        "network": proposal["network"],
        "validator": proposal["target"],
        "sequence": proposal["sequence"],
        "fingerprint": proposal["new_key_fingerprint"],
        "purpose": "NEXARA-RECOVERY-PROOF"
    })


def make_approvals(proposal, keys):
    return [
        {
            "signer": signer,
            "signature": base64.b64encode(
                keys[signer].sign(canonical(proposal))
            ).decode("ascii")
        }
        for signer in ("V1", "V2", "V3")
    ]


def apply_event(state, action, approvals, new_public=None, proof=None):
    proposal = make_proposal(state, action, new_public)

    payload = {
        "proposal": proposal,
        "approval_signatures": approvals
    }

    if new_public is not None:
        payload["new_public_key_pem"] = new_public
        payload["proof_of_possession"] = proof

    event = dict(payload)
    event["event_hash"] = digest(canonical(payload))

    if action == "VALIDATOR_REVOKE":
        state["members"][TARGET]["active"] = False

    elif action == "VALIDATOR_RECOVER":
        state["members"][TARGET] = {
            "public_key_pem": new_public,
            "active": True
        }

    else:
        raise ValueError("Unsupported action")

    state["sequence"] += 1
    state["events"].append(event)


def verify_history(base, saved):
    if saved.get("network") != base.get("network"):
        return False, "WRONG NETWORK"

    if saved.get("sequence") != base.get("sequence") + 2:
        return False, "INVALID SEQUENCE"

    if saved.get("events", [])[:len(base["events"])] != base["events"]:
        return False, "BASE HISTORY MISMATCH"

    replay = json.loads(json.dumps(base))
    new_events = saved["events"][len(base["events"]):]

    if len(new_events) != 2:
        return False, "INVALID EVENT COUNT"

    expected_actions = [
        "VALIDATOR_REVOKE",
        "VALIDATOR_RECOVER"
    ]

    for event, expected_action in zip(new_events, expected_actions):
        proposal = event.get("proposal", {})

        if proposal.get("network") != replay["network"]:
            return False, "WRONG NETWORK"

        if proposal.get("sequence") != replay["sequence"] + 1:
            return False, "INVALID EVENT SEQUENCE"

        if proposal.get("previous_state_hash") != digest(canonical(replay)):
            return False, "INVALID PREVIOUS STATE"

        if proposal.get("action") != expected_action:
            return False, "INVALID ACTION"

        if proposal.get("target") != TARGET:
            return False, "INVALID TARGET"

        if TARGET not in replay["members"]:
            return False, "UNKNOWN VALIDATOR"

        approvals = event.get("approval_signatures", [])
        accepted = set()

        if len(approvals) < THRESHOLD:
            return False, "INSUFFICIENT APPROVALS"

        for item in approvals:
            signer = item.get("signer")

            if signer not in replay["members"]:
                return False, "UNKNOWN SIGNER"

            if not replay["members"][signer]["active"]:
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
                replay["members"][signer]["public_key_pem"],
                signature, canonical(proposal)
            ):
                return False, "INVALID SIGNATURE"

            accepted.add(signer)

        if len(accepted) < THRESHOLD:
            return False, "INSUFFICIENT APPROVALS"

        if expected_action == "VALIDATOR_REVOKE":
            if not replay["members"][TARGET]["active"]:
                return False, "ALREADY REVOKED"

            if "new_public_key_pem" in event:
                return False, "UNEXPECTED NEW KEY"

            replay["members"][TARGET]["active"] = False

        else:
            if replay["members"][TARGET]["active"]:
                return False, "VALIDATOR NOT REVOKED"

            new_public = event.get("new_public_key_pem", "")

            if fingerprint(new_public) != proposal.get(
                "new_key_fingerprint"
            ):
                return False, "FINGERPRINT MISMATCH"

            try:
                new_key = serialization.load_pem_public_key(
                    new_public.encode("ascii")
                )
                if not isinstance(new_key, Ed25519PublicKey):
                    return False, "UNSUPPORTED KEY"

                proof = base64.b64decode(
                    event["proof_of_possession"], validate=True
                )
                new_key.verify(proof, possession_message(proposal))
            except Exception:
                return False, "INVALID PROOF OF POSSESSION"

            replay["members"][TARGET] = {
                "public_key_pem": new_public,
                "active": True
            }

        payload = {
            "proposal": proposal,
            "approval_signatures": approvals
        }

        if expected_action == "VALIDATOR_RECOVER":
            payload["new_public_key_pem"] = event["new_public_key_pem"]
            payload["proof_of_possession"] = event["proof_of_possession"]

        if event.get("event_hash") != digest(canonical(payload)):
            return False, "EVENT HASH MISMATCH"

        replay["sequence"] += 1
        replay["events"].append(event)

    if replay != saved:
        return False, "REPLAY STATE MISMATCH"

    return True, "VALID"


def initialize():
    if any(p.exists() for p in (
        BASE_FILE, STATE_FILE, KEY_FILE, BACKUP_FILE
    )):
        raise SystemExit(
            "v1.8 data already exists. Refusing to overwrite."
        )

    base = json.loads(v17.STATE_FILE.read_text())
    v17_base = json.loads(v17.BASE_FILE.read_text())

    anchor = v17.ANCHOR_FILE.read_text().strip()
    if digest(canonical(v17_base)) != anchor:
        raise SystemExit("v1.7 base anchor mismatch.")

    valid, reason = v17.verify_onboarding(v17_base, base)
    if not valid:
        raise SystemExit("v1.7 validation failed: " + reason)

    if TARGET not in base["members"] or not base["members"][TARGET]["active"]:
        raise SystemExit("V5 must be active before revocation.")

    password = getpass.getpass("Lab key password: ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")

    keys = v16.load_old_keys(password)
    keys["V1"] = v16.load_encrypted_key(v16.KEY_FILE, password)

    new_key = Ed25519PrivateKey.generate()
    new_public = public_pem(new_key)

    state = json.loads(json.dumps(base))

    revoke_proposal = make_proposal(state, "VALIDATOR_REVOKE")
    revoke_approvals = make_approvals(revoke_proposal, keys)

    apply_event(state, "VALIDATOR_REVOKE", revoke_approvals)

    if state["members"][TARGET]["active"]:
        raise SystemExit("Revocation failed.")

    recovery_proposal = make_proposal(
        state, "VALIDATOR_RECOVER", new_public
    )
    recovery_approvals = make_approvals(recovery_proposal, keys)

    proof = base64.b64encode(
        new_key.sign(possession_message(recovery_proposal))
    ).decode("ascii")

    apply_event(
        state, "VALIDATOR_RECOVER",
        recovery_approvals, new_public, proof
    )

    valid, reason = verify_history(base, state)
    if not valid:
        raise SystemExit("History validation failed: " + reason)

    STORE.mkdir(parents=True, exist_ok=True)
    os.chmod(STORE, 0o700)

    atomic_write(BASE_FILE, canonical(base))
    atomic_write(
        ANCHOR_FILE,
        (digest(canonical(base)) + "\n").encode()
    )

    save_key(new_key, password, KEY_FILE)
    atomic_write(BACKUP_FILE, KEY_FILE.read_bytes())
    atomic_write(STATE_FILE, canonical(state))

    print("V5 revocation: PASS")
    print("Old V5 key revoked: PASS")
    print("New V5 key generated: PASS")
    print("Three-validator recovery authorization: PASS")
    print("Proof of possession: PASS")
    print("V5 identity recovered: PASS")
    print("Persistent state saved: PASS")
    print("Sequence:", state["sequence"])


def verify_mode():
    required = (BASE_FILE, STATE_FILE, ANCHOR_FILE, BACKUP_FILE)
    if not all(p.exists() for p in required):
        raise SystemExit("v1.8 saved files incomplete.")

    base = json.loads(BASE_FILE.read_text())
    saved = json.loads(STATE_FILE.read_text())

    if digest(canonical(base)) != ANCHOR_FILE.read_text().strip():
        raise SystemExit("Base anchor mismatch.")

    valid, reason = verify_history(base, saved)
    print("History verification:", reason)
    if not valid:
        raise SystemExit(1)

    password = getpass.getpass("Lab key password: ")
    recovered = load_key(BACKUP_FILE, password)
    new_public = public_pem(recovered)
    expected = saved["members"][TARGET]["public_key_pem"]

    if new_public != expected:
        raise SystemExit("New V5 key recovery failed.")

    old_key = v17.load_key(v17.BACKUP_FILE, password)
    old_public = public_pem(old_key)

    challenge = canonical({
        "network": saved["network"],
        "purpose": "V18-OLD-KEY-REJECTION"
    })

    old_signature = old_key.sign(challenge)
    new_signature = recovered.sign(challenge)

    old_rejected = not verify_signature(
        expected, old_signature, challenge
    )
    new_accepted = verify_signature(
        expected, new_signature, challenge
    )

    if not old_rejected:
        raise SystemExit("Old V5 key was not rejected.")

    if not new_accepted:
        raise SystemExit("New V5 key was not accepted.")

    print("V5 backup recovery: PASS")
    print("Old V5 key rejected: PASS")
    print("New V5 key accepted: PASS")
    print("Persistent revocation/recovery history: PASS")
    print("SEPARATE PROCESS VERIFICATION: PASS")


def main():
    if "--verify" in sys.argv:
        verify_mode()
    else:
        initialize()


if __name__ == "__main__":
    main()
