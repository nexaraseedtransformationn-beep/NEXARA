"""
NEXARA Signed Validator Voting Lab v1.1
Ed25519 authenticated validator votes.
Educational simulation only.
Not production consensus.
"""

import json
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey
)


THRESHOLD = 3


@dataclass
class Validator:
    validator_id: str
    private_key: Ed25519PrivateKey

    @property
    def public_key(self):
        return self.private_key.public_key()


def canonical_vote(vote):
    return json.dumps(
        vote,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def create_validator(validator_id):
    return Validator(
        validator_id,
        Ed25519PrivateKey.generate()
    )


def sign_vote(validator, height, round_number,
              block_hash, decision="APPROVE"):

    vote = {
        "validator": validator.validator_id,
        "height": height,
        "round": round_number,
        "block_hash": block_hash,
        "decision": decision
    }

    signature = validator.private_key.sign(
        canonical_vote(vote)
    )

    return {
        "vote": vote,
        "signature": signature
    }


def verify_vote(signed_vote, registry,
                expected_height, expected_round,
                expected_block_hash):

    vote = signed_vote["vote"]
    validator_id = vote["validator"]

    if validator_id not in registry:
        return False, "UNKNOWN VALIDATOR"

    if vote["height"] != expected_height:
        return False, "WRONG HEIGHT"

    if vote["round"] != expected_round:
        return False, "WRONG ROUND"

    if vote["block_hash"] != expected_block_hash:
        return False, "WRONG BLOCK HASH"

    if vote["decision"] != "APPROVE":
        return False, "INVALID DECISION"

    try:
        registry[validator_id].verify(
            signed_vote["signature"],
            canonical_vote(vote)
        )
    except InvalidSignature:
        return False, "INVALID SIGNATURE"

    return True, "VALID"


def verify_vote_set(signed_votes, registry,
                    height, round_number, block_hash):

    accepted = set()
    rejected = []

    for signed_vote in signed_votes:
        valid, reason = verify_vote(
            signed_vote,
            registry,
            height,
            round_number,
            block_hash
        )

        if not valid:
            rejected.append(reason)
            continue

        validator_id = signed_vote["vote"]["validator"]

        if validator_id in accepted:
            rejected.append("DUPLICATE VALIDATOR VOTE")
            continue

        accepted.add(validator_id)

    return len(accepted), rejected


def report(name, passed):
    print(
        f"{name}: {'PASS' if passed else 'FAIL'}"
    )
    if not passed:
        raise SystemExit(1)


def main():
    print("======================================")
    print(" NEXARA SIGNED VOTING LAB v1.1")
    print(" ED25519 VALIDATOR AUTHENTICATION")
    print("======================================")

    validators = {
        f"V{i}": create_validator(f"V{i}")
        for i in range(1, 5)
    }

    registry = {
        name: validator.public_key
        for name, validator in validators.items()
    }

    height = 1
    round_number = 1
    block_hash = "NEXARA-BLOCK-001-SHA256"

    print("\n=== TEST 1: AUTHENTIC VOTES ===")

    votes = [
        sign_vote(
            validator,
            height,
            round_number,
            block_hash
        )
        for validator in validators.values()
    ]

    count, rejected = verify_vote_set(
        votes, registry, height, round_number, block_hash
    )

    print(f"Accepted votes: {count}/4")
    print(f"Threshold: {THRESHOLD}")

    report(
        "Authenticated voting threshold",
        count >= THRESHOLD and not rejected
    )

    print("\n=== TEST 2: MODIFIED BLOCK HASH ===")

    altered = {
        "vote": dict(votes[0]["vote"]),
        "signature": votes[0]["signature"]
    }
    altered["vote"]["block_hash"] = "ALTERED-BLOCK"

    valid, reason = verify_vote(
        altered, registry, height,
        round_number, "ALTERED-BLOCK"
    )

    print(f"Modified vote: {reason}")
    report("Modified vote rejected", not valid)

    print("\n=== TEST 3: WRONG VALIDATOR KEY ===")

    wrong_registry = dict(registry)
    wrong_registry["V1"] = registry["V2"]

    valid, reason = verify_vote(
        votes[0], wrong_registry, height,
        round_number, block_hash
    )

    print(f"Wrong key result: {reason}")
    report("Wrong key rejected", not valid)

    print("\n=== TEST 4: REPLAY ON NEW ROUND ===")

    valid, reason = verify_vote(
        votes[0], registry, height,
        round_number + 1, block_hash
    )

    print(f"Replay result: {reason}")
    report("Old round vote rejected", not valid)

    print("\n=== TEST 5: DUPLICATE VOTE ===")

    duplicated = [votes[0], votes[0], votes[1], votes[2]]

    count, rejected = verify_vote_set(
        duplicated, registry,
        height, round_number, block_hash
    )

    print(f"Unique accepted votes: {count}")
    print(f"Rejected records: {rejected}")

    report(
        "Duplicate vote rejected",
        count == 3 and "DUPLICATE VALIDATOR VOTE" in rejected
    )

    print("\n=== TEST 6: CORRUPTED SIGNATURE ===")

    corrupted = {
        "vote": dict(votes[0]["vote"]),
        "signature": votes[0]["signature"][:-1] + b"\x00"
    }

    valid, reason = verify_vote(
        corrupted, registry, height,
        round_number, block_hash
    )

    print(f"Corrupted signature: {reason}")
    report("Corrupted signature rejected", not valid)

    print("\n======================================")
    print(" ALL SIGNED VOTING TESTS PASSED")
    print("======================================")


if __name__ == "__main__":
    main()
