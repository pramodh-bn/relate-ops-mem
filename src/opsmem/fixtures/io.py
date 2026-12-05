"""Validated fixture reader and writer (Requirements 7.2, 7.3, 7.14).

``write_fixture`` validates against a packaged JSON Schema (Draft 2020-12,
with format checking) and writes canonical bytes atomically. On validation
failure nothing is written and no partial file remains.
"""

from __future__ import annotations

import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .canonical_json import canonical_dumps

__all__ = ["SchemaValidationError", "load_schema", "write_fixture", "read_fixture"]

SCHEMA_DIR = Path(__file__).parent / "schemas"


class SchemaValidationError(Exception):
    """A fixture object failed schema validation."""

    def __init__(self, path: str | Path, schema_path: str, message: str, schema_name: str = ""):
        self.path = str(path)
        self.schema_path = schema_path
        self.message = message
        self.schema_name = schema_name
        super().__init__(
            f"{self.path}: schema {schema_name or '?'} violated at {schema_path}: {message}"
        )


def _schema_file(name: str) -> Path:
    base = name[: -len(".schema.json")] if name.endswith(".schema.json") else name
    return SCHEMA_DIR / f"{base}.schema.json"


@lru_cache(maxsize=None)
def _validator(name: str) -> Draft202012Validator:
    schema = json.loads(_schema_file(name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def load_schema(name: str) -> dict:
    """Return the cached schema dict for ``name`` (e.g. ``"detector_topology"``)."""
    return _validator(name).schema


def _json_path(error_path) -> str:
    out = "$"
    for part in error_path:
        out += f"[{part}]" if isinstance(part, int) else f".{part}"
    return out


def write_fixture(path: str | Path, obj: Any, schema_name: str) -> bytes:
    """Validate ``obj`` then atomically write canonical bytes to ``path``.

    Returns the bytes written. Raises ``SchemaValidationError`` on failure.
    """
    path = Path(path)
    # Round-trip so tuples become lists, exactly as they will appear on disk.
    data = canonical_dumps(obj)
    normalised = json.loads(data)
    validator = _validator(schema_name)
    errors = sorted(validator.iter_errors(normalised), key=lambda e: [str(p) for p in e.absolute_path])
    if errors:
        err = errors[0]
        raise SchemaValidationError(path, _json_path(err.absolute_path), err.message, schema_name)

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return data


def read_fixture(path: str | Path) -> Any:
    with open(path, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))
