"""M5 CLI Properties 5-7 for the ``evaluate`` subcommand.

Synthetic result documents are written to a temporary directory created inside each
example (no function-scoped fixture), then read through ``load_results`` and ``main``.
"""

from __future__ import annotations

import copy
import io
import json
import tempfile
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.cli import cmd_evaluate as ev
from opsmem.cli.common import CATALOG_REL, InputError, IntegrityFailure
from opsmem.cli.main import main
from opsmem.gateway.render import find_forbidden

TEXT = st.text(max_size=10)
SETTINGS = settings(max_examples=100, deadline=None)

COUNT = st.integers(min_value=0, max_value=10**6)
# Codex review F2: the generators now encode the consistency rule (they used to accept
# any outcome and any numerator/denominator pair, which the CLI must reject).
OFFICIAL_OUTCOME = "NARROW"
OUTCOMES = st.sampled_from(sorted(ev.M3_OUTCOMES))  # descriptive conditions
MARKER = "ZQXMARK"
FORBIDDEN_BAIT = ["safe", "approved", "authorized", "guaranteed", "certified"]


def free_text() -> st.SearchStrategy[str]:
    return st.builds(
        lambda a, bait, b: f"{MARKER}{a}{bait}{b}",
        st.text(min_size=0, max_size=20),
        st.sampled_from(FORBIDDEN_BAIT + [""]),
        st.text(min_size=0, max_size=20),
    )


@st.composite
def m3_docs(draw: st.DrawFn, reasons: st.SearchStrategy[str] | None = None) -> dict[str, Any]:
    inputs: dict[str, int] = {}
    for _, nk, dk in ev.FIELD_TABLE_M3:
        den = inputs[dk] if dk in inputs else draw(COUNT)
        inputs[dk] = den
        inputs[nk] = draw(st.integers(min_value=0, max_value=den))
    reason_list = draw(st.lists(TEXT if reasons is None else reasons, max_size=3))
    return {
        "experiment_valid": draw(st.booleans()),
        "invalid_reasons": reason_list,
        "official_condition": "main",
        "conditions": {
            "main": {"outcome": OFFICIAL_OUTCOME, "inputs": inputs, "reasons": draw(st.lists(TEXT if reasons is None else reasons, max_size=3))},
            "corrupt": {"outcome": draw(OUTCOMES), "note": draw(TEXT if reasons is None else reasons)},
            "sparse": {"outcome": draw(OUTCOMES), "reasons": draw(st.lists(TEXT if reasons is None else reasons, max_size=3))},
        },
    }


@st.composite
def m4_docs(draw: st.DrawFn, reasons: st.SearchStrategy[str] | None = None) -> dict[str, Any]:
    revisions: dict[str, Any] = {}
    for rev in ev.M4_REVISIONS:
        entry: dict[str, Any] = {}
        for _, key in ev.FIELD_TABLE_M4:
            den = draw(st.one_of(st.just(0), COUNT))
            num = draw(st.integers(min_value=0, max_value=den))
            entry[key] = {"numerator": num, "denominator": den, "na": den == 0, "value": None}
        revisions[rev] = entry
    return {
        "valid": draw(st.booleans()),
        "invalid_reasons": draw(st.lists(TEXT if reasons is None else reasons, max_size=3)),
        "state_count": draw(COUNT),
        "note": draw(TEXT if reasons is None else reasons),
        "revisions": revisions,
    }


def write_root(base: Path, m3: Any, m4: Any) -> Path:
    for rel, doc in ((ev.M3_REL, m3), (ev.M4_REL, m4)):
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc), encoding="utf-8")
    cat = base / CATALOG_REL
    cat.parent.mkdir(parents=True, exist_ok=True)
    cat.write_text("{}", encoding="utf-8")
    return base


def run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(argv, out, err)
    return code, out.getvalue(), err.getvalue()


# ---------------------------------------------------------------------------
# Property 5: Result rows show stored numbers and NA
# ---------------------------------------------------------------------------


@SETTINGS
@given(den=COUNT, data=st.data())
def test_property_5_row_format(den: int, data: st.DataObject) -> None:
    """**Validates: Requirements 4.5**"""
    num = data.draw(st.integers(min_value=0, max_value=den))
    text = ev._fmt(ev._row("label", num, den))
    assert text == (f"{num}/{den}" if den > 0 else "NA")


