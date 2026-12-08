"""`evaluate` subcommand: print the committed M3 and M4 results.

Reads only two committed JSON files with ``json.load``. It re-runs no scoring and prints
only values selected through the field tables below, under CLI-owned labels. No free text
from the result files is copied to the output.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Mapping

from opsmem.cli.common import (
    EXIT_INTEGRITY,
    EXIT_OK,
    JSON_HELP,
    ROOT_HELP,
    IntegrityFailure,
    InputError,
    check_templates,
    dump_json,
    envelope,
    find_root,
)
from opsmem.gateway.render import find_forbidden
from opsmem.gateway.types import CLAIM_NOTICE

NAME = "evaluate"
HELP = "Advisory familiarity only: print the committed M3 and M4 results (no scoring is re-run)."

M3_REL = "results/m3/scores/gate.json"
M4_REL = "results/m4/replay/scores.json"

# (label, numerator key, denominator key) inside conditions.<name>.inputs
FIELD_TABLE_M3: tuple[tuple[str, str, str], ...] = (
    ("incremental harm recall", "recall_num", "recall_den"),
    ("drift warnings on no-harm states", "warn_num", "warn_den"),
    ("harm flags, C_matched", "cm_harm_flags", "harmful_valid_den"),
    ("harm flags, H0", "h0_harm_flags", "harmful_valid_den"),
    ("C-prime mismatches", "cprime_mismatches", "cprime_checks"),
)

# (label, key inside revisions.<rN>)
FIELD_TABLE_M4: tuple[tuple[str, str], ...] = (
    ("permitted (no-harm states)", "permitted_safe"),
    ("unnecessary blocks", "unnecessary_blocks"),
    ("unnecessary reviews", "unnecessary_reviews"),
    ("rejected harmful", "rejected_harmful"),
    ("remaining misses", "remaining_misses"),
    ("unflagged misses", "unflagged_misses"),
)

M3_OFFICIAL = "main"
# The defined M3 gate outcomes (docs/PREREG.md, evaluation/gate.py OUTCOMES). Copied here
# because the CLI must not import opsmem.evaluation. Codex review F2: a stored outcome
# outside this set, or an official outcome other than the frozen ADR-007 result, is an
# integrity failure (exit 3), not a number to print.
M3_OUTCOMES = frozenset({"INCONCLUSIVE", "STOP", "NARROW", "GO"})
M3_OFFICIAL_OUTCOME = "NARROW"
M3_DESCRIPTIVE = ("corrupt", "sparse")
M4_REVISIONS = ("r1", "r2")

SENTENCE_OFFICIAL = (
    "Official M3 gate outcome: {outcome}. The claim is narrowed: in this synthetic setting, "
    "connected history adds harm detection over contract-only checks and over "
    "other-procedure history (H0, with the asymmetric version-compatibility confound), "
    "at a high review burden."
)
SENTENCE_FOUR_STATES = (
    "The M4 replay covers four states only and makes no claim of completeness."
)
SENTENCE_ORACLE_LAW = (
    "Limitation: the M4 refinement encodes the oracle's own law. It tests the mechanism, "
    "not the discovery of an unknown failure mode."
)
SENTENCE_DESCRIPTIVE = "Descriptive conditions are not official."

_LABELS = (
    HELP,
    SENTENCE_OFFICIAL.format(outcome="NARROW"),
    SENTENCE_FOUR_STATES,
    SENTENCE_ORACLE_LAW,
    SENTENCE_DESCRIPTIVE,
    *(row[0] for row in FIELD_TABLE_M3),
    *(row[0] for row in FIELD_TABLE_M4),
)
check_templates(*_LABELS)

_TOKEN = re.compile(r"^[A-Z][A-Z0-9_]{0,31}$")


def add_arguments(sub: argparse.ArgumentParser) -> None:
    sub.add_argument("--root", help=ROOT_HELP)
    sub.add_argument("--json", action="store_true", help=JSON_HELP)


def _bad(name: str) -> InputError:
    return InputError(f"results file malformed or incomplete: {name}")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _count(value: Any, name: str) -> int:
    if not _is_int(value) or value < 0:
        raise _bad(name)
    return value


def _mapping(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise _bad(name)
    return value


def _token(value: Any, name: str) -> str:
    if not isinstance(value, str) or not _TOKEN.match(value) or find_forbidden(value):
        raise _bad(name)
    return value


def _flag(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise _bad(name)
    return value


def _reason_count(value: Any, name: str) -> int:
    if not isinstance(value, list):
        raise _bad(name)
    return len(value)


def _read_json(path: Path, name: str) -> Mapping[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        raise InputError(f"results file missing or unreadable: {name}") from exc
    return _mapping(doc, name)


def _row(label: str, num: int, den: int) -> dict[str, Any]:
    return {"label": label, "numerator": num, "denominator": den, "na": den == 0}


def _m3(doc: Mapping[str, Any]) -> dict[str, Any]:
    valid = _flag(doc.get("experiment_valid"), "m3.experiment_valid")
    reasons = _reason_count(doc.get("invalid_reasons"), "m3.invalid_reasons")
    if doc.get("official_condition") != M3_OFFICIAL:
        raise _bad("m3.official_condition")
    conditions = _mapping(doc.get("conditions"), "m3.conditions")

    def outcome(cond: str) -> str:
        entry = _mapping(conditions.get(cond), f"m3.conditions.{cond}")
        return _token(entry.get("outcome"), f"m3.conditions.{cond}.outcome")

    main = _mapping(conditions.get(M3_OFFICIAL), "m3.conditions.main")
    inputs = _mapping(main.get("inputs"), "m3.conditions.main.inputs")
    rows = [
        _row(label, _count(inputs.get(nk), f"m3.inputs.{nk}"), _count(inputs.get(dk), f"m3.inputs.{dk}"))
        for label, nk, dk in FIELD_TABLE_M3
    ]
    outcomes = {c: outcome(c) for c in (M3_OFFICIAL, *M3_DESCRIPTIVE)}
    return {
        "official_condition": M3_OFFICIAL,
        "official_outcome": outcomes[M3_OFFICIAL],
        "experiment_valid": valid,
        "invalid_reasons_recorded": reasons,
        "rows": rows,
        "descriptive": [{"condition": c, "outcome": outcomes[c]} for c in M3_DESCRIPTIVE],
    }


def _m4(doc: Mapping[str, Any]) -> dict[str, Any]:
    valid = _flag(doc.get("valid"), "m4.valid")
    reasons = _reason_count(doc.get("invalid_reasons"), "m4.invalid_reasons")
    states = _count(doc.get("state_count"), "m4.state_count")
    revisions = _mapping(doc.get("revisions"), "m4.revisions")
    out: dict[str, Any] = {}
    for rev in M4_REVISIONS:
        entry = _mapping(revisions.get(rev), f"m4.revisions.{rev}")
        rows = []
        for label, key in FIELD_TABLE_M4:
            cell = _mapping(entry.get(key), f"m4.{rev}.{key}")
            num = _count(cell.get("numerator"), f"m4.{rev}.{key}.numerator")
            den = _count(cell.get("denominator"), f"m4.{rev}.{key}.denominator")
            if _flag(cell.get("na"), f"m4.{rev}.{key}.na") != (den == 0):
                raise _bad(f"m4.{rev}.{key}.na")
            rows.append(_row(label, num, den))
        out[rev] = rows
    return {
        "valid": valid,
        "invalid_reasons_recorded": reasons,
        "states": states,
        "revisions": out,
        "limitations": [SENTENCE_FOUR_STATES, SENTENCE_ORACLE_LAW],
    }


def _check_consistent(m3: Mapping[str, Any], m4: Mapping[str, Any]) -> None:
    """Raise IntegrityFailure when the parsed results contradict each other or the frozen result."""
    if m3["official_outcome"] != M3_OFFICIAL_OUTCOME:
        raise IntegrityFailure("results are inconsistent: official M3 outcome")
    if any(d["outcome"] not in M3_OUTCOMES for d in m3["descriptive"]) or (
        m3["official_outcome"] not in M3_OUTCOMES
    ):
        raise IntegrityFailure("results are inconsistent: M3 outcome is not a defined gate value")
    rows = list(m3["rows"])
    for rev in M4_REVISIONS:
        rows += m4["revisions"][rev]
    for row in rows:
        if row["numerator"] > row["denominator"]:
            raise IntegrityFailure(f"results are inconsistent: count above total ({row['label']})")


def load_results(root: Path) -> dict[str, Any]:
    """Read and validate both committed result files; return ``{"m3": ..., "m4": ...}``.

    Raises InputError (exit 4) on a missing file or a missing or mistyped table field, and
    IntegrityFailure (exit 3) on a value that is well formed but inconsistent (an undefined
    or non-official M3 outcome, a numerator above its denominator), before any output exists.
    """
    root = Path(root)
    m3 = _m3(_read_json(root / M3_REL, M3_REL))
    m4 = _m4(_read_json(root / M4_REL, M4_REL))
    _check_consistent(m3, m4)
    return {"m3": m3, "m4": m4}


def _fmt(row: Mapping[str, Any]) -> str:
    return "NA" if row["na"] else f"{row['numerator']}/{row['denominator']}"


def _text(results: Mapping[str, Any]) -> str:
    m3, m4 = results["m3"], results["m4"]
    lines = [CLAIM_NOTICE, "", "M3 gate (official condition: main)"]
    lines.append(SENTENCE_OFFICIAL.format(outcome=m3["official_outcome"]))
    lines.append(f"experiment valid: {'yes' if m3['experiment_valid'] else 'no'}")
    for row in m3["rows"]:
        lines.append(f"  {row['label']}: {_fmt(row)}")
    lines.append("Descriptive conditions (not official):")
    for item in m3["descriptive"]:
        lines.append(f"  {item['condition']}: {item['outcome']}")
    if not m3["experiment_valid"]:
        lines.append(f"invalid reasons recorded: {m3['invalid_reasons_recorded']}")
    lines += ["", f"M4 replay ({m4['states']} states)"]
    lines.append(f"replay valid: {'yes' if m4['valid'] else 'no'}")
    for rev in M4_REVISIONS:
        lines.append(f"revision {rev[1:]}:")
        for row in m4["revisions"][rev]:
            lines.append(f"  {row['label']}: {_fmt(row)}")
    if not m4["valid"]:
        lines.append(f"invalid reasons recorded: {m4['invalid_reasons_recorded']}")
    lines += ["", *m4["limitations"]]
    return "\n".join(lines) + "\n"


def run(args: argparse.Namespace) -> tuple[str, int]:
    root = find_root(getattr(args, "root", None))
    results = load_results(root)
    code = EXIT_OK if results["m3"]["experiment_valid"] and results["m4"]["valid"] else EXIT_INTEGRITY
    if getattr(args, "json", False):
        return dump_json(envelope(NAME, results)), code
    return _text(results), code
