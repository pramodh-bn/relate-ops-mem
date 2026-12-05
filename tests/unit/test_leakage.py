"""Detector-visible leakage tests (task 9.3; Property 18).

Allowed in History_Fixtures: historical Execution outcomes (they equal the
Oracle's judgment). Prohibited in every detector-visible file: held-out
evaluation outcomes and labels, Oracle_Records, Private_Mapping entries,
relevance flags, relevant-property closures, removed or added corruption edges,
corruption references, and original values of masked observations.
Outcome keys are checked only in evaluation and topology files, not history.

Uses one small generated Topology (seed 4101) under ``tmp_path_factory``.
Nothing is written to ``fixtures/m1``.

**Validates: Requirements 6.2, 6.5, 6.6, 6.7, 6.11, 6.12, 6.13, 6.14, 6.15, 8.20**
"""

from __future__ import annotations

import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from opsmem.fixtures.canonical_json import canonical_dumps
from opsmem.fixtures.corruption import (
    VIEW_FILES,
    VIEW_FIXTURE_SUFFIXES,
    corrupt_graph,
    view_assignment,
)
from opsmem.fixtures.counterexamples import build_all_counterexamples
from opsmem.fixtures.generator import generate_evaluation, generate_history
from opsmem.fixtures.io import load_schema, write_fixture
from opsmem.fixtures.streams import TOPOLOGY_SEEDS, make_streams, stream_seeds
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.oracle import Oracle
from opsmem.simulator.topology import ROLES, TopologyGenerator

SEED = 4101
SHARED_IDENTIFIER_KEYS = frozenset(
    {"topology_id", "procedure_id", "state_id", "fixture_id", "schema_version"}
)
OUTCOME_NAMES = frozenset({"SUCCESS", "OVERLOAD", "THERMAL_FAILURE", "VERSION_INCOMPATIBLE"})
# Keys that must never appear in a detector-visible file, independent of the
# schemas (outcome is handled per kind: allowed only in history).
ALWAYS_FORBIDDEN_KEYS = frozenset(
    {
        "outcome_label", "oracle_record", "oracle_triggered", "triggered", "case_class",
        "regime", "latent_state", "relevant", "relevance", "relevance_flag",
        "relevant_property", "relevant_properties", "dependency_closure", "closure",
        "true_closure", "private_mapping", "load_property_id", "capacity_property_id",
        "temperature_property_id", "version_property_id", "true_edges", "removed_edges",
        "added_edges", "removed_count", "added_count", "corruption", "corruption_id",
        "corruption_spec_id", "corruption_spec", "original_value", "expected_outcome",
        "expectation", "labels", "role",
    }
)
SCHEMA_OF_KIND = {"topology": "detector_topology", "history": "history", "evaluation": "evaluation"}
KIND_OF_PART = {"topology.json": "topology", "history.json": "history", "evaluation.json": "evaluation"}


# ---------------------------------------------------------------- helpers

