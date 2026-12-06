"""Canonical JSON serialization, SHA-256 hashing and stable record ordering.

Requirements 4.13 and 7.5. Output is byte-stable: sorted keys, compact
separators, UTF-8, ``allow_nan=False`` and a single trailing ``\\n``.
Files are always written in binary mode so Windows never converts ``\\n``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

__all__ = [
    "canonical_dumps",
    "canonical_text",
    "write_canonical",
    "sha256_bytes",
    "sha256_file",
    "execution_key",
    "observation_key",
    "state_key",
    "sort_executions",
    "sort_observations",
    "sort_evaluation_states",
    "conflict_tiebreak_key",
    "sort_conflict_group",
]


def canonical_dumps(obj: Any) -> bytes:
    """Serialize ``obj`` to canonical UTF-8 JSON bytes ending in ``\\n``.

    Raises ``ValueError`` if a NaN or infinite float is present.
    """
    text = json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return text.encode("utf-8") + b"\n"


def canonical_text(obj: Any) -> str:
    """Canonical JSON text without the trailing newline (for tie-breaks)."""
    return canonical_dumps(obj)[:-1].decode("utf-8")


def write_canonical(path: str | Path, obj: Any) -> bytes:
    """Write canonical bytes in binary mode and return them."""
    data = canonical_dumps(obj)
    with open(path, "wb") as fh:
        fh.write(data)
    return data


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _get(record: Any, name: str) -> Any:
    if isinstance(record, Mapping):
        return record[name]
    return getattr(record, name)


def execution_key(record: Any) -> str:
    return _get(record, "execution_id")


def observation_key(record: Any) -> tuple:
    """(execution_id, property_id, observed_at, seq), then value text as a final stable tie-break."""
    return (
        _get(record, "execution_id"),
        _get(record, "property_id"),
        _get(record, "observed_at"),
        _get(record, "seq"),
        canonical_text(_get(record, "value")),
    )


def state_key(record: Any) -> str:
    return _get(record, "state_id")


def _sorted(records: Iterable[Any], key: Callable[[Any], Any]) -> list:
    return sorted(records, key=key)


def sort_executions(records: Iterable[Any]) -> list:
    return _sorted(records, execution_key)


def sort_observations(records: Iterable[Any]) -> list:
    return _sorted(records, observation_key)


def sort_evaluation_states(records: Iterable[Any]) -> list:
    return _sorted(records, state_key)


def conflict_tiebreak_key(record: Any) -> tuple:
    """Order within one (execution_id, property_id) group: observed time,
    generation sequence number, canonical JSON text of the value."""
    return (
        _get(record, "observed_at"),
        _get(record, "seq"),
        canonical_text(_get(record, "value")),
    )


def sort_conflict_group(records: Iterable[Any]) -> list:
    return _sorted(records, conflict_tiebreak_key)
