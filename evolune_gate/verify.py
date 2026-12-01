"""Verify a gate attestation (DSSE envelope over an in-toto Statement).

    python -m evolune_gate.verify attestation.intoto.json --public-key <base64 ed25519>
    python -m evolune_gate.verify attestation.intoto.json --api https://api.evoluneos.com

Needs `cryptography` (pip install cryptography). The public key comes from
`GET /gate/public-key` on the Evolune instance that signed it; pass it
explicitly so a verifier never has to trust the network at verify time.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import urllib.request

from .engine import pae


def verify_envelope(envelope: dict, public_key_b64: str) -> dict:
    try:
        from cryptography.hazmat.primitives.asymmetric import ed25519
    except ImportError:  # pragma: no cover
        raise SystemExit("pip install cryptography to verify attestations")
    pub = ed25519.Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
    payload = base64.b64decode(envelope["payload"])
    message = pae(envelope["payloadType"], payload)
    for sig in envelope.get("signatures") or []:
        try:
            pub.verify(base64.b64decode(sig["sig"]), message)
            return json.loads(payload)
        except Exception:
            continue
    raise ValueError("no signature verifies under this key")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify an Evolune Gate attestation")
    ap.add_argument("file")
    ap.add_argument("--public-key", help="base64 Ed25519 public key (from GET /gate/public-key)")
    ap.add_argument("--api", help="Evolune API base URL to fetch the public key from")
    args = ap.parse_args(argv)

    with open(args.file, encoding="utf-8") as f:
        envelope = json.load(f)
    if not envelope.get("signatures"):
        print("attestation is unsigned (local mode); digest only:")
        print(hashlib.sha256(base64.b64decode(envelope["payload"])).hexdigest())
        return 2

    key = args.public_key
    if not key and args.api:
        with urllib.request.urlopen(f"{args.api.rstrip('/')}/gate/public-key", timeout=20) as r:
            key = json.load(r)["public_key_b64"]
    if not key:
        ap.error("--public-key or --api is required for a signed attestation")
    try:
        statement = verify_envelope(envelope, key)
    except ValueError as exc:
        print(f"FAILED: {exc}")
        return 1
    pred = statement.get("predicate", {})
    print("OK — signature verifies")
    print(f"  subject   {statement['subject'][0]['name']} @ {statement['subject'][0]['digest'].get('gitCommit')}")
    print(f"  agent     {pred.get('agent', {}).get('vendor_name')} (operator: {pred.get('agent', {}).get('operator')})")
    print(f"  verdict   {pred.get('verdict', {}).get('status')}")
    print(f"  policy    {pred.get('policy', {}).get('name')} [{pred.get('policy', {}).get('source')}]")
    print(f"  evaluated {pred.get('evaluatedAt')} by {pred.get('evaluator')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
