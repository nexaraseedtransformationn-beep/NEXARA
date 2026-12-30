#!/usr/bin/env python
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "storage" / "chain.json"
NETWORK = "nexara-local-public-dev"

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()

def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def load_chain():
    if not DATA.exists():
        genesis = {
            "height": 0,
            "timestamp": 0,
            "previous_hash": "0" * 64,
            "transactions": [],
            "network": NETWORK
        }
        genesis["hash"] = digest(genesis)
        save_chain([genesis])
    chain = json.loads(DATA.read_text())
    verify_chain(chain)
    return chain

def save_chain(chain):
    DATA.parent.mkdir(parents=True, exist_ok=True)
    temp = DATA.with_suffix(".tmp")
    with open(temp, "w") as f:
        json.dump(chain, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, DATA)

def verify_chain(chain):
    if not isinstance(chain, list) or not chain:
        raise ValueError("Empty or invalid chain")
    previous = "0" * 64
    for height, block in enumerate(chain):
        check = dict(block)
        claimed = check.pop("hash", None)
        if block.get("height") != height:
            raise ValueError("Invalid block height")
        if block.get("previous_hash") != previous:
            raise ValueError("Invalid parent hash")
        if digest(check) != claimed:
            raise ValueError("Block hash mismatch")
        previous = claimed

def make_block(chain, transactions):
    previous = chain[-1]["hash"]
    block = {
        "height": len(chain),
        "timestamp": int(time.time()),
        "previous_hash": previous,
        "transactions": transactions,
        "network": NETWORK
    }
    block["hash"] = digest(block)
    return block

def rpc_result(method, params):
    chain = load_chain()
    if method == "nexara_status":
        return {
            "network": NETWORK,
            "height": len(chain) - 1,
            "latest_hash": chain[-1]["hash"],
            "chain_valid": True
        }
    if method == "nexara_getBlock":
        height = int(params.get("height", len(chain) - 1))
        if height < 0 or height >= len(chain):
            raise ValueError("Block not found")
        return chain[height]
    if method == "nexara_getBlockCount":
        return len(chain)
    if method == "nexara_verifyChain":
        verify_chain(chain)
        return {"valid": True, "blocks": len(chain)}
    raise ValueError("Unknown RPC method")

class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            return self.send_json(200, {"status": "running", "network": NETWORK})
        self.send_json(404, {"error": "Use POST /rpc"})

    def do_POST(self):
        if self.path != "/rpc":
            return self.send_json(404, {"error": "Not found"})
        try:
            request = json.loads(self.rfile.read(
                int(self.headers.get("Content-Length", "0"))
            ))
            result = rpc_result(request["method"], request.get("params", {}))
            self.send_json(200, {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": result
            })
        except Exception as exc:
            self.send_json(400, {
                "jsonrpc": "2.0",
                "id": None,
                "error": str(exc)
            })

    def log_message(self, fmt, *args):
        print("[RPC]", fmt % args)

def main():
    parser = argparse.ArgumentParser(description="NEXARA L1 Node")
    parser.add_argument("command", choices=["init", "status", "verify", "mine", "serve"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    chain = load_chain()

    if args.command == "init":
        print("NEXARA GENESIS:", chain[0]["hash"])
        print("GENESIS INITIALIZED")
    elif args.command == "status":
        print(json.dumps({
            "network": NETWORK,
            "height": len(chain) - 1,
            "latest_hash": chain[-1]["hash"],
            "blocks": len(chain)
        }, indent=2))
    elif args.command == "verify":
        verify_chain(chain)
        print("CHAIN INTEGRITY: VALID")
        print("BLOCKS:", len(chain))
    elif args.command == "mine":
        block = make_block(chain, [])
        chain.append(block)
        save_chain(chain)
        print("BLOCK CREATED:", block["height"])
        print("BLOCK HASH:", block["hash"])
    elif args.command == "serve":
        print("NEXARA RPC:", f"http://{args.host}:{args.port}/rpc")
        print("NETWORK:", NETWORK)
        ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()

if __name__ == "__main__":
    main()