@SETTINGS
@given(m3=m3_docs(), m4=m4_docs())
def test_property_5_rows_in_text_output(m3: dict, m4: dict) -> None:
    """**Validates: Requirements 4.5**"""
    with tempfile.TemporaryDirectory() as tmp:
        root = write_root(Path(tmp), m3, m4)
        code, out, _ = run_main(["evaluate", "--root", str(root)])
    assert code in (0, 3)
    inputs = m3["conditions"]["main"]["inputs"]
    for label, nk, dk in ev.FIELD_TABLE_M3:
        n, d = inputs[nk], inputs[dk]
        assert f"  {label}: {f'{n}/{d}' if d else 'NA'}\n" in out
    for rev in ev.M4_REVISIONS:
        for label, key in ev.FIELD_TABLE_M4:
            cell = m4["revisions"][rev][key]
            exp = "NA" if cell["denominator"] == 0 else f"{cell['numerator']}/{cell['denominator']}"
            assert f"  {label}: {exp}\n" in out


# ---------------------------------------------------------------------------
# Property 6: Malformed results are rejected without output
# ---------------------------------------------------------------------------

_BAD = {"bad": 1}
# (document, path, is_mapping_kind)
_M3_PATHS: list[tuple[tuple[str, ...], bool]] = [
    (("experiment_valid",), False),
    (("invalid_reasons",), False),
    (("official_condition",), False),
    (("conditions",), True),
    *((("conditions", c), True) for c in ("main", "corrupt", "sparse")),
    *((("conditions", c, "outcome"), False) for c in ("main", "corrupt", "sparse")),
    (("conditions", "main", "inputs"), True),
    *(
        (("conditions", "main", "inputs", k), False)
        for k in sorted({k for _, nk, dk in ev.FIELD_TABLE_M3 for k in (nk, dk)})
    ),
]
_M4_PATHS: list[tuple[tuple[str, ...], bool]] = [
    (("valid",), False),
    (("invalid_reasons",), False),
    (("state_count",), False),
    (("revisions",), True),
    *((("revisions", r), True) for r in ev.M4_REVISIONS),
    *(
        (("revisions", r, key), True)
        for r in ev.M4_REVISIONS
        for _, key in ev.FIELD_TABLE_M4
    ),
    *(
        (("revisions", r, key, f), False)
        for r in ev.M4_REVISIONS
        for _, key in ev.FIELD_TABLE_M4
        for f in ("numerator", "denominator", "na")
    ),
]


def _mutate(doc: dict, path: tuple[str, ...], delete: bool, mapping_kind: bool) -> None:
    node = doc
    for part in path[:-1]:
        node = node[part]
    if delete:
        del node[path[-1]]
    else:
        node[path[-1]] = "x" if mapping_kind else _BAD


@SETTINGS
@given(
    m3=m3_docs(),
    m4=m4_docs(),
    target=st.sampled_from(["m3", "m4"]),
    idx=st.integers(min_value=0, max_value=1000),
    delete=st.booleans(),
)
def test_property_6_malformed_rejected(m3: dict, m4: dict, target: str, idx: int, delete: bool) -> None:
    """**Validates: Requirements 4.7**"""
    paths = _M3_PATHS if target == "m3" else _M4_PATHS
    path, mapping_kind = paths[idx % len(paths)]
    bad3, bad4 = copy.deepcopy(m3), copy.deepcopy(m4)
    _mutate(bad3 if target == "m3" else bad4, path, delete, mapping_kind)
    with tempfile.TemporaryDirectory() as tmp:
        root = write_root(Path(tmp), bad3, bad4)
        with pytest.raises(InputError):
            ev.load_results(root)
        for extra in ([], ["--json"]):
            code, out, err = run_main(["evaluate", "--root", str(root), *extra])
            assert code == 4
            assert out == ""
            assert err.startswith("error:")


@SETTINGS
@given(m3=m3_docs(), m4=m4_docs())
def test_property_6_unmutated_docs_load(m3: dict, m4: dict) -> None:
    """Control for Property 6: the generated documents are valid before mutation."""
    with tempfile.TemporaryDirectory() as tmp:
        res = ev.load_results(write_root(Path(tmp), m3, m4))
    assert set(res) == {"m3", "m4"}


# ---------------------------------------------------------------------------
# Property 7: No free text from results reaches the output
# ---------------------------------------------------------------------------


