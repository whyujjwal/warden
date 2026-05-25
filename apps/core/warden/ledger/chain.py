import hashlib
import json
from typing import Any

GENESIS_HASH = "0" * 64


def canonical_json(data: dict[str, Any]) -> str:
    """Deterministic JSON serialization for hash-chain integrity."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_event_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    """SHA-256 hash of previous hash + canonical payload."""
    content = f"{prev_hash}{canonical_json(payload)}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def verify_chain(events: list[tuple[str, str, dict[str, Any]]]) -> bool:
    """
    Verify a sequence of (prev_hash, hash, payload) tuples.
    Returns True if the chain is intact.
    """
    expected_prev = GENESIS_HASH
    for prev_hash, event_hash, payload in events:
        if prev_hash != expected_prev:
            return False
        computed = compute_event_hash(prev_hash, payload)
        if computed != event_hash:
            return False
        expected_prev = event_hash
    return True
