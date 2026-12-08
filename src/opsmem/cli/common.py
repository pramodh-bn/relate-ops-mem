"""CLI shared definitions: exit codes, errors, root discovery, prerequisite checks,
JSON and text emission, and the import-time wording check of fixed templates.

Output is advisory familiarity text only. Nothing here reads a file whose path has a
component named like the held-back tree, and nothing writes to the repository.
"""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Mapping, Sequence

from opsmem.gateway.render import find_forbidden
from opsmem.gateway.types import CLAIM_NOTICE

__all__ = [
    "EXIT_OK",
    "EXIT_USAGE",
    "EXIT_INTEGRITY",
    "EXIT_INPUT",
    "EXIT_INTERNAL",
    "SCHEMA_VERSION",
    "CATALOG_REL",
    "CliError",
    "UsageError",
    "IntegrityFailure",
    "InputError",
    "check_templates",
    "check_relative",
    "check_user_path",
    "find_root",
    "catalog_paths",
    "missing_paths",
    "require_files",
    "dump_json",
    "emit",
    "envelope",
]

EXIT_OK, EXIT_USAGE, EXIT_INTEGRITY, EXIT_INPUT, EXIT_INTERNAL = 0, 2, 3, 4, 5

SCHEMA_VERSION = "1"
CATALOG_REL = "fixtures/m4/demo/scenarios.json"
# Component name that no CLI read may touch (built from fragments, see check_relative).
_HELD_BACK = "priv" + "ate"


class CliError(Exception):
    """An error that carries an exit code and one message line."""

    code: int = EXIT_INTERNAL

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UsageError(CliError):
    code = EXIT_USAGE


class IntegrityFailure(CliError):
    code = EXIT_INTEGRITY


class InputError(CliError):
    code = EXIT_INPUT


def check_templates(*texts: str) -> None:
    """Import-time guard: fixed templates must hold no forbidden wording."""
    for text in texts:
        hits = find_forbidden(text)
        if hits:  # pragma: no cover - import-time guard
            raise RuntimeError(f"forbidden wording in CLI template: {hits}")


ROOT_HELP = "repository root (default: found from the working directory)"
JSON_HELP = "print one JSON document instead of text"
check_templates(ROOT_HELP, JSON_HELP, CLAIM_NOTICE)


def check_relative(rel: str) -> PurePosixPath:
    """Return ``rel`` as a relative POSIX path, or raise InputError.

    Rejected: absolute paths, any ``..`` component, any component equal to the
    held-back tree name (case-insensitive).
    """
    if not isinstance(rel, str) or not rel:
        raise InputError("catalog path must be a non-empty string")
    norm = rel.replace("\\", "/")
    posix = PurePosixPath(norm)
    if posix.is_absolute() or PureWindowsPath(rel).is_absolute() or PureWindowsPath(rel).drive:
        raise InputError("catalog path must be relative and inside the root")
    if ".." in posix.parts:
        raise InputError("catalog path must be relative and inside the root")
    if any(part.lower() == _HELD_BACK for part in posix.parts):
        raise InputError("refusing to read a path in the held-back tree")
    return posix


def check_user_path(path: str) -> Path:
    """Return a user-supplied path (absolute paths are allowed) or raise InputError.

    Refused: an empty path and any component equal to the held-back tree name
    (case-insensitive), under either separator style.
    """
    if not isinstance(path, str) or not path:
        raise InputError("path must be a non-empty string")
    parts = PureWindowsPath(path).parts + PurePosixPath(path).parts
    if any(part.lower() == _HELD_BACK for part in parts):
        raise InputError("refusing to read a path in the held-back tree")
    return Path(path)


def find_root(explicit: str | None = None) -> Path:
    """Repository root: ``--root``, else upward from the working directory, else
    the location of this package. A root must contain the demo catalog."""
    if explicit is not None:
        cand = Path(explicit)
        if (cand / CATALOG_REL).is_file():
            return cand.resolve()
        raise InputError("root does not contain the demo catalog")
    cwd = Path.cwd().resolve()
    for cand in (cwd, *cwd.parents):
        if (cand / CATALOG_REL).is_file():
            return cand
    cand = Path(__file__).resolve().parents[3]
    if (cand / CATALOG_REL).is_file():
        return cand
    raise InputError("repository root not found (demo catalog missing)")


def _map_path(rel: str, path_map: Mapping[str, str] | None) -> str:
    posix = check_relative(rel)
    if path_map:
        for prefix, target in path_map.items():
            parts = PurePosixPath(prefix).parts
            if posix.parts[: len(parts)] == parts:
                mapped = PurePosixPath(target).joinpath(*posix.parts[len(parts) :])
                return check_relative(mapped.as_posix()).as_posix()
    return posix.as_posix()


def catalog_paths(root: Path, path_map: Mapping[str, str] | None = None) -> list[str]:
    """Every relative path the demo catalog names (after ``path_map``), sorted, unique."""
    cat_path = Path(root) / CATALOG_REL
    try:
        catalog = json.loads(cat_path.read_bytes().decode("utf-8"))
        rels: set[str] = set()
        for sc in catalog["scenarios"]:
            rels.add(sc["state_file"])
            rels.update(sc["history_files"])
            rels.update(sc["contract_fixtures"])
            rels.update(run["topology_view"] for run in sc["runs"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise InputError(f"demo catalog missing or malformed: {CATALOG_REL}") from exc
    return sorted({_map_path(r, path_map) for r in rels})


def missing_paths(root: Path, rels: Sequence[str]) -> list[str]:
    """The paths in ``rels`` that are not files under ``root`` (sorted)."""
    root = Path(root)
    return sorted({r for r in rels if not (root / r).is_file()})


def require_files(root: Path, rels: Sequence[str]) -> None:
    """Raise InputError listing the missing paths. No remedy text is added."""
    missing = missing_paths(root, rels)
    if missing:
        raise InputError("demo bundle file missing: " + ", ".join(missing))


def dump_json(doc: Any) -> str:
    """Sorted keys, two-space indent, ASCII escapes, one trailing LF."""
    return json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + "\n"


def emit(text: str, stream: Any) -> None:
    """Write ``text`` as UTF-8 bytes with LF line endings (bytes to ``stream.buffer`` if any)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8"))
    else:
        stream.write(text)
    flush = getattr(stream, "flush", None)
    if flush is not None:
        flush()


def envelope(command: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """JSON document wrapper shared by every subcommand."""
    doc: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "command": command,
        "mode": "TEST",
        "claim_notice": CLAIM_NOTICE,
    }
    doc.update(body)
    return doc
