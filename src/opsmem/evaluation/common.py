"""Shared constants and helpers for the M3 evaluation package (no Oracle access).

Canonical JSON line encoding, SHA-256 helpers, a deterministic gzip writer and
the Predictions_Hash. Encoding and hashing reuse ``opsmem.fixtures.canonical_json``.
"""

from __future__ import annotations

import gzip
import io
import json
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from opsmem.fixtures.canonical_json import (
    canonical_dumps,
    sha256_bytes,
    sha256_file,
)

__all__ = [
    "CONDITIONS",
    "ARMS",
    "EXIT_OK",
    "EXIT_USAGE",
    "EXIT_INTEGRITY",
    "EXIT_DETECTOR_OR_FIXTURE",
    "GZIP_LEVEL",
    "canonical_line",
    "sha256_bytes",
    "sha256_file",
    "gzip_jsonl_bytes",
    "write_gzip_jsonl",
    "read_gzip_jsonl",
    "predictions_hash",
    "predictions_hash_of_files",
]

CONDITIONS: tuple[str, ...] = ("main", "corrupt", "sparse")
ARMS: tuple[str, ...] = ("A", "B", "C_full", "C_matched", "C-prime", "H0")

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_INTEGRITY = 3
EXIT_DETECTOR_OR_FIXTURE = 4

GZIP_LEVEL = 6


def canonical_line(obj: Any) -> bytes:
    """One canonical JSON line: sorted keys, compact, UTF-8, LF, no NaN."""
    return canonical_dumps(obj)


def gzip_jsonl_bytes(objs: Iterable[Any]) -> bytes:
    """Gzip canonical JSON Lines with a zero header time and no file name.

    The result depends only on the objects, so equal input gives equal bytes.
    """
    payload = b"".join(canonical_line(o) for o in objs)
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, compresslevel=GZIP_LEVEL, mtime=0) as gz:
        gz.write(payload)
    return buf.getvalue()


def write_gzip_jsonl(path: str | Path, objs: Iterable[Any]) -> bytes:
    """Write ``objs`` as deterministic gzip JSON Lines (binary mode); return the bytes."""
    data = gzip_jsonl_bytes(objs)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "wb") as fh:
        fh.write(data)
    return data


def read_gzip_jsonl(path: str | Path) -> Iterator[Any]:
    """Yield the decoded JSON objects of a gzip JSON Lines file."""
    with gzip.open(path, "rb") as gz:
        for raw in gz:
            raw = raw.strip()
            if raw:
                yield json.loads(raw.decode("utf-8"))


def predictions_hash(pairs: Mapping[str, str] | Iterable[tuple[str, str]]) -> str:
    """SHA-256 over the canonical JSON of the sorted (relative path, file SHA-256) pairs.

    Independent of listing order. Paths are compared as given (use ``/``).
    """
    items = pairs.items() if isinstance(pairs, Mapping) else pairs
    ordered = sorted([str(p), str(h)] for p, h in items)
    return sha256_bytes(canonical_dumps(ordered))


def predictions_hash_of_files(files: Mapping[str, bytes]) -> str:
    """Predictions_Hash of in-memory files given as ``{relative path: bytes}``."""
    return predictions_hash({p: sha256_bytes(b) for p, b in files.items()})