@SETTINGS
@given(m3=m3_docs(reasons=free_text()), m4=m4_docs(reasons=free_text()))
def test_property_7_no_free_text(m3: dict, m4: dict) -> None:
    """**Validates: Requirements 4.9, 4.10**"""
    strings = [s for s in m3["invalid_reasons"] + m4["invalid_reasons"] + [m4["note"]]]
    strings += m3["conditions"]["main"]["reasons"] + m3["conditions"]["sparse"]["reasons"]
    strings.append(m3["conditions"]["corrupt"]["note"])
    with tempfile.TemporaryDirectory() as tmp:
        root = write_root(Path(tmp), m3, m4)
        outputs = []
        for extra in ([], ["--json"]):
            code, out, _ = run_main(["evaluate", "--root", str(root), *extra])
            assert code in (0, 3)
            outputs.append(out)
    for out in outputs:
        assert MARKER not in out
        for s in strings:
            assert s not in out
        assert find_forbidden(out) == []


# ---------------------------------------------------------------------------
# Codex review F2: inconsistent results exit 3 with empty standard output
# ---------------------------------------------------------------------------
def _expect_integrity(m3: dict, m4: dict) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = write_root(Path(tmp), m3, m4)
        with pytest.raises(IntegrityFailure):
            ev.load_results(root)
        for extra in ([], ["--json"]):
            code, out, err = run_main(["evaluate", "--root", str(root), *extra])
            assert code == 3
            assert out == ""
            assert err.startswith("error:")


@SETTINGS
@given(m3=m3_docs(), m4=m4_docs(), other=st.sampled_from(["GO", "STOP", "INCONCLUSIVE"]))
def test_non_official_main_outcome_exits_3(m3: dict, m4: dict, other: str) -> None:
    m3["conditions"]["main"]["outcome"] = other
    _expect_integrity(m3, m4)


@SETTINGS
@given(m3=m3_docs(), m4=m4_docs(), valid=st.booleans())
def test_pass_outcome_exits_3_whatever_experiment_valid(m3: dict, m4: dict, valid: bool) -> None:
    m3["experiment_valid"] = valid
    m3["conditions"]["main"]["outcome"] = "PASS"
    _expect_integrity(m3, m4)


@SETTINGS
@given(
    m3=m3_docs(),
    m4=m4_docs(),
    cond=st.sampled_from(["corrupt", "sparse"]),
    bad=st.sampled_from(["PASS", "FAIL", "NOT_RUN"]),
)
def test_undefined_descriptive_outcome_exits_3(m3: dict, m4: dict, cond: str, bad: str) -> None:
    m3["conditions"][cond]["outcome"] = bad
    _expect_integrity(m3, m4)


@SETTINGS
@given(m3=m3_docs(), m4=m4_docs(), idx=st.integers(0, len(ev.FIELD_TABLE_M3) - 1), extra=st.integers(1, 10**6))
def test_m3_numerator_above_denominator_exits_3(m3: dict, m4: dict, idx: int, extra: int) -> None:
    _, nk, dk = ev.FIELD_TABLE_M3[idx]
    inputs = m3["conditions"]["main"]["inputs"]
    inputs[nk] = inputs[dk] + extra
    _expect_integrity(m3, m4)


@SETTINGS
@given(
    m3=m3_docs(),
    m4=m4_docs(),
    rev=st.sampled_from(list(ev.M4_REVISIONS)),
    idx=st.integers(0, len(ev.FIELD_TABLE_M4) - 1),
    extra=st.integers(1, 10**6),
)
def test_m4_numerator_above_denominator_exits_3(m3: dict, m4: dict, rev: str, idx: int, extra: int) -> None:
    cell = m4["revisions"][rev][ev.FIELD_TABLE_M4[idx][1]]
    cell["numerator"] = cell["denominator"] + extra
    cell["na"] = cell["denominator"] == 0
    _expect_integrity(m3, m4)


def test_recall_num_999_den_1_exits_3() -> None:
    m3 = {
        "experiment_valid": True,
        "invalid_reasons": [],
        "official_condition": "main",
        "conditions": {
            "main": {
                "outcome": "NARROW",
                "inputs": {k: 1 for _, nk, dk in ev.FIELD_TABLE_M3 for k in (nk, dk)},
            },
            "corrupt": {"outcome": "NARROW"},
            "sparse": {"outcome": "STOP"},
        },
    }
    m3["conditions"]["main"]["inputs"]["recall_num"] = 999
    m4 = {
        "valid": True,
        "invalid_reasons": [],
        "state_count": 4,
        "revisions": {
            r: {k: {"numerator": 1, "denominator": 2, "na": False} for _, k in ev.FIELD_TABLE_M4}
            for r in ev.M4_REVISIONS
        },
    }
    _expect_integrity(m3, m4)
