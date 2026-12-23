"""One way to turn data into bytes, so hashes and replays agree on every machine."""

from __future__ import annotations

import hashlib
import json
from typing import Any

# JSON-shaped data. Values are validated at the boundary by `canonical_json`.
type JsonValue = Any
type JsonObject = dict[str, JsonValue]


def canonical_json(value: JsonValue) -> str:
    """Sorted keys, no spaces, UTF-8, and no NaN or infinity."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def content_hash(value: JsonValue) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode()).hexdigest()