def _listify(obj: Any) -> Any:
    if isinstance(obj, (tuple, list)):
        return [_listify(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _listify(v) for k, v in obj.items()}
    return obj


def collect_keys(obj: Any, acc: set[str] | None = None) -> set[str]:
    acc = set() if acc is None else acc
    if isinstance(obj, dict):
        for k, v in obj.items():
            acc.add(k)
            collect_keys(v, acc)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            collect_keys(v, acc)
    return acc


def collect_strings(obj: Any, acc: set[str] | None = None) -> set[str]:
    acc = set() if acc is None else acc
    if isinstance(obj, str):
        acc.add(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            collect_strings(v, acc)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            collect_strings(v, acc)
    return acc


def schema_keys(schema_name: str) -> set[str]:
    out: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict):
                out.update(props)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(load_schema(schema_name))
    return out


def detector_topology_obj(topo, gen: TopologyGenerator) -> dict[str, Any]:
    obj = _listify(gen.to_detector_visible(topo).to_dict())
    slot = view_assignment(topo.seed)["clean"]
    obj["fixture_id"] = f"{topo.topology_id}-{VIEW_FIXTURE_SUFFIXES[slot]}"
    obj["schema_version"] = "1"
    return obj


class Bundle:
    """One topology's in-memory fixtures, detector-visible and private."""

    def __init__(self, seed: int) -> None:
        gen = TopologyGenerator()
        self.topo = gen.generate(seed)
        tid = self.topo.topology_id
        streams = make_streams(seed)
        self.history, self.hstats = generate_history(self.topo, streams["history"])
        self.evaluation, self.labels = generate_evaluation(
            self.topo, streams["evaluation"], streams["masking"]
        )
        self.corr = corrupt_graph(
            self.topo,
            streams["corruption"],
            seed=stream_seeds(seed)["corruption"],
            corruption_id=f"{tid}-corruption",
            fixture_id=f"{tid}-corruption-spec",
            detector_fixture_id=f"{tid}-{VIEW_FIXTURE_SUFFIXES[view_assignment(seed)['corrupted']]}",
        )
        self.true_topology = _listify(self.topo.to_dict())
        self.detector_topology = detector_topology_obj(self.topo, gen)

    def detector_files(self) -> dict[str, tuple[str, Any]]:
        """relative path -> (kind, object) for every detector-visible file."""
        slots = view_assignment(self.topo.seed)
        files: dict[str, tuple[str, Any]] = {
            VIEW_FILES[slots["clean"]]: ("topology", self.detector_topology),
            VIEW_FILES[slots["corrupted"]]: ("topology", self.corr.detector_topology),
            "evaluation.json": ("evaluation", self.evaluation),
        }
        for role in ROLES:
            files[f"history_{role}.json"] = ("history", self.history["full"][role])
            files[f"history_{role}_sparse.json"] = ("history", self.history["sparse"][role])
        return files

    def private_key_universe(self) -> set[str]:
        keys = collect_keys(self.labels) | collect_keys(self.true_topology)
        keys |= collect_keys(self.corr.spec)
        return keys


@lru_cache(maxsize=None)
def bundle(seed: int) -> Bundle:
    return Bundle(seed)


@lru_cache(maxsize=None)
def counterexamples() -> dict[str, Any]:
    return build_all_counterexamples()


def forbidden_keys_for(kind: str, private_keys: set[str]) -> set[str]:
    """Keys that must not appear in a detector-visible file of ``kind``."""
    allowed = schema_keys(SCHEMA_OF_KIND[kind]) | SHARED_IDENTIFIER_KEYS
    forbidden = (set(ALWAYS_FORBIDDEN_KEYS) | set(private_keys)) - allowed
    if kind != "history":
        forbidden.add("outcome")  # historical outcomes are allowed only in history
    else:
        forbidden.discard("outcome")
    return forbidden


def find_leaks(kind: str, obj: Any, private_keys: set[str], private_strings: set[str]) -> list[str]:
    """Return every leak found in one detector-visible object."""
    obj = json.loads(canonical_dumps(obj).decode("utf-8"))
    leaks = []
    keys = collect_keys(obj)
    for k in sorted(keys & forbidden_keys_for(kind, private_keys)):
        leaks.append(f"forbidden key {k!r}")
    for k in sorted(keys - schema_keys(SCHEMA_OF_KIND[kind]) - SHARED_IDENTIFIER_KEYS):
        leaks.append(f"key {k!r} not declared in the {kind} schema")
    strings = collect_strings(obj)
    for s in sorted(strings & private_strings):
        leaks.append(f"private string {s!r}")
    if kind != "history":
        for s in sorted(strings & OUTCOME_NAMES):
            leaks.append(f"outcome value {s!r}")
    return leaks


def private_strings_of(b: Bundle) -> set[str]:
    return {b.corr.spec["corruption_id"], b.corr.spec["fixture_id"]}


# ---------------------------------------------------------------- fixtures

@pytest.fixture(scope="module")
def b() -> Bundle:
    return bundle(SEED)


@pytest.fixture(scope="module")
def written(tmp_path_factory, b: Bundle) -> Path:
    """Detector-visible files written under tmp (never fixtures/m1)."""
    root = tmp_path_factory.mktemp("leakage") / "m1"
    schemas = {k: SCHEMA_OF_KIND[k] for k in SCHEMA_OF_KIND}
    for rel, (kind, obj) in b.detector_files().items():
        write_fixture(root / b.topo.topology_id / rel, obj, schemas[kind])
    for name, entry in counterexamples().items():
        for part, obj in entry["detector_visible"].items():
            write_fixture(root / "counterexamples" / name / part, obj, entry["schemas"][part])
    return root


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _cx_private_keys() -> set[str]:
    keys: set[str] = set()
    for entry in counterexamples().values():
        for obj in entry["private"].values():
            keys |= collect_keys(obj)
    return keys


def _all_private_keys(b: Bundle) -> set[str]:
    return b.private_key_universe() | _cx_private_keys()


def _detector_files_on_disk(written: Path, b: Bundle):
    """Yield (relpath, kind, parsed object) for every written detector-visible file."""
    for path in sorted(written.rglob("*.json")):
        kind = KIND_OF_PART.get(path.name)
        if kind is None:
            rel = path.relative_to(written / b.topo.topology_id).as_posix() if (
                written / b.topo.topology_id in path.parents
            ) else path.name
            kind = (
                "history" if path.name.startswith("history")
                else "evaluation" if path.name.startswith("evaluation")
                else "topology"
            )
        yield path.relative_to(written).as_posix(), kind, _read(path)


# ---------------------------------------------------------------- tests

def test_writes_stay_under_tmp(written: Path):
    repo_fixtures = Path(__file__).resolve().parents[2] / "fixtures" / "m1"
    assert repo_fixtures not in written.parents and written != repo_fixtures


def test_every_history_record_has_outcome_equal_to_oracle(b: Bundle):
    oracle = Oracle()
    checked = 0
    for variant in ("full", "sparse"):
        for role in ROLES:
            proc = next(p for p in b.topo.procedures if p.role == role)
            for ex in b.history[variant][role]["executions"]:
                assert ex.get("outcome") in OUTCOME_NAMES
                values = {o["property_id"]: o["value"] for o in ex["observations"]}
                state = resolve_latent_state(
                    b.topo, proc.procedure_id, values, procedure_version=ex["procedure_version_id"]
                )
                assert ex["outcome"] == oracle.evaluate(state).outcome.value
                checked += 1
    assert checked > 0


def test_history_files_on_disk_carry_outcomes(written: Path, b: Bundle):
    files = [p for p in written.glob(f"{b.topo.topology_id}/history_*.json")]
    assert files
    for p in files:
        for ex in _read(p)["executions"]:
            assert isinstance(ex["outcome"], str)


def test_detector_visible_primary_files_have_no_leaks(written: Path, b: Bundle):
    private_keys = _all_private_keys(b)
    private_strings = private_strings_of(b)
    seen = 0
    for rel, kind, obj in _detector_files_on_disk(written, b):
        assert find_leaks(kind, obj, private_keys, private_strings) == [], rel
        seen += 1
    assert seen >= 7


@pytest.mark.parametrize("kind_filter", ["evaluation", "topology"])
def test_no_outcome_key_in_evaluation_or_topology_files(written: Path, b: Bundle, kind_filter: str):
    n = 0
    for rel, kind, obj in _detector_files_on_disk(written, b):
        if kind != kind_filter:
            continue
        keys = collect_keys(obj)
        assert "outcome" not in keys and "outcome_label" not in keys, rel
        assert not collect_strings(obj) & OUTCOME_NAMES, rel
        n += 1
    assert n > 0


@pytest.mark.parametrize(
    "key_group",
    [
        ("oracle_record", "triggered", "oracle_triggered"),
        ("private_mapping", "load_property_id", "capacity_property_id",
         "temperature_property_id", "version_property_id"),
        ("relevant", "relevance", "relevance_flag", "relevant_properties", "role"),
        ("dependency_closure", "closure", "true_closure", "true_edges"),
        ("removed_edges", "added_edges", "removed_count", "added_count"),
        ("corruption", "corruption_id", "corruption_spec_id", "corruption_spec"),
        ("original_value", "latent_state", "labels", "regime", "case_class"),
    ],
)
def test_each_prohibited_key_is_absent_from_every_detector_file(written: Path, b: Bundle, key_group):
    for rel, _kind, obj in _detector_files_on_disk(written, b):
        assert not collect_keys(obj) & set(key_group), rel


def test_property_ownership_and_targets_have_only_declared_fields(b: Bundle):
    topo = b.detector_topology
    for entry in topo["property_ownership"]:
        assert set(entry) == {"property_id", "component_id", "type", "unit"}
    for entry in topo["procedure_targets"]:
        assert set(entry) == {"procedure_id", "version", "target_component_id"}


def test_corrupted_topology_has_same_shape_and_no_corruption_reference(b: Bundle):
    clean, corrupted = b.detector_topology, b.corr.detector_topology
    assert collect_keys(clean) == collect_keys(corrupted)
    spec = b.corr.spec
    removed = {(e["from_id"], e["to_id"]) for e in spec["removed_edges"]}
    added = {(e["from_id"], e["to_id"]) for e in spec["added_edges"]}
    assert removed and added  # exercise both prohibitions
    graph = {(e["from_id"], e["to_id"]) for e in corrupted["observed_graph"]}
    assert not graph & removed
    assert added <= graph
    # The corrupted file carries no marker that distinguishes added edges.
    assert all(set(e) == {"from_id", "to_id"} for e in corrupted["observed_graph"])
    text = canonical_dumps(corrupted).decode("utf-8")
    assert spec["corruption_id"] not in text and spec["fixture_id"] not in text


def test_masked_observations_never_expose_original_values(b: Bundle, monkeypatch):
    import opsmem.fixtures.masking as masking

    def no_mask(observations, masking_rng, rate=masking.MASK_RATE):
        for _ in observations:
            masking_rng.random()  # keep the stream consumption identical
        return [{**o, "masked": False} for o in observations]

    streams = make_streams(SEED)
    with monkeypatch.context() as m:
        m.setattr(masking, "mask_observations", no_mask)
        unmasked, _ = generate_evaluation(b.topo, streams["evaluation"], streams["masking"])

    masked_seen = 0
    for real, orig in zip(b.evaluation["states"], unmasked["states"]):
        assert real["state_id"] == orig["state_id"]
        for ro, oo in zip(real["observations"], orig["observations"]):
            assert ro["property_id"] == oo["property_id"]
            if ro["masked"]:
                masked_seen += 1
                assert ro["value"] is None
                assert oo["value"] is not None
                assert {k: v for k, v in ro.items() if k not in ("value", "masked")} == {
                    k: v for k, v in oo.items() if k not in ("value", "masked")
                }
            else:
                assert ro["value"] == oo["value"]
    assert masked_seen > 0


def test_counterexample_detector_files_have_no_leaks(written: Path, b: Bundle):
    private_keys = _all_private_keys(b)
    private_strings = private_strings_of(b)
    cx_files = sorted((written / "counterexamples").rglob("*.json"))
    assert cx_files
    for path in cx_files:
        kind = KIND_OF_PART[path.name]
        assert find_leaks(kind, _read(path), private_keys, private_strings) == [], str(path)


def test_holdout_outcomes_and_labels_absent_from_detector_files(written: Path, b: Bundle):
    holdout = counterexamples()["holdouts"]
    held_labels = holdout["private"]["labels.json"]
    assert held_labels["labels"]
    for rel, kind, obj in _detector_files_on_disk(written, b):
        keys = collect_keys(obj)
        if kind != "history":
            assert "outcome" not in keys, rel
        assert not keys & {"computed_class", "specified_class", "class_agrees", "oracle_triggered"}, rel


def test_no_label_file_key_beyond_shared_identifiers(b: Bundle):
    label_keys = collect_keys(b.labels) | collect_keys(counterexamples()["holdouts"]["private"]["labels.json"])
    extra = label_keys - SHARED_IDENTIFIER_KEYS
    assert extra  # sanity: label files really carry private keys
    for rel, (kind, obj) in b.detector_files().items():
        leaked = collect_keys(obj) & extra
        if kind == "history":
            leaked -= {"outcome"}
        assert not leaked, (rel, leaked)
    for name, entry in counterexamples().items():
        for part, obj in entry["detector_visible"].items():
            leaked = collect_keys(obj) & extra
            if KIND_OF_PART[part] == "history":
                leaked -= {"outcome"}
            assert not leaked, (name, part, leaked)


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def test_evaluation_observations_are_later_than_history(b: Bundle):
    history_latest = max(
        _parse(ex["action_time"])
        for role in ROLES
        for ex in b.history["full"][role]["executions"]
    )
    for state in b.evaluation["states"]:
        assert _parse(state["decision_time"]) > history_latest
        for o in state["observations"]:
            assert _parse(o["observed_at"]) > history_latest


def test_no_identifier_appears_in_more_than_one_topology():
    gen = TopologyGenerator()
    seen: dict[str, str] = {}
    for seed in (4101, 4102, 4103):
        topo = gen.generate(seed)
        vis = detector_topology_obj(topo, gen)
        ids = set()
        for c in vis["components"]:
            ids.add(c["component_id"])
        for p in vis["property_ownership"]:
            ids.add(p["property_id"])
        for t in vis["procedure_targets"]:
            ids.update((t["procedure_id"], t["version"]))
        for p in topo.procedures:
            ids.update((p.procedure_id, p.version_id))
        for i in ids:
            assert i not in seen or seen[i] == topo.topology_id, (i, seen.get(i), topo.topology_id)
            seen[i] = topo.topology_id
    assert len(seen) > 20


def test_no_held_out_state_id_in_history(written: Path, b: Bundle):
    held_ids = {
        s["state_id"] for s in counterexamples()["holdouts"]["detector_visible"]["evaluation.json"]["states"]
    }
    held_ids |= {s["state_id"] for s in b.evaluation["states"]}
    assert held_ids
    for rel, kind, obj in _detector_files_on_disk(written, b):
        if kind != "history":
            continue
        text = json.dumps(obj)
        for sid in held_ids:
            assert sid not in text, (rel, sid)
        for ex in obj["executions"]:
            assert ex["execution_id"] not in held_ids


# ---------------------------------------------------------------- negative self-tests

def test_leak_detector_can_fail():
    b0 = bundle(SEED)
    pk, ps = _all_private_keys(b0), private_strings_of(b0)
    evaluation = json.loads(canonical_dumps(b0.evaluation))
    evaluation["states"][0]["outcome"] = "SUCCESS"
    assert find_leaks("evaluation", evaluation, pk, ps)
    topology = json.loads(canonical_dumps(b0.detector_topology))
    topology["property_ownership"][0]["relevant"] = True
    assert find_leaks("topology", topology, pk, ps)
    history = json.loads(canonical_dumps(b0.history["full"]["procedure_1"]))
    assert find_leaks("history", history, pk, ps) == []
    history["executions"][0]["oracle_record"] = {"outcome": "SUCCESS"}
    assert find_leaks("history", history, pk, ps)


# ---------------------------------------------------------------- Property 18

@settings(
    max_examples=4,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(seed=st.sampled_from(list(TOPOLOGY_SEEDS)))
def test_property_18_detector_visible_fixtures_never_contain_private_only_fields(seed: int):
    """Property 18: private-only fields (historical outcomes excluded) never appear.

    **Validates: Requirements 6.2, 6.11, 6.12, 6.13, 6.15**
    """
    bd = bundle(seed)
    pk = bd.private_key_universe() | _cx_private_keys()
    ps = private_strings_of(bd)
    for rel, (kind, obj) in bd.detector_files().items():
        assert find_leaks(kind, obj, pk, ps) == [], (seed, rel)


# ---------------------------------------------------------------- neutral names

def _fixture_ids(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "fixture_id" and isinstance(v, str):
                out.append(v)
            out.extend(_fixture_ids(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_fixture_ids(v))
    return out


@pytest.mark.parametrize("seed", [4101, 4102])
def test_detector_visible_names_and_fixture_ids_do_not_reveal_corruption(seed: int):
    """No detector-visible file name or fixture_id contains "corrupt"."""
    bd = bundle(seed)
    names = list(bd.detector_files())
    ids = [fid for _, (_, obj) in bd.detector_files().items() for fid in _fixture_ids(obj)]
    for name, entry in counterexamples().items():
        names.append(f"counterexamples/{name}")
        for part, obj in entry["detector_visible"].items():
            names.append(f"counterexamples/{name}/{part}")
            ids.extend(_fixture_ids(obj))
    assert names and ids
    for s in names + ids:
        assert "corrupt" not in s.lower(), s


def test_topology_view_names_are_neutral_and_assignment_alternates():
    # Both variants follow one naming pattern; the pair is not distinguishable by name.
    assert set(VIEW_FILES) == {"topology_view_1.json", "topology_view_2.json"}
    clean_slots = set()
    for seed in TOPOLOGY_SEEDS:
        slots = view_assignment(seed)
        assert {slots["clean"], slots["corrupted"]} == {0, 1}
        assert view_assignment(seed) == slots  # deterministic
        clean_slots.add(slots["clean"])
    assert clean_slots == {0, 1}  # file order does not reveal the variant
    b0 = bundle(SEED)
    assert b0.corr.spec["clean_view_file"] != b0.corr.spec["corrupted_view_file"]
    assert {b0.corr.spec["clean_view_file"], b0.corr.spec["corrupted_view_file"]} == set(VIEW_FILES)
    assert set(b0.detector_files()) >= set(VIEW_FILES)
    ids = [b0.detector_topology["fixture_id"], b0.corr.detector_topology["fixture_id"]]
    assert len(set(ids)) == 2
