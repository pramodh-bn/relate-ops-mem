"""Unit tests for the pure detector rules (Requirement 13).

Expected values come from the frozen documents (MASTER_SPEC "Detector semantics",
PREREG section 13): n_min = 20; freshness 60 simulated seconds; age == 60 is fresh,
age == 0 is fresh, future timestamps invalid; numeric bounds inclusive; categorical
exact membership; UNKNOWN > INSUFFICIENT > UNFAMILIAR > FAMILIAR; two independent
flags. Nothing here is derived from the implementation.
"""

from __future__ import annotations

import itertools
from datetime import datetime, timedelta, timezone

import pytest

from opsmem.detector.config import ConfigError, DetectorConfig
from opsmem.detector.rules import decide_property, summarize
from opsmem.detector.types import CurrentObservation, PropertyResult, ReasonCode, Status
from opsmem.repository.records import ClosureEntry, StatsGroup

T0 = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
PID = "p1"


def entry(type_="float", unit="C", pid=PID):
    return ClosureEntry(pid, ("v", "c", pid), ("ACTUATES", "HAS_PROPERTY"), type_, unit)


def group(n=20, vmin=10.0, vmax=20.0, seen=(), type_="float", unit="C"):
    return StatsGroup(type_, unit, n, n, vmin, vmax, tuple(seen), tuple(f"e{i}" for i in range(n)))


_UNSET = object()


def obs(value=15.0, age=5, type_="float", unit="C", masked=False, pid=PID, at=_UNSET):
    observed_at = T0 - timedelta(seconds=age) if at is _UNSET else at
    return CurrentObservation(pid, value, type_, unit, observed_at, masked)


def decide(current, groups, ent=None, config=None):
    return decide_property(ent or entry(), current, groups, config or DetectorConfig(), T0)


def num(value, n=20, vmin=10.0, vmax=20.0):
    return decide([obs(value)], [group(n, vmin, vmax)])


def cat(value, seen, n=20, type_="category", unit=None):
    return decide(
        [obs(value, type_=type_, unit=unit)],
        [group(n, None, None, seen, type_, unit)],
        entry(type_, unit),
    )


# ---------------------------------------------------------------- config

def test_config_defaults_frozen():
    c = DetectorConfig()
    assert c.n_min == 20 and c.freshness_seconds == 60
    assert c.to_dict() == {"n_min": 20, "freshness_seconds": 60}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"n_min": 0},
        {"n_min": -1},
        {"n_min": 20.0},
        {"n_min": True},
        {"freshness_seconds": -1},
        {"freshness_seconds": float("nan")},
        {"freshness_seconds": float("inf")},
        {"freshness_seconds": "60"},
        {"freshness_seconds": True},
    ],
)
def test_config_validation_errors(kwargs):
    with pytest.raises(ConfigError):
        DetectorConfig(**kwargs)


def test_config_accepts_boundary_values():
    assert DetectorConfig(n_min=1, freshness_seconds=0).n_min == 1


# ---------------------------------------------------------------- n_min

@pytest.mark.parametrize(
    "n,status,reason",
    [
        (0, Status.INSUFFICIENT, ReasonCode.SPARSE),
        (19, Status.INSUFFICIENT, ReasonCode.SPARSE),
        (20, Status.FAMILIAR, ReasonCode.OK),
        (21, Status.FAMILIAR, ReasonCode.OK),
    ],
)
def test_n_min_boundary_numeric_inside(n, status, reason):
    r = num(15.0, n=n)
    assert (r.status, r.reason) == (status, reason)
    assert r.n == n


def test_n_min_20_evaluates_bounds_not_insufficient():
    r = num(25.0, n=20)
    assert r.status is Status.UNFAMILIAR and r.reason is ReasonCode.OUTSIDE_BOUNDS


def test_n_min_19_outside_bounds_is_insufficient_not_unfamiliar():
    assert num(25.0, n=19).status is Status.INSUFFICIENT


def test_n_min_boundary_categorical():
    assert cat("a", ["a"], n=19).status is Status.INSUFFICIENT
    assert cat("a", ["a"], n=20).status is Status.FAMILIAR
    assert cat("z", ["a"], n=19).status is Status.INSUFFICIENT
    assert cat("z", ["a"], n=20).status is Status.UNFAMILIAR


