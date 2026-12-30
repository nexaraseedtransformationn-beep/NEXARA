"""
NEXARA Consensus Simulation Lab v0.9
SHA-256 block hashing and tamper detection.
Educational simulation only.
Not production consensus.
"""

import copy
import hashlib
import json
import os
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

STATE_FILE = Path(__file__).with_name("nexara_consensus_state_v09.json")
TEMP_FILE = STATE_FILE.with_suffix(".tmp")

GENESIS_HASH = hashlib.sha256(
    b"NEXARA-GENESIS-v0.9"
).hexdigest()


@dataclass
class Block:
    block_id: str
    parent_hash: str
    height: int
    round: int
    timestamp: int
    data: str
    pow_valid: bool
    block_hash: str = ""


@dataclass
class Validator:
    validator_id: str
    online: bool = True


def calculate_hash(block):
    header = {
        "block_id": block.block_id,
        "parent_hash": block.parent_hash,
        "height": block.height,
        "round": block.round,
        "timestamp": block.timestamp,
        "data": block.data,
        "pow_valid": block.pow_valid
    }

    encoded = json.dumps(
        header,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def create_block(block_id, parent_hash, height, round_number,
                 timestamp, data, pow_valid=True):
    block = Block(
        block_id=block_id,
        parent_hash=parent_hash,
        height=height,
        round=round_number,
        timestamp=timestamp,
        data=data,
        pow_valid=pow_valid
    )
    block.block_hash = calculate_hash(block)
    return block


def save_state(ledger, finalized, chain):
    data = {
        "version": 3,
        "votes": [
            {
                "validator": validator,
                "height": height,
                "round": round_number,
                "block": block_id
            }
            for (validator, height, round_number), block_id
            in sorted(ledger.items())
        ],
        "finalized": {
            str(height): block_id
            for height, block_id in sorted(finalized.items())
        },
        "chain": {
            str(height): item
            for height, item in sorted(chain.items())
        }
    }

    with open(TEMP_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())

    os.replace(TEMP_FILE, STATE_FILE)


def load_state():
    if not STATE_FILE.exists():
        return {}, {}, {}

    with open(STATE_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    if data.get("version") != 3:
        raise ValueError("Unsupported storage version")

    ledger = {}
    for item in data.get("votes", []):
        key = (
            item["validator"],
            int(item["height"]),
            int(item["round"])
        )
        if key in ledger:
            raise ValueError("Duplicate vote record")
        ledger[key] = item["block"]

    finalized = {
        int(height): block_id
        for height, block_id in data.get("finalized", {}).items()
    }

    chain = {
        int(height): item
        for height, item in data.get("chain", {}).items()
    }

    verify_chain(chain, finalized)
    return ledger, finalized, chain


def verify_chain(chain, finalized):
    heights = sorted(chain)

    if heights != list(range(1, len(heights) + 1)):
        raise ValueError("Invalid blockchain height sequence")

    for height in heights:
        item = chain[height]

        if finalized.get(height) != item["block_id"]:
            raise ValueError("Finality record mismatch")

        expected_parent = (
            GENESIS_HASH if height == 1
            else chain[height - 1]["block_hash"]
        )

        if item["parent_hash"] != expected_parent:
            raise ValueError(
                f"Parent hash mismatch at height {height}"
            )

        block = Block(**item)
        calculated = calculate_hash(block)

        if calculated != item["block_hash"]:
            raise ValueError(
                f"BLOCK HASH MISMATCH at height {height}"
            )

    if set(finalized) != set(chain):
        raise ValueError("Finality and chain heights disagree")

    return True


def evaluate_candidate(block, validators, votes, threshold,
                       ledger, finalized, chain):
    print(f"\nCandidate: {block.block_id}")
    print(f"Height: {block.height}")
    print(f"Parent hash: {block.parent_hash[:16]}...")
    print(f"Block hash: {block.block_hash[:16]}...")

    if block.height < 1 or block.round < 1:
        print("REJECTED: invalid height or round")
        return False

    if not block.pow_valid:
        print("REJECTED: invalid PoW")
        return False

    if calculate_hash(block) != block.block_hash:
        print("REJECTED: invalid block hash")
        return False

    if len(votes) != len(set(votes)):
        print("REJECTED: duplicate votes")
        return False

    online = {
        v.validator_id for v in validators if v.online
    }

    if not set(votes).issubset(online):
        print("REJECTED: unknown or offline validator")
        return False

    locked = finalized.get(block.height)
    if locked is not None:
        if locked != block.block_id:
            print(f"REJECTED: height locked to {locked}")
            return False
        print("ALREADY FINALIZED")
        return True

    expected_height = len(chain) + 1
    if block.height != expected_height:
        print(f"REJECTED: expected height {expected_height}")
        return False

    expected_parent = (
        GENESIS_HASH if block.height == 1
        else chain[block.height - 1]["block_hash"]
    )

    if block.parent_hash != expected_parent:
        print("REJECTED: invalid parent hash")
        return False

    for validator in votes:
        key = (validator, block.height, block.round)
        previous = ledger.get(key)

        if previous is not None and previous != block.block_id:
            print(f"REJECTED: DOUBLE-VOTE by {validator}")
            return False

    for validator in votes:
        key = (validator, block.height, block.round)
        ledger[key] = block.block_id

    save_state(ledger, finalized, chain)

    count = sum(
        1 for (validator, height, round_number), block_id
        in ledger.items()
        if height == block.height
        and round_number == block.round
        and block_id == block.block_id
    )

    print(f"Recorded votes: {count}/{threshold}")

    if count < threshold:
        print("NOT FINAL: insufficient votes")
        return False

    finalized[block.height] = block.block_id
    chain[block.height] = asdict(block)

    verify_chain(chain, finalized)
    save_state(ledger, finalized, chain)

    print("FINALITY CONDITION MET")
    print("BLOCK HASH: VALID")
    print("PARENT HASH: VALID")
    return True


def tamper_test(chain, finalized):
    print("\nTEST: Tamper detection")

    altered_chain = copy.deepcopy(chain)

    if not altered_chain:
        print("SKIPPED: no finalized blocks")
        return

    height = max(altered_chain)
    altered_chain[height]["data"] += "-ALTERED"

    try:
        verify_chain(altered_chain, finalized)
        print("ERROR: tampering was not detected")
    except ValueError as error:
        print(f"TAMPERING DETECTED: {error}")


def verify_storage():
    ledger, finalized, chain = load_state()

    print("===================================")
    print(" NEXARA HASH VERIFICATION v0.9")
    print("===================================")

    print(f"Vote records: {len(ledger)}")
    print(f"Finalized blocks: {len(finalized)}")

    for height in sorted(chain):
        item = chain[height]
        print(f"\nHeight: {height}")
        print(f"Block: {item['block_id']}")
        print(f"Parent hash: {item['parent_hash']}")
        print(f"Block hash: {item['block_hash']}")

    verify_chain(chain, finalized)

    print("\nCHAIN INTEGRITY: VALID")
    print("ALL BLOCK HASHES: VALID")
    print("PERSISTENT STORAGE: LOADED")


def run_lab():
    validators = [Validator(f"V{i}") for i in range(1, 5)]
    threshold = 3

    ledger, finalized, chain = load_state()

    print("===================================")
    print(" NEXARA CONSENSUS LAB v0.9")
    print(" SHA-256 BLOCK HASHING")
    print("===================================")

    parent = (
        GENESIS_HASH if not chain
        else chain[max(chain)]["block_hash"]
    )
    height = len(chain) + 1

    tests = [
        ("TEST 1: First block",
         create_block(
             "BLOCK-001", parent, height, 1,
             1001, "NEXARA genesis child"
         ),
         ["V1", "V2", "V3"]),

    ]

    for name, block, votes in tests:
        print(f"\n{name}")
        evaluate_candidate(
            block, validators, votes, threshold,
            ledger, finalized, chain
        )

    # Build the next three blocks in order.
    for number in range(2, 5):
        next_height = len(chain) + 1
        parent = chain[max(chain)]["block_hash"]

        block = create_block(
            f"BLOCK-{number:03d}",
            parent,
            next_height,
            1,
            1000 + number,
            f"NEXARA test data {number}"
        )

        print(f"\nTEST {number}: Linked block")
        evaluate_candidate(
            block, validators, ["V1", "V2", "V3"],
            threshold, ledger, finalized, chain
        )

    # Test a false parent hash.
    next_height = len(chain) + 1
    bad = create_block(
        "BLOCK-BAD-PARENT",
        "0" * 64,
        next_height,
        1,
        2000,
        "Invalid parent test"
    )

    print("\nTEST 5: Invalid parent hash")
    evaluate_candidate(
        bad, validators, ["V1", "V2", "V3"],
        threshold, ledger, finalized, chain
    )

    # Test invalid proof-of-work flag.
    parent = chain[max(chain)]["block_hash"]
    bad_pow = create_block(
        "BLOCK-BAD-POW",
        parent,
        next_height,
        1,
        2001,
        "Invalid PoW test",
        False
    )

    print("\nTEST 6: Invalid PoW")
    evaluate_candidate(
        bad_pow, validators, ["V1", "V2", "V3"],
        threshold, ledger, finalized, chain
    )

    tamper_test(chain, finalized)

    print("\nSIMULATION COMPLETED")
    print(f"Chain height: {len(chain)}")
    print(f"Vote records: {len(ledger)}")
    print(f"Storage: {STATE_FILE}")


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify_storage()
    else:
        if "--reset" in sys.argv:
            if STATE_FILE.exists():
                STATE_FILE.unlink()
            if TEMP_FILE.exists():
                TEMP_FILE.unlink()
            print("v0.9 state reset")

        run_lab()
