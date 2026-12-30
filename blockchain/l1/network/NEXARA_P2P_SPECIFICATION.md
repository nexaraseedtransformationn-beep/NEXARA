# NEXARA P2P NETWORK SPECIFICATION

Version: 0.1
Status: ARCHITECTURE DRAFT

## 1. Purpose

Design a public, permissionless peer-to-peer network
for the NEXARA Layer 1 blockchain.

No central server is required for normal network operation.

## 2. Node Architecture

Planned node capabilities:

- Full Node: independently verifies blocks and transactions.
- Archive Node: retains historical blockchain data.
- Validator Node: participates in the selected consensus.
- Miner Node: performs work if required by consensus.
- Light Client: verifies selected data with reduced storage.

Final node roles depend on protocol design.

## 3. Peer-to-Peer Principles

- Decentralized peer communication.
- No mandatory central coordinator.
- Independent peer discovery.
- Multiple network connections.
- Automatic peer reconnection.
- Network-wide transaction propagation.
- Block propagation and synchronization.

## 4. Peer Discovery

Candidate mechanisms:

- Bootstrap nodes.
- Peer exchange.
- DNS seed discovery.
- Optional decentralized discovery.

Bootstrap nodes assist initial connection.
They must not control consensus or transaction validity.

## 5. Connection Handshake

A connection must establish:

1. Protocol identification.
2. Software and protocol version.
3. Network identifier.
4. Chain identifier.
5. Peer identity.
6. Capability negotiation.
7. Connection authentication where applicable.

Incompatible networks must be rejected.

## 6. Network Messages

Planned message categories:

- VERSION
- VERACK
- PING
- PONG
- GET_PEERS
- PEERS
- GET_HEADERS
- HEADERS
- GET_BLOCK
- BLOCK
- GET_TRANSACTIONS
- TRANSACTIONS
- DISCONNECT

Final message encoding remains undecided.

## 7. Block Propagation

- Nodes announce newly received blocks.
- Peers request missing block data.
- Nodes independently validate received blocks.
- Invalid blocks must be rejected.
- Duplicate propagation must be controlled.

## 8. Transaction Propagation

- Nodes receive candidate transactions.
- Transaction signatures are verified.
- Invalid transactions are rejected.
- Valid transactions may enter a local transaction pool.
- Transactions are propagated to connected peers.
- Double-spend conflicts are resolved by protocol rules.

## 9. Synchronization

Planned synchronization stages:

1. Network handshake.
2. Chain identification.
3. Header synchronization.
4. Block retrieval.
5. Independent block verification.
6. State verification.
7. Continuous synchronization.

Fast synchronization must not bypass consensus validation.

## 10. Network Security

Required protections:

- Sybil resistance.
- Eclipse attack mitigation.
- Peer rate limiting.
- Message size limits.
- Connection limits.
- Replay protection.
- Malformed message rejection.
- Resource exhaustion protection.
- Secure peer scoring and banning.
- Protocol downgrade protection.

Peer reputation must never replace consensus validation.

## 11. Network Transport

Candidates:
- TCP with authenticated encryption.
- QUIC with authenticated encryption.

Final transport selection: UNDECIDED.

## 12. Network Independence

- No single server may control the network.
- Bootstrap infrastructure must be replaceable.
- Nodes must independently verify consensus.
- Network partitions must not authorize invalid state changes.
- Protocol upgrades must follow transparent rules.

## 13. Decision Status

APPROVED:
- Public permissionless network.
- Independent verification.
- No central authority over consensus.

PROPOSED:
- Full, archive, validator, miner, and light node capabilities.
- Peer discovery and message categories.

UNDECIDED:
- Transport protocol.
- Peer identity format.
- Message serialization.
- Port assignments.
- Discovery protocol.
- Consensus-specific node requirements.

No production network implementation is authorized by this document.
