"""
NEXARA Validator Onboarding Lab v1.7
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

STORE = Path.home() / ".nexara/validator_onboarding_v17"
BASE_FILE = STORE / "base_state.json"
STATE_FILE = STORE / "membership_state.json"
ANCHOR_FILE = STORE / "base_anchor.sha256"
KEY_FILE = STORE / "V5.pem"
BACKUP_FILE = STORE / "V5.backup.pem"

THRESHOLD = 3
NEW_VALIDATOR = "V5"


def canonical(data):
    return json.dumps(
        data, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(public_pem):
    return hashlib.sha256(public_pem.encode("ascii")).hexdigest()


def public_pem(private_key):
    return private_key.public_key().public_bytes(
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


def make_proposal(state, new_public):
    return {
        "network": state["network"],
        "sequence": state["sequence"] + 1,
        "previous_state_hash": digest(canonical(state)),
        "action": "VALIDATOR_ONBOARD",
        "target": NEW_VALIDATOR,
        "new_key_fingerprint": fingerprint(new_public)
    }


def approval_message(proposal):
    return canonical(proposal)


def possession_message(proposal):
    return canonical({
        "network": proposal["network"],
        "validator": proposal["target"],
        "sequence": proposal["sequence"],
        "fingerprint": proposal["new_key_fingerprint"],
        "purpose": "NEXARA-ONBOARDING-PROOF"
    })


def verify_onboarding(base, saved):
    if saved.get("network") != base.get("network"):
        return False, "WRONG NETWORK"

    if saved.get("sequence") != base.get("sequence") + 1:
        return False, "INVALID SEQUENCE"

    if len(saved.get("events", [])) != len(base.get("events", [])) + 1:
        return False, "INVALID EVENT COUNT"

    event = saved["events"][-1]
    proposal = event["proposal"]

    if proposal.get("action") != "VALIDATOR_ONBOARD":
        return False, "INVALID ACTION"

    if proposal.get("target") != NEW_VALIDATOR:
        return False, "INVALID TARGET"

    if proposal.get("sequence") != saved["sequence"]:
        return False, "INVALID SEQUENCE"

    if proposal.get("previous_state_hash") != digest(canonical(base)):
        return False, "INVALID BASE STATE"

    if NEW_VALIDATOR in base["members"]:
        return False, "IDENTITY ALREADY EXISTS"

    new_public = event["new_public_key_pem"]

    if fingerprint(new_public) != proposal["new_key_fingerprint"]:
        return False, "FINGERPRINT MISMATCH"

    if NEW_VALIDATOR not in saved["members"]:
        return False, "NEW MEMBER MISSING"

    if saved["members"][NEW_VALIDATOR] != {
        "public_key_pem": new_public,
        "active": True
    }:
        return False, "MEMBER STATE MISMATCH"

    approvals = event["approval_signatures"]
    accepted = set()

    if len(approvals) < THRESHOLD:
        return False, "INSUFFICIENT APPROVALS"

    for item in approvals:
        signer = item["signer"]

        if signer not in base["members"]:
            return False, "UNKNOWN SIGNER"

        if not base["members"][signer]["active"]:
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
            base["members"][signer]["public_key_pem"],
            signature, approval_message(proposal)
        ):
            return False, "INVALID SIGNATURE"

        accepted.add(signer)

    if len(accepted) < THRESHOLD:
        return False, "INSUFFICIENT APPROVALS"

    try:
        key = serialization.load_pem_public_key(
            new_public.encode("ascii")
        )
        if not isinstance(key, Ed25519PublicKey):
            return False, "UNSUPPORTED KEY"

        proof = base64.b64decode(
            event["proof_of_possession"], validate=True
        )
        key.verify(proof, possession_message(proposal))
    except Exception:
        return False, "INVALID PROOF OF POSSESSION"

    payload = {
        "proposal": proposal,
        "approval_signatures": approvals,
        "new_public_key_pem": new_public,
        "proof_of_possession": event["proof_of_possession"]
    }

    if event["event_hash"] != digest(canonical(payload)):
        return False, "EVENT HASH MISMATCH"

    if saved["events"][:-1] != base["events"]:
        return False, "BASE HISTORY MISMATCH"

    for member in base["members"]:
        if saved["members"].get(member) != base["members"][member]:
            return False, "EXISTING MEMBER CHANGED"

    return True, "VALID"


def initialize():
    if STATE_FILE.exists() or KEY_FILE.exists():
        raise SystemExit(
            "v1.7 already initialized. Refusing to overwrite."
        )

    v16_state = json.loads(v16.STATE_FILE.read_text())
    registry = json.loads(v16.REGISTRY_FILE.read_text())

    valid, reason = v16.validate_full_history(registry, v16_state)
    if not valid:
        raise SystemExit("v1.6 history invalid: " + reason)

    if NEW_VALIDATOR in v16_state["members"]:
        raise SystemExit("V5 already exists.")

    password = getpass.getpass("Lab key password: ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")

    old_keys = v16.load_old_keys(password)
    rotated_v1 = v16.load_encrypted_key(v16.KEY_FILE, password)
    old_keys["V1"] = rotated_v1

    new_key = Ed25519PrivateKey.generate()
    new_public = public_pem(new_key)
    proposal = make_proposal(v16_state, new_public)

    signer_ids = ["V1", "V2", "V3"]
    approvals = [
        {
            "signer": signer,
            "signature": base64.b64encode(
                old_keys[signer].sign(approval_message(proposal))
            ).decode("ascii")
        }
        for signer in signer_ids
    ]

    proof = base64.b64encode(
        new_key.sign(possession_message(proposal))
    ).decode("ascii")

    STORE.mkdir(parents=True, exist_ok=True)
    os.chmod(STORE, 0o700)

    atomic_write(BASE_FILE, canonical(v16_state))
    atomic_write(
        ANCHOR_FILE,
        (digest(canonical(v16_state)) + "\n").encode()
    )

    saved = json.loads(json.dumps(v16_state))
    saved["members"][NEW_VALIDATOR] = {
        "public_key_pem": new_public,
        "active": True
    }
    saved["sequence"] += 1

    payload = {
        "proposal": proposal,
        "approval_signatures": approvals,
        "new_public_key_pem": new_public,
        "proof_of_possession": proof
    }

    event = dict(payload)
    event["event_hash"] = digest(canonical(payload))
    saved["events"].append(event)

    valid, reason = verify_onboarding(v16_state, saved)
    if not valid:
        raise SystemExit("Onboarding rejected: " + reason)

    save_key(new_key, password, KEY_FILE)
    atomic_write(BACKUP_FILE, KEY_FILE.read_bytes())
    atomic_write(STATE_FILE, canonical(saved))

    print("V5 key generated: PASS")
    print("Proof of possession: PASS")
    print("Three-validator authorization: PASS")
    print("V5 onboarding: PASS")
    print("Persistent state saved: PASS")
    print("Sequence:", saved["sequence"])
    print("Active validators:",
          sum(1 for m in saved["members"].values() if m["active"]))


def verify_mode():
    if not all(p.exists() for p in (
        BASE_FILE, STATE_FILE, ANCHOR_FILE, BACKUP_FILE
    )):
        raise SystemExit("v1.7 saved files incomplete.")

    base = json.loads(BASE_FILE.read_text())
    saved = json.loads(STATE_FILE.read_text())
    anchor = ANCHOR_FILE.read_text().strip()

    if digest(canonical(base)) != anchor:
        raise SystemExit("Base anchor mismatch.")

    valid, reason = verify_onboarding(base, saved)
    print("Onboarding verification:", reason)
    if not valid:
        raise SystemExit(1)

    password = getpass.getpass("Lab key password: ")
    recovered = load_key(BACKUP_FILE, password)

    recovered_public = public_pem(recovered)
    expected = saved["members"][NEW_VALIDATOR]["public_key_pem"]

    if recovered_public != expected:
        raise SystemExit("V5 backup key mismatch.")

    print("V5 backup recovery: PASS")
    print("V5 identity verification: PASS")
    print("Persistent onboarding history: PASS")
    print("SEPARATE PROCESS VERIFICATION: PASS")


def main():
    if "--verify" in sys.argv:
        verify_mode()
    else:
        initialize()


if __name__ == "__main__":
    main()