def test_no_history_group_is_insufficient_with_zero_count():
    r = decide([obs(15.0)], [])
    assert r.status is Status.INSUFFICIENT and r.n == 0


def test_configured_n_min_is_used():
    cfg = DetectorConfig(n_min=5)
    assert decide([obs(15.0)], [group(4)], config=cfg).status is Status.INSUFFICIENT
    assert decide([obs(15.0)], [group(5)], config=cfg).status is Status.FAMILIAR


# ---------------------------------------------------------------- numeric bounds

@pytest.mark.parametrize(
    "value,status",
    [
        (10.0, Status.FAMILIAR),      # at min (inclusive)
        (20.0, Status.FAMILIAR),      # at max (inclusive)
        (9.999, Status.UNFAMILIAR),   # just below min
        (20.001, Status.UNFAMILIAR),  # just above max
        (15.0, Status.FAMILIAR),
    ],
)
def test_numeric_bounds_inclusive(value, status):
    r = num(value)
    assert r.status is status
    assert (r.lower, r.upper) == (10.0, 20.0)
    if status is Status.UNFAMILIAR:
        assert r.reason is ReasonCode.OUTSIDE_BOUNDS


def test_numeric_int_value_inside_float_bounds():
    assert num(10).status is Status.FAMILIAR
    assert num(9).status is Status.UNFAMILIAR


def test_numeric_degenerate_bounds_min_equals_max():
    r = decide([obs(5.0)], [group(20, 5.0, 5.0)])
    assert r.status is Status.FAMILIAR
    assert decide([obs(5.1)], [group(20, 5.0, 5.0)]).status is Status.UNFAMILIAR


# ---------------------------------------------------------------- freshness

@pytest.mark.parametrize(
    "age,status,reason",
    [
        (0, Status.FAMILIAR, ReasonCode.OK),
        (59, Status.FAMILIAR, ReasonCode.OK),
        (60, Status.FAMILIAR, ReasonCode.OK),
        (61, Status.UNKNOWN, ReasonCode.STALE),
        (-1, Status.UNKNOWN, ReasonCode.FUTURE),
        (-3600, Status.UNKNOWN, ReasonCode.FUTURE),
    ],
)
def test_freshness_boundaries(age, status, reason):
    r = decide([obs(15.0, age=age)], [group()])
    assert (r.status, r.reason) == (status, reason)


def test_freshness_fractional_seconds():
    just_over = T0 - timedelta(seconds=60, microseconds=1)
    assert decide([obs(at=just_over)], [group()]).reason is ReasonCode.STALE
    tiny_future = T0 + timedelta(microseconds=1)
    assert decide([obs(at=tiny_future)], [group()]).reason is ReasonCode.FUTURE


def test_freshness_window_is_configurable():
    cfg = DetectorConfig(freshness_seconds=10)
    assert decide([obs(age=10)], [group()], config=cfg).status is Status.FAMILIAR
    assert decide([obs(age=11)], [group()], config=cfg).reason is ReasonCode.STALE
    cfg0 = DetectorConfig(freshness_seconds=0)
    assert decide([obs(age=0)], [group()], config=cfg0).status is Status.FAMILIAR
    assert decide([obs(age=1)], [group()], config=cfg0).reason is ReasonCode.STALE


def test_stale_beats_sparse_history():
    assert decide([obs(age=61)], [group(n=3)]).status is Status.UNKNOWN


def test_unparsable_or_naive_timestamp_is_invalid():
    r = decide([obs(at="2025-01-01T12:00:00Z")], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)
    r = decide([obs(at=None)], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)
    naive = datetime(2025, 1, 1, 11, 59, 55)
    r = decide([obs(at=naive)], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)


# ---------------------------------------------------------------- categorical and bool

def test_categorical_seen_and_unseen():
    r = cat("auto", ["auto", "manual"])
    assert r.status is Status.FAMILIAR and r.reason is ReasonCode.OK
    assert set(r.seen) == {"auto", "manual"}
    r = cat("remote", ["auto", "manual"])
    assert r.status is Status.UNFAMILIAR and r.reason is ReasonCode.UNSEEN_CATEGORY


def test_categorical_membership_is_exact_case_sensitive():
    assert cat("Auto", ["auto"]).status is Status.UNFAMILIAR


