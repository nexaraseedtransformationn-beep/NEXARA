# NEXARA CRYPTOGRAPHIC ARCHITECTURE

Version: 0.1
Status: ARCHITECTURE DRAFT

## 1. Purpose

Define the cryptographic foundation for NEXARA Layer 1.

Cryptography must protect:
- Transaction authenticity.
- Ledger integrity.
- Ownership authorization.
- Block integrity.
- Network communication.
- Future cryptographic migration.

## 2. Cryptographic Principles

- No unauthorized transaction signing.
- No hidden master key or universal backdoor.
- Private keys must remain under owner control.
- All critical verification must be independently reproducible.
- Cryptographic algorithms must be replaceable through transparent protocol rules.
- No algorithm is considered unbreakable.

## 3. Hash Function

Required properties:
- Collision resistance.
- Preimage resistance.
- Deterministic output.
- Defined input encoding.
- Domain separation between different uses.

Candidates for evaluation:
- SHA-256.
- SHA3-256.
- BLAKE3.

Final hash algorithm: UNDECIDED.

## 4. Public-Key Cryptography

Required capabilities:
- Private-key generation.
- Public-key derivation.
- Signature creation.
- Signature verification.
- Secure key storage and backup.

Signature candidates:
- Ed25519.
- ECDSA over secp256k1.
- ML-DSA for post-quantum research.

Final signature algorithm: UNDECIDED.

## 5. Private-Key Protection

Requirements:
- Private keys must never be transmitted in plaintext.
- Wallet software must not expose secret keys through logs.
- Key generation must use a cryptographically secure random source.
- Encrypted backups should be supported.
- Recovery procedures must not create a hidden authority.
- Hardware-backed protection may be supported when available.

## 6. Public Keys and Addresses

Planned process:

1. Generate private key.
2. Derive public key.
3. Encode public key using a defined format.
4. Derive address using a specified cryptographic construction.
5. Include network identification to prevent cross-network confusion.

Address format: UNDECIDED.

## 7. Digital Signatures

A transaction authorization must:
- Sign a canonical transaction representation.
- Bind the signature to the intended network.
- Bind authorization to the transaction contents.
- Reject invalid signatures.
- Prevent replay across incompatible networks.

Signature encoding and transaction signing format: UNDECIDED.

## 8. Merkle Structures

Research requirements:
- Efficient transaction inclusion proofs.
- Deterministic tree construction.
- Unambiguous leaf and node encoding.
- Block commitment verification.

Merkle construction: UNDECIDED.

## 9. Key and Algorithm Lifecycle

The protocol must define:
- Key creation.
- Key rotation.
- Key revocation where supported.
- Wallet backup and recovery.
- Algorithm deprecation.
- Safe migration to replacement algorithms.

## 10. Post-Quantum Readiness

NEXARA should evaluate standardized post-quantum cryptography.

Research candidate:
- ML-DSA for digital signatures.

Requirements:
- Assess larger keys and signatures.
- Measure bandwidth and storage costs.
- Plan cryptographic agility.
- Avoid claiming quantum resistance before testing.

## 11. Implementation Security

- Use reviewed cryptographic libraries during prototyping.
- Never invent custom cryptographic primitives.
- Test against known vectors.
- Test malformed and adversarial inputs.
- Require independent security review before mainnet.
- Keep secret material out of source code and logs.

## 12. Decision Status

APPROVED:
- Private-key ownership protection as a design requirement.
- Independent signature verification.
- No hidden master key or universal backdoor.
- Cryptographic agility as a requirement.

PROPOSED:
- SHA-256, SHA3-256, and BLAKE3 evaluation.
- Ed25519, secp256k1, and ML-DSA evaluation.
- Merkle-based transaction proofs.

UNDECIDED:
- Final hash function.
- Final signature algorithm.
- Address construction.
- Key derivation and wallet format.
- Merkle tree construction.
- Post-quantum migration design.

No production cryptographic implementation is authorized by this document.
