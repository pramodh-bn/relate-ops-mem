"""Detector-visible leakage tests (task 9.3; Property 18).

Allowed in History_Fixtures: historical Execution outcomes (they equal the
Oracle's judgment). Prohibited in every detector-visible file: held-out
evaluation outcomes and labels, Oracle_Records, Private_Mapping entries,
relevance flags, relevant-property closures, removed or added corruption edges,
corruption references, and original values of masked observations.
Outcome keys are checked only in evaluation and topology files, not history.

Uses one small generated Topology (seed 4101) under ``tmp_path_factory``.
Nothing is written to ``fixtures/m1``.

ADR-004 naming tests (end of file) check that detector-visible ids, fixture_ids,
paths and file names carry no role suffix, relevance word or category word, and
that the id projection leaves every sampled value unchanged.

**Validates: Requirements 6.2, 6.5, 6.6, 6.7, 6.11, 6.12, 6.13, 6.14, 6.15, 8.20**
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from opsmem.fixtures.canonical_json import canonical_dumps
from opsmem.fixtures.corruption import (
    VIEW_FILES,
    VIEW_FIXTURE_SUFFIXES,
    corrupt_graph,
    view_assignment,
)
from opsmem.fixtures.counterexamples import (
    CX_IDS,
    FIXTURE_NAMES,
    TOPOLOGY_SEED as CX_TOPOLOGY_SEED,
    assign_cx_ids,
    build_all_counterexamples,
)
from opsmem.fixtures.generator import generate_evaluation, generate_history
from opsmem.fixtures.io import load_schema, write_fixture
from opsmem.fixtures.projection import (
    CONTRACT_ROLES,
    ProjectionError,
    build_id_map,
    id_map_file,
    project_visible,
)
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
    """One topology's in-memory fixtures, detector-visible and private.

    ``history``, ``evaluation``, ``detector_topology`` and ``corr`` hold INTERNAL
    property ids (what the generator produces). ``detector_files()`` returns the
    projected, detector-visible objects exactly as the CLI writes them.
    """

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
        self.id_map = build_id_map(self.topo)

    def detector_files(self) -> dict[str, tuple[str, Any]]:
        """relative path -> (kind, object) for every detector-visible file."""
        slots = view_assignment(self.topo.seed)
        vis = lambda obj: project_visible(obj, self.id_map)  # noqa: E731
        files: dict[str, tuple[str, Any]] = {
            VIEW_FILES[slots["clean"]]: ("topology", vis(self.detector_topology)),
            VIEW_FILES[slots["corrupted"]]: ("topology", vis(self.corr.detector_topology)),
            "evaluation.json": ("evaluation", vis(self.evaluation)),
        }
        for role in ROLES:
            files[f"history_{role}.json"] = ("history", vis(self.history["full"][role]))
            files[f"history_{role}_sparse.json"] = ("history", vis(self.history["sparse"][role]))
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
    """Counterexample entries with INTERNAL property ids (builders' output)."""
    return build_all_counterexamples()


@lru_cache(maxsize=None)
def cx_id_map() -> dict[str, str]:
    return build_id_map(TopologyGenerator().generate(CX_TOPOLOGY_SEED))


def visible_cx_part(name: str, part: str) -> Any:
    """A counterexample visible part exactly as the CLI writes it (projected)."""
    return project_visible(counterexamples()[name]["detector_visible"][part], cx_id_map())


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
        for part in entry["detector_visible"]:
            write_fixture(
                root / "counterexamples" / entry["cx_id"] / part,
                visible_cx_part(name, part),
                entry["schemas"][part],
            )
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
        for part in entry["detector_visible"]:
            obj = visible_cx_part(name, part)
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
        vis = project_visible(detector_topology_obj(topo, gen), build_id_map(topo))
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
        s["state_id"] for s in visible_cx_part("holdouts", "evaluation.json")["states"]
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
        cx = entry["cx_id"]
        names.append(f"counterexamples/{cx}")
        for part in entry["detector_visible"]:
            names.append(f"counterexamples/{cx}/{part}")
            ids.extend(_fixture_ids(visible_cx_part(name, part)))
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


# ---------------------------------------------------------------- ADR-004 naming leaks

# Role suffixes, relevance words and category words that must not appear in any
# detector-visible id, fixture_id, path or file name.
FORBIDDEN_NAME_WORDS = (
    "load", "capacity", "temperature", "version", "vibration", "unrelated",
    "holdout", "mixed", "regime", "missing", "edge", "empty", "closure",
    "unknown", "duplicate", "conflict", "corrupt",
    # remaining role and unrelated-property suffixes the generator uses internally
    "component_version", "humidity", "fan_speed", "voltage", "current",
    "pressure", "uptime", "error_count", "relevant",
)
OPAQUE_ID = re.compile(r"^t\d+-p\d{2}$")
ALL_SEEDS = tuple(TOPOLOGY_SEEDS)


def _id_strings(obj: Any) -> list[str]:
    """Every string value held under an id-like key (``*_id``, ``version``)."""
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and (k.endswith("_id") or k == "version"):
                out.append(v)
            else:
                out.extend(_id_strings(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_id_strings(v))
    return out


def _assert_no_forbidden_word(strings, where: str) -> None:
    for s in strings:
        low = s.lower()
        for word in FORBIDDEN_NAME_WORDS:
            assert word not in low, f"{where}: {s!r} contains {word!r}"


def test_visible_ids_fixture_ids_paths_and_file_names_carry_no_role_or_category_word(
    written: Path, b: Bundle
):
    n_ids = 0
    for path in sorted(written.rglob("*.json")):
        rel = path.relative_to(written).as_posix()
        # path components and the file name, each checked separately
        _assert_no_forbidden_word(rel.split("/"), f"path {rel}")
        ids = _id_strings(_read(path))
        assert ids, rel
        _assert_no_forbidden_word(ids, rel)
        n_ids += len(ids)
    assert n_ids > 500
    cx_dirs = sorted(p.name for p in (written / "counterexamples").iterdir())
    assert cx_dirs and all(re.fullmatch(r"cx\d{2}", d) for d in cx_dirs)
    # every visible property id is either opaque or a readable contract input
    seen_opaque = seen_contract = 0
    for path in written.rglob("*.json"):
        for pid in _property_ids(_read(path)):
            if OPAQUE_ID.match(pid):
                seen_opaque += 1
            else:
                assert pid.rsplit("-", 1)[1] in CONTRACT_ROLES, pid
                seen_contract += 1
    assert seen_opaque and seen_contract


def _property_ids(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "property_id":
                out.append(v)
            else:
                out.extend(_property_ids(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_property_ids(v))
    return out


@pytest.mark.parametrize("seed", ALL_SEEDS)
def test_visible_topology_ids_carry_no_role_word_and_order_is_uncorrelated_with_role(seed: int):
    gen = TopologyGenerator()
    topo = gen.generate(seed)
    idm = build_id_map(topo)
    vis = project_visible(detector_topology_obj(topo, gen), idm)
    _assert_no_forbidden_word(_id_strings(vis), f"topology {seed}")
    ids = [o["property_id"] for o in vis["property_ownership"]]
    assert ids == sorted(ids)  # list order follows visible ids, not internal (role) order
    relevant_vis = {idm[p.property_id] for p in topo.properties if p.relevant}
    assert len(relevant_vis) == 6  # 2 shared-PSU properties + temperature and version of 2 targets
    opaque = sorted(v for v in idm.values() if OPAQUE_ID.match(v))
    assert len(opaque) == 22
    ranks = sorted(opaque.index(v) + 1 for v in relevant_vis)
    # relevant ids are not the first (or last) ones in visible id order
    assert ranks != list(range(1, 7)) and ranks != list(range(17, 23)), (seed, ranks)
    assert not set(opaque[:4]) <= relevant_vis, seed  # the first four opaque ids are not the relevant ones
    ownership_order = [o["property_id"] for o in vis["property_ownership"] if OPAQUE_ID.match(o["property_id"])]
    assert ownership_order == opaque


def test_visible_id_order_is_uncorrelated_with_role_and_internal_order_across_topologies():
    gen = TopologyGenerator()
    mean_ranks, rhos = [], []
    for seed in ALL_SEEDS:
        topo = gen.generate(seed)
        idm = build_id_map(topo)
        opaque = sorted(v for v in idm.values() if OPAQUE_ID.match(v))
        internal = [p.property_id for p in topo.properties if OPAQUE_ID.match(idm[p.property_id])]
        vis_rank = [opaque.index(idm[i]) + 1 for i in internal]  # internal order = role order
        n = len(vis_rank)
        d2 = sum((a - c) ** 2 for a, c in zip(vis_rank, range(1, n + 1)))
        rhos.append(1 - 6 * d2 / (n * (n * n - 1)))
        mean_ranks += [opaque.index(idm[p.property_id]) + 1 for p in topo.properties if p.relevant]
    pooled = sum(mean_ranks) / len(mean_ranks)
    assert 9.0 < pooled < 14.0, pooled  # centre of 1..22 is 11.5
    assert max(abs(r) for r in rhos) < 0.6, rhos
    assert sum(abs(r) for r in rhos) / len(rhos) < 0.3, rhos


def test_id_map_is_deterministic_bijective_sha256_ordered_and_keeps_contract_inputs():
    gen = TopologyGenerator()
    for seed in (4101, 4106):
        topo = gen.generate(seed)
        m1, m2 = build_id_map(topo), build_id_map(gen.generate(seed))
        assert m1 == m2 and list(m1) == list(m2)
        assert set(m1) == {p.property_id for p in topo.properties}
        assert len(set(m1.values())) == len(m1)  # bijection
        by_id = {p.property_id: p for p in topo.properties}
        opaque_internal = sorted(
            (i for i, p in by_id.items() if p.role not in CONTRACT_ROLES),
            key=lambda i: hashlib.sha256(i.encode("utf-8")).hexdigest(),
        )
        assert [m1[i] for i in opaque_internal] == [f"{topo.topology_id}-p{n:02d}" for n in range(1, 23)]
        for i, p in by_id.items():
            if p.role in CONTRACT_ROLES:
                assert m1[i] == i  # readable; named after the target component
        content = id_map_file(topo, m1)
        assert content["opaque_count"] == 22 and len(content["readable_contract_inputs"]) == 6
    with pytest.raises(ProjectionError):
        project_visible({"property_id": "t4101-nope"}, build_id_map(gen.generate(4101)))


def test_projection_is_deterministic_and_leaves_sampled_values_unchanged(b: Bundle):
    inv = {v: k for k, v in b.id_map.items()}
    assert len(inv) == len(b.id_map)
    # deterministic
    assert project_visible(b.evaluation, b.id_map) == project_visible(b.evaluation, build_id_map(b.topo))
    assert canonical_dumps(project_visible(b.history["full"]["procedure_1"], b.id_map)) == canonical_dumps(
        project_visible(b.history["full"]["procedure_1"], b.id_map)
    )
    # history: values (and type, unit, time, conflict flag) per internal id are identical
    checked = 0
    for variant in ("full", "sparse"):
        for role in ROLES:
            raw = b.history[variant][role]
            vis = project_visible(raw, b.id_map)
            assert len(raw["executions"]) == len(vis["executions"])
            for rex, vex in zip(raw["executions"], vis["executions"]):
                assert {k: v for k, v in rex.items() if k != "observations"} == {
                    k: v for k, v in vex.items() if k != "observations"
                }
                before = {o["property_id"]: o for o in rex["observations"]}
                after = {inv[o["property_id"]]: {**o, "property_id": inv[o["property_id"]]} for o in vex["observations"]}
                assert before == after
                checked += len(before)
    assert checked > 1000
    # evaluation: masks and values per internal id are identical
    for rs, vs in zip(b.evaluation["states"], project_visible(b.evaluation, b.id_map)["states"]):
        before = {o["property_id"]: o for o in rs["observations"]}
        after = {inv[o["property_id"]]: {**o, "property_id": inv[o["property_id"]]} for o in vs["observations"]}
        assert before == after
    # the projected files still validate against the unchanged schemas
    for rel, (kind, obj) in b.detector_files().items():
        schema = load_schema(SCHEMA_OF_KIND[kind])
        assert not list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(
            json.loads(canonical_dumps(obj).decode("utf-8"))
        )), rel


def test_projected_history_still_matches_h0_and_relate_style_id_lookups(b: Bundle):
    """Ids stay consistent across topology, history and evaluation files of one topology."""
    files = b.detector_files()
    topo_ids = {
        o["property_id"]
        for rel, (kind, obj) in files.items()
        if kind == "topology"
        for o in obj["property_ownership"]
    }
    assert len(topo_ids) == 28
    for rel, (kind, obj) in files.items():
        if kind == "topology":
            continue
        assert set(_property_ids(obj)) == topo_ids, rel
    # matching by identical id still finds the shared properties (h0 compares ids only)
    from opsmem.fixtures.h0 import match_h0_history

    own = files["history_procedure_1.json"][1]
    foreign = files["history_procedure_2.json"][1]
    res = match_h0_history(own, foreign, topo_ids)
    assert set(res.shared_properties) == topo_ids


def test_counterexample_ids_are_neutral_fixed_and_do_not_encode_category():
    assert assign_cx_ids() == CX_IDS == assign_cx_ids()
    assert sorted(CX_IDS.values()) == [f"cx{i:02d}" for i in range(1, 8)]
    assert set(CX_IDS) == set(FIXTURE_NAMES)
    entries = counterexamples()
    # numbers neither follow the definition order nor group by category
    assert [CX_IDS[n] for n in FIXTURE_NAMES] != sorted(CX_IDS.values())
    by_cx = {CX_IDS[n]: entries[n]["category"] for n in FIXTURE_NAMES}
    ordered = [by_cx[c] for c in sorted(by_cx)]
    assert ordered != sorted(ordered) and ordered != sorted(ordered, reverse=True)
    for name, entry in entries.items():
        assert entry["cx_id"] == CX_IDS[name]
        for part in entry["detector_visible"]:
            obj = visible_cx_part(name, part)
            _assert_no_forbidden_word(_id_strings(obj), f"{name}/{part}")
            for sid in _id_strings(obj):
                assert not re.search(r"-(h|m|u)\d{3}$", sid), sid  # old category-letter state ids
        # private parts keep the same neutral state ids so labels still join
        for obj in entry["private"].values():
            for sid in _id_strings(obj):
                assert not re.search(r"-(h|m|u)\d{3}$", sid), sid


def test_naming_leak_checks_can_fail():
    """The word and order checks reject the pre-ADR-004 names."""
    topo = TopologyGenerator().generate(SEED)
    internal = [p.property_id for p in topo.properties]
    for word_id in ("t4101-psu02-load_w", "t4101-c01-vibration", "t4101-c01-component_version"):
        assert word_id in internal
        with pytest.raises(AssertionError):
            _assert_no_forbidden_word([word_id], "old id")
    for old_fixture_id in ("t4101-holdouts", "t4101-mixed-regime-query", "t4101-missing-edge-topology",
                           "t4101-unknown-version", "t4101-empty-closure-topology",
                           "t4101-history-duplicates-conflicts"):
        with pytest.raises(AssertionError):
            _assert_no_forbidden_word([old_fixture_id], "old fixture id")
    # internal id order is role order: its relevant ids are clustered, unlike the visible order
    idm = build_id_map(topo)
    relevant_internal_rank = sorted(i + 1 for i, p in enumerate(topo.properties) if p.relevant)
    assert relevant_internal_rank != sorted(
        sorted(v for v in idm.values() if OPAQUE_ID.match(v)).index(idm[p.property_id]) + 1
        for p in topo.properties
        if p.relevant
    )
