"""M5 CLI common properties 1, 3 and 4 (path guard, JSON output, missing prerequisites).

Hypothesis tests build their own temporary directories with ``tempfile`` because a
function-scoped ``tmp_path`` fixture trips a Hypothesis health check.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.cli.common import (
    InputError,
    check_relative,
    dump_json,
    missing_paths,
    require_files,
)

SETTINGS = settings(max_examples=150, deadline=None)

# ---------------------------------------------------------------------------
# Property 1: Private path guard
# ---------------------------------------------------------------------------

_HELD = "priv" + "ate"  # built from fragments, as in common.py
_names = st.one_of(
    st.sampled_from([_HELD, _HELD.upper(), _HELD.capitalize(), "..", ".", "a", "fixtures", "m1"]),
    st.text(alphabet="abcxyz_-0123456789", min_size=1, max_size=6),
)
_prefix = st.sampled_from(["", "/", "\\", "C:\\", "c:/", "D:"])


def _expected_rejected(prefix: str, comps: list[str]) -> bool:
    if prefix:
        return True
    if ".." in comps:
        return True
    return any(c.lower() == _HELD for c in comps)


@SETTINGS
@given(
    prefix=_prefix,
    comps=st.lists(_names, min_size=1, max_size=6),
    seps=st.lists(st.sampled_from(["/", "\\"]), min_size=6, max_size=6),
)
def test_property_1_private_path_guard(prefix: str, comps: list[str], seps: list[str]) -> None:
    """Feature: m5-cli-demo, Property 1: Private path guard.

    **Validates: Requirements 1.5**
    """
    rel = prefix + comps[0]
    for sep, comp in zip(seps, comps[1:]):
        rel += sep + comp
    if _expected_rejected(prefix, comps):
        with pytest.raises(InputError):
            check_relative(rel)
    else:
        result = check_relative(rel)
        assert not result.is_absolute()
        assert ".." not in result.parts
        assert all(p.lower() != _HELD for p in result.parts)


@pytest.mark.parametrize("bad", ["", "/etc/x", "..\\a", "a/../b", "fixtures/m1/" + _HELD + "/x.json", "A/" + _HELD.upper()])
def test_check_relative_rejects_examples(bad: str) -> None:
    with pytest.raises(InputError):
        check_relative(bad)


def test_check_relative_accepts_plain_relative() -> None:
    assert check_relative("fixtures/m4/demo/scenarios.json").as_posix() == "fixtures/m4/demo/scenarios.json"
    assert check_relative("a\\b.json").as_posix() == "a/b.json"
    # a name that merely contains the component text is not a component match
    assert check_relative(f"x{_HELD}/y").as_posix() == f"x{_HELD}/y"


# ---------------------------------------------------------------------------
# Property 3: JSON output is deterministic, ASCII and round-trips
# ---------------------------------------------------------------------------

_json_leaf = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(2**63), max_value=2**63),
    st.floats(allow_nan=False, allow_infinity=False),
    st.text(max_size=12),
)
_json_doc = st.recursive(
    _json_leaf,
    lambda kids: st.one_of(
        st.lists(kids, max_size=4),
        st.dictionaries(st.text(max_size=8), kids, max_size=4),
    ),
    max_leaves=15,
)


@SETTINGS
@given(doc=_json_doc)
def test_property_3_json_deterministic_ascii_round_trip(doc: object) -> None:
    """Feature: m5-cli-demo, Property 3: JSON output is deterministic, ASCII and round-trips.

    **Validates: Requirements 2.8, 2.9, 2.12**
    """
    text = dump_json(doc)
    assert text.isascii()
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "\r" not in text
    assert json.loads(text) == doc
    assert dump_json(json.loads(text)) == text
    assert dump_json(doc) == text


def test_dump_json_sorted_indent_and_non_ascii_escape() -> None:
    assert dump_json({"b": 1, "a": "\u00e9"}) == '{\n  "a": "\\u00e9",\n  "b": 1\n}\n'


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_dump_json_rejects_non_finite(bad: float) -> None:
    with pytest.raises(ValueError):
        dump_json({"x": bad})


# ---------------------------------------------------------------------------
# Property 4: Missing prerequisites are reported exactly
# ---------------------------------------------------------------------------

_seg = st.text(alphabet="abcdefgh", min_size=1, max_size=4)
_rel = st.lists(_seg, min_size=1, max_size=3).map(lambda parts: "/".join(parts[:-1] + [parts[-1] + ".json"]))


@st.composite
def _paths_and_present(draw):
    rels = draw(st.lists(_rel, min_size=0, max_size=8, unique=True))
    # a path that is a prefix directory of another cannot also be a file
    dirs = {"/".join(r.split("/")[:i]) for r in rels for i in range(1, len(r.split("/")))}
    rels = [r for r in rels if r not in dirs]
    flags = draw(st.lists(st.booleans(), min_size=len(rels), max_size=len(rels)))
    return rels, flags


@SETTINGS
@given(data=_paths_and_present())
def test_property_4_missing_paths_reported_exactly(data) -> None:
    """Feature: m5-cli-demo, Property 4: Missing prerequisites are reported exactly.

    **Validates: Requirements 3.4, 3.7**
    """
    rels, flags = data
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for rel, present in zip(rels, flags):
            if present:
                f = root / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b"{}")
        expected = sorted(r for r, p in zip(rels, flags) if not p)
        assert missing_paths(root, rels) == expected
        if expected:
            with pytest.raises(InputError) as info:
                require_files(root, rels)
            for r in expected:
                assert r in info.value.message
            for r, p in zip(rels, flags):
                if p:
                    assert r not in info.value.message.split(": ", 1)[1].split(", ")
        else:
            require_files(root, rels)


def test_missing_paths_directory_is_not_a_file() -> None:
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "d").mkdir()
        assert missing_paths(Path(td), ["d"]) == ["d"]
