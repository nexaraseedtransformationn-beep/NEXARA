"""
NEXARA Validator Signature Lab v1.0
Ed25519 signatures using OpenSSL.
Educational simulation only.
Not production consensus.
"""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path


OPENSSL = "openssl"


def run_openssl(args):
    return subprocess.run(
        [OPENSSL] + args,
        capture_output=True,
        text=True
    )


def canonical_message(vote):
    return json.dumps(
        vote,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")


def generate_keypair(folder, validator_id):
    private_key = folder / f"{validator_id}_private.pem"
    public_key = folder / f"{validator_id}_public.pem"

    result = run_openssl([
        "genpkey",
        "-algorithm", "ED25519",
        "-out", str(private_key)
    ])

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    result = run_openssl([
        "pkey",
        "-in", str(private_key),
        "-pubout",
        "-out", str(public_key)
    ])

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    private_key.chmod(0o600)

    fingerprint = hashlib.sha256(
        public_key.read_bytes()
    ).hexdigest()

    return private_key, public_key, fingerprint


def sign_vote(private_key, message, folder, name):
    message_file = folder / f"{name}.message"
    signature_file = folder / f"{name}.signature"

    message_file.write_bytes(message)

    result = run_openssl([
        "pkeyutl",
        "-sign",
        "-inkey", str(private_key),
        "-rawin",
        "-in", str(message_file),
        "-out", str(signature_file)
    ])

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    return signature_file


def verify_vote(public_key, message, signature, folder, name):
    message_file = folder / f"{name}_verify.message"
    message_file.write_bytes(message)

    result = run_openssl([
        "pkeyutl",
        "-verify",
        "-pubin",
        "-inkey", str(public_key),
        "-rawin",
        "-in", str(message_file),
        "-sigfile", str(signature)
    ])

    return result.returncode == 0


def main():
    print("======================================")
    print(" NEXARA VALIDATOR SIGNATURE LAB v1.0")
    print(" ED25519 DIGITAL SIGNATURE")
    print("======================================")

    with tempfile.TemporaryDirectory(
        prefix="nexara_v10_"
    ) as temp:
        folder = Path(temp)

        validators = {}

        print("\n=== GENERATE VALIDATOR KEYS ===")

        for number in range(1, 5):
            validator_id = f"V{number}"

            private_key, public_key, fingerprint = (
                generate_keypair(folder, validator_id)
            )

            validators[validator_id] = {
                "private": private_key,
                "public": public_key
            }

            print(f"{validator_id}: KEY GENERATED")
            print(f"Public fingerprint: {fingerprint[:24]}...")

        vote = {
            "validator": "V1",
            "height": 1,
            "round": 1,
            "block_hash": "NEXARA-BLOCK-HASH-001",
            "decision": "APPROVE"
        }

        message = canonical_message(vote)

        print("\n=== TEST 1: VALID SIGNATURE ===")

        signatures = {}

        for validator_id in validators:
            vote_data = dict(vote)
            vote_data["validator"] = validator_id

            signatures[validator_id] = sign_vote(
                validators[validator_id]["private"],
                canonical_message(vote_data),
                folder,
                f"{validator_id}_vote"
            )

        valid_count = 0

        for validator_id in validators:
            vote_data = dict(vote)
            vote_data["validator"] = validator_id

            valid = verify_vote(
                validators[validator_id]["public"],
                canonical_message(vote_data),
                signatures[validator_id],
                folder,
                f"{validator_id}_valid"
            )

            print(
                f"{validator_id}: "
                f"{'VALID' if valid else 'INVALID'}"
            )

            if valid:
                valid_count += 1

        print(f"Valid signatures: {valid_count}/4")

        threshold = 3
        print(
            "SIMULATED VOTE THRESHOLD: "
            f"{'MET' if valid_count >= threshold else 'NOT MET'}"
        )

        print("\n=== TEST 2: TAMPERED MESSAGE ===")

        altered_vote = dict(vote)
        altered_vote["block_hash"] = "ALTERED-BLOCK-HASH"

        tampered_valid = verify_vote(
            validators["V1"]["public"],
            canonical_message(altered_vote),
            signatures["V1"],
            folder,
            "tampered_message"
        )

        print(
            "TAMPERED MESSAGE: "
            f"{'UNEXPECTEDLY VALID' if tampered_valid else 'REJECTED'}"
        )

        print("\n=== TEST 3: WRONG VALIDATOR KEY ===")

        wrong_key_valid = verify_vote(
            validators["V2"]["public"],
            canonical_message(vote),
            signatures["V1"],
            folder,
            "wrong_validator"
        )

        print(
            "WRONG KEY: "
            f"{'UNEXPECTEDLY VALID' if wrong_key_valid else 'REJECTED'}"
        )

        print("\n=== TEST 4: CORRUPTED SIGNATURE ===")

        corrupted = folder / "corrupted.signature"
        corrupted.write_bytes(
            signatures["V1"].read_bytes()[:-1] + b"\x00"
        )

        corrupted_valid = verify_vote(
            validators["V1"]["public"],
            message,
            corrupted,
            folder,
            "corrupted_signature"
        )

        print(
            "CORRUPTED SIGNATURE: "
            f"{'UNEXPECTEDLY VALID' if corrupted_valid else 'REJECTED'}"
        )

        print("\n======================================")
        print(" SIGNATURE LAB SUMMARY")
        print("======================================")
        print("Ed25519 key generation: PASS")
        print("Valid signature verification: "
              f"{'PASS' if valid_count == 4 else 'FAIL'}")
        print("Tampered message detection: "
              f"{'PASS' if not tampered_valid else 'FAIL'}")
        print("Wrong validator key detection: "
              f"{'PASS' if not wrong_key_valid else 'FAIL'}")
        print("Corrupted signature detection: "
              f"{'PASS' if not corrupted_valid else 'FAIL'}")

        all_pass = (
            valid_count == 4
            and not tampered_valid
            and not wrong_key_valid
            and not corrupted_valid
        )

        print("--------------------------------------")
        print(
            "OVERALL:",
            "ALL TESTS PASSED" if all_pass else "TEST FAILURE"
        )
        print("--------------------------------------")

        if not all_pass:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