def test_bool_seen_and_unseen():
    assert cat(True, [True], type_="bool").status is Status.FAMILIAR
    assert cat(False, [True], type_="bool").status is Status.UNFAMILIAR
    assert cat(False, [True, False], type_="bool").status is Status.FAMILIAR


def test_bool_is_not_equal_to_integer_one():
    # True must not match a seen 1, and 1 must not match a seen True
    assert cat(True, [1], type_="bool").status is Status.UNFAMILIAR
    assert cat(False, [0], type_="bool").status is Status.UNFAMILIAR
    r = decide([obs(1)], [group(seen=[True], vmin=None, vmax=None)])
    # numeric current value 1 against float property uses bounds, never the seen set
    assert r.reason is ReasonCode.OUTSIDE_BOUNDS


def test_bool_value_on_float_property_is_invalid():
    r = decide([obs(True)], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)


def test_numeric_value_on_bool_property_is_invalid():
    r = decide([obs(1, type_="bool", unit=None)], [group(type_="bool", unit=None)], entry("bool", None))
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)


def test_string_value_on_float_property_is_invalid():
    r = decide([obs("hot")], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)


# ---------------------------------------------------------------- unknown reasons

def test_missing():
    r = decide([], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.MISSING)


def test_masked_flag_and_null_value():
    r = decide([obs(masked=True)], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.MASKED)
    r = decide([obs(value=None)], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.MASKED)


def test_masked_beats_stale():
    r = decide([obs(masked=True, age=500)], [group()])
    assert r.reason is ReasonCode.MASKED


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_is_invalid(bad):
    r = decide([obs(bad)], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)


def test_type_mismatch_is_invalid():
    r = decide([obs(15.0, type_="category")], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)


def test_unit_mismatch_is_invalid():
    r = decide([obs(15.0, unit="F")], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)
    r = decide([obs(15.0, unit=None)], [group()])
    assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.INVALID)


def test_duplicate_current_observations_ambiguous_even_if_identical():
    o = obs(15.0)
    for current in ([o, o], [o, obs(16.0)], [o, obs(15.0), obs(15.0)]):
        r = decide(current, [group()])
        assert (r.status, r.reason) == (Status.UNKNOWN, ReasonCode.AMBIGUOUS)


def test_history_with_other_unit_not_used_as_evidence():
    # A5: history group with a different unit is excluded; 20 foreign rows do not count.
    r = decide([obs(15.0)], [group(n=20, unit="F")])
    assert r.status is Status.INSUFFICIENT and r.n == 0


def test_matching_group_selected_among_several():
    groups = [group(n=50, unit="F"), group(n=19, unit="C")]
    r = decide([obs(15.0)], groups)
    assert r.status is Status.INSUFFICIENT and r.n == 19


def test_unknown_procedure_version_has_no_history_so_never_familiar():
    # Rule-level: empty stats (what an unknown version yields) can never be FAMILIAR.
    assert decide([obs(15.0)], []).status is not Status.FAMILIAR


def test_result_records_evidence_path_and_value():
    r = num(15.0, n=20)
    assert r.property_id == PID
    assert r.path_nodes == ("v", "c", PID)
    assert r.path_rels == ("ACTUATES", "HAS_PROPERTY")
    assert r.current_value == 15.0
    assert len(r.evidence_ids) == 20
    d = r.to_dict()
    assert d["status"] == "FAMILIAR" and d["reason"] == "OK"


# ---------------------------------------------------------------- precedence and flags

def pr(status, pid="p"):
    return PropertyResult(property_id=pid, status=status, reason=ReasonCode.OK)


ORDER = [Status.UNKNOWN, Status.INSUFFICIENT, Status.UNFAMILIAR, Status.FAMILIAR]


@pytest.mark.parametrize("a,b", list(itertools.combinations(ORDER, 2)))
def test_precedence_every_pair(a, b):
    # ORDER lists highest precedence first, so a must win over b in either input order.
    assert summarize([pr(a, "x"), pr(b, "y")])[0] is a
    assert summarize([pr(b, "x"), pr(a, "y")])[0] is a


@pytest.mark.parametrize("s", ORDER)
def test_precedence_same_status_pair(s):
    assert summarize([pr(s, "x"), pr(s, "y")])[0] is s
    assert summarize([pr(s)])[0] is s


