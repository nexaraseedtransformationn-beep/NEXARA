# NEXARA TRANSACTION FORMAT & STATE MODEL

Version: 0.1
Status: ARCHITECTURE DRAFT

## 1. Purpose

Define how NEXARA transactions are created, authorized,
validated, propagated, recorded, and applied to blockchain state.

Core objectives:
- Prevent unauthorized transfers.
- Prevent double-spending.
- Ensure deterministic state transitions.
- Maintain independent transaction verification.
- Protect network consistency.

## 2. Transaction Architecture

A transaction represents an authorized request
to change the blockchain state.

Planned transaction categories:
- Native asset transfer.
- Fee payment.
- Protocol-defined operations.
- Future smart contract operations (not yet approved).

## 3. Transaction Data Structure

Proposed fields:

- version
- network_id
- chain_id
- transaction_type
- sender
- recipient
- amount
- fee
- nonce
- expiration
- public_key
- signature

Final encoding and field sizes: UNDECIDED.

All transaction fields must have deterministic encoding.

## 4. Transaction Authorization

A valid transaction must:

1. Have a valid structure.
2. Identify its intended network.
3. Identify the sender.
4. Contain an authorized signature.
5. Match the sender's public-key ownership.
6. Contain valid numerical values.
7. Satisfy nonce rules.
8. Satisfy balance and fee requirements.
9. Pass all protocol validation rules.

Invalid transactions must be rejected.

## 5. Balance Model

Two candidate models require evaluation:

A. UTXO Model
- Funds are represented by unspent transaction outputs.
- Each output can be spent only once.
- Inputs must reference valid unspent outputs.

B. Account Model
- Each account maintains a balance and transaction nonce.
- Transactions update account state.
- Nonce rules prevent transaction replay.

Final balance model: UNDECIDED.

Selection must consider security, scalability,
storage, privacy, and implementation complexity.

## 6. Nonce and Replay Protection

Requirements:
- Transactions must be uniquely ordered per sender
  where required by the selected state model.
- Previously processed transactions must not be
  accepted again as new transactions.
- Network identifiers must prevent cross-network replay.
- Invalid or stale transaction sequences must be rejected.
- Nonce validation must be deterministic.

Final nonce design: UNDECIDED.

## 7. Double-Spending Protection

The protocol must ensure:
- The same funds cannot be spent twice.
- Conflicting transactions cannot both consume
  the same available funds.
- Nodes independently verify transaction validity.
- Block execution follows deterministic ordering.
- Conflicts are resolved by consensus rules.

No operator may manually override these rules.

## 8. Transaction Fees

A transaction may require a network fee.

The protocol must define:
- Fee calculation.
- Minimum fee policy, if applicable.
- Fee collection.
- Fee distribution or burning.
- Protection against fee manipulation.
- Rules for invalid transactions.

Fee policy: UNDECIDED.

No fixed fee or revenue model is approved yet.

## 9. Transaction Pool

Nodes may maintain a local transaction pool.

Requirements:
- Validate before admission.
- Reject malformed transactions.
- Detect conflicting transactions.
- Limit memory and network resource usage.
- Apply deterministic replacement rules.
- Remove confirmed or expired transactions.
- Never treat pool acceptance as transaction finality.

## 10. State Transition

Each accepted block applies transactions
through deterministic state transition rules.

Conceptual process:

1. Verify block structure.
2. Verify consensus requirements.
3. Load the correct previous state.
4. Validate transactions in block order.
5. Apply authorized state changes.
6. Calculate resulting state commitment.
7. Commit the new state only if all rules pass.

Invalid state transitions must invalidate the block.

## 11. Atomicity and Consistency

- A transaction must not partially apply.
- Failed execution must follow explicit protocol rules.
- All honest nodes must calculate the same resulting state.
- State changes must be reproducible.
- Database corruption must not silently alter consensus state.

## 12. Storage Requirements

Planned data:
- Confirmed transactions.
- Transaction identifiers.
- Account or UTXO state.
- Block references.
- State commitments.
- Transaction status and history.

Storage engine: UNDECIDED.

## 13. Security Requirements

- Signature verification.
- Replay protection.
- Double-spending prevention.
- Integer overflow protection.
- Invalid amount rejection.
- Malformed input rejection.
- Resource exhaustion protection.
- Deterministic execution.
- Independent state verification.

Floating-point arithmetic must not be used
for consensus-critical monetary calculations.

## 14. Decision Status

APPROVED:
- Independent transaction verification.
- Deterministic state transition requirement.
- Double-spending prevention.
- Replay protection requirement.
- No unauthorized balance creation.

PROPOSED:
- Transaction fields.
- Local transaction pool.
- Explicit expiration handling.
- Atomic transaction application.

UNDECIDED:
- UTXO or account model.
- Transaction encoding.
- Nonce design.
- Fee policy.
- Native asset precision.
- Storage engine.
- Transaction ordering rules.
- Smart contract support.

No production transaction implementation is
authorized by this document.