def test_unknown_beats_insufficient_in_full_mix():
    assert summarize([pr(s, str(i)) for i, s in enumerate(reversed(ORDER))])[0] is Status.UNKNOWN


@pytest.mark.parametrize(
    "statuses,novelty,uncertainty",
    [
        ([Status.FAMILIAR], False, False),
        ([Status.UNFAMILIAR], True, False),
        ([Status.UNKNOWN], False, True),
        ([Status.INSUFFICIENT], False, True),
        ([Status.UNFAMILIAR, Status.UNKNOWN], True, True),
        ([Status.UNFAMILIAR, Status.INSUFFICIENT], True, True),
        ([Status.FAMILIAR, Status.UNFAMILIAR], True, False),
        ([Status.FAMILIAR, Status.UNKNOWN], False, True),
        ([Status.FAMILIAR, Status.INSUFFICIENT], False, True),
        ([Status.UNKNOWN, Status.INSUFFICIENT], False, True),
    ],
)
def test_flags_independent(statuses, novelty, uncertainty):
    _, n, u = summarize([pr(s, str(i)) for i, s in enumerate(statuses)])
    assert (n, u) == (novelty, uncertainty)


def test_unfamiliar_plus_unknown_summary_unknown_both_flags_true():
    summary, n, u = summarize([pr(Status.UNFAMILIAR, "a"), pr(Status.UNKNOWN, "b")])
    assert summary is Status.UNKNOWN and n is True and u is True


def test_summarize_empty_raises():
    with pytest.raises(ValueError):
        summarize([])


# ---------------------------------------------------------------- relabeling invariance

def _scenario(tmap, umap):
    """Fixed scenario; type labels and units mapped through tmap/umap."""
    props = [
        # (pid, type, unit, current value, group n, vmin, vmax, seen, age)
        ("a", "float", "C", 15.0, 20, 10.0, 20.0, (), 5),            # FAMILIAR
        ("b", "float", "bar", 3.0, 20, 1.0, 2.0, (), 5),             # UNFAMILIAR
        ("c", "float", "rpm", 100.0, 19, 50.0, 150.0, (), 5),        # INSUFFICIENT
        ("d", "category", None, "x", 25, None, None, ("x", "y"), 5),  # FAMILIAR
        ("e", "category", None, "z", 25, None, None, ("x", "y"), 5),  # UNFAMILIAR
        ("f", "bool", None, True, 30, None, None, (True,), 5),       # FAMILIAR
        ("g", "float", "C", 15.0, 20, 10.0, 20.0, (), 61),           # UNKNOWN stale
        ("h", "float", "C", 20.0, 20, 10.0, 20.0, (), 60),           # FAMILIAR (max, age 60)
    ]
    out = {}
    for pid, t, u, v, n, lo, hi, seen, age in props:
        t2, u2 = tmap.get(t, t), umap.get(u, u)
        ent = ClosureEntry(pid, ("v", pid), ("HAS_PROPERTY",), t2, u2)
        g = StatsGroup(t2, u2, n, n, lo, hi, tuple(seen), tuple(f"e{i}" for i in range(n)))
        o = CurrentObservation(pid, v, t2, u2, T0 - timedelta(seconds=age), False)
        out[pid] = decide_property(ent, [o], [g], DetectorConfig(), T0).status
    return out


def test_relabeling_types_and_units_leaves_statuses_unchanged():
    base = _scenario({}, {})
    assert base == {
        "a": Status.FAMILIAR, "b": Status.UNFAMILIAR, "c": Status.INSUFFICIENT,
        "d": Status.FAMILIAR, "e": Status.UNFAMILIAR, "f": Status.FAMILIAR,
        "g": Status.UNKNOWN, "h": Status.FAMILIAR,
    }
    relabeled = _scenario(
        {"float": "T_alpha", "category": "T_beta", "bool": "T_gamma"},
        {"C": "u1", "bar": "u2", "rpm": "u3"},
    )
    assert relabeled == base


def test_unit_relabeling_permutation_leaves_statuses_unchanged():
    base = _scenario({}, {})
    assert _scenario({}, {"C": "rpm", "bar": "C", "rpm": "bar"}) == base
