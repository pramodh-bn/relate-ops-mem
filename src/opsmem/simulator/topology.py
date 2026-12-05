"""Deterministic topology generator (M1, Requirement 2).

Imports: standard library only. Pure function of the seed.

Draw order (one ``random.Random(seed)`` per ``generate`` call; the order below
is fixed and every draw is made unconditionally unless stated):

 1. n_psu          = rng.randint(2, 3)
 2. n_actuated     = rng.randint(4, 8)
 3. shared_psu     = rng.randrange(n_psu)            (index of the Shared PSU)
 4. targets        = rng.sample(range(n_actuated), 2) -> (procedure_1 target,
                     procedure_2 target), in that order
 5. unrelated      = rng.choice(sorted non-target actuated indices)
                     (the guaranteed unrelated component)
 6. for role in (procedure_1, procedure_2):
      a. via = rng.random() < 0.5   (route through an intermediate component)
      b. only if via is True and candidates exist (actuated components that
         are neither target nor the unrelated component, ascending index):
         intermediate = rng.choice(candidates)
 7. unrelated component's PSU = rng.choice(non-shared PSU indices, ascending)
 8. for each remaining actuated component (not target, not intermediate, not
    the unrelated one), ascending index: psu = rng.randrange(n_psu)
 9. Private_Mapping resolution and property assignment: no draws (a lookup
    over the structure fixed by steps 1-8).

Edges point from a dependent to what it depends on:
target -> [intermediate ->] shared PSU. Observed edges equal true edges.

Identifiers are namespaced by topology id ``t<seed>``. The Private_Mapping is
keyed by procedure ROLE ("procedure_1" / "procedure_2"), the keys of the
Oracle's ACTION_DRAW_W; the namespaced ``procedure_id`` is
``t<seed>-procedure_<n>``.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass
from typing import Any, Sequence

ROLES: tuple[str, str] = ("procedure_1", "procedure_2")
DEFAULT_SEEDS: tuple[int, ...] = tuple(range(4101, 4113))
INITIAL_VERSION = "v1"

# (suffix, type, unit) for the eight unrelated properties on each target.
UNRELATED_SPECS: tuple[tuple[str, str, str], ...] = (
    ("vibration", "float", "mm/s"),
    ("humidity", "float", "%"),
    ("fan_speed", "float", "rpm"),
    ("voltage", "float", "V"),
    ("current", "float", "A"),
    ("pressure", "float", "kPa"),
    ("uptime", "float", "h"),
    ("error_count", "float", "count"),
)
# (suffix, type) for contract-input properties on each target.
CONTRACT_SPECS: tuple[tuple[str, str], ...] = (
    ("availability", "bool"),
    ("maintenance", "bool"),
    ("permission", "bool"),
)


class TopologyGenerationError(Exception):
    def __init__(self, seed: int, constraint: str):
        super().__init__(f"seed {seed}: violated constraint: {constraint}")
        self.seed = seed
        self.constraint = constraint


@dataclass(frozen=True)
class Component:
    component_id: str
    kind: str  # "psu" | "actuated"


@dataclass(frozen=True)
class Edge:
    from_id: str
    to_id: str


@dataclass(frozen=True)
class PropertySpec:
    """Full (private) property record. ``relevant``/``role`` are True_Topology only."""

    property_id: str
    component_id: str
    type: str
    unit: str | None
    relevant: bool
    role: str  # load_w|capacity_w|temperature_c|component_version|unrelated|availability|maintenance|permission


@dataclass(frozen=True)
class ProcedureSpec:
    procedure_id: str  # namespaced, e.g. t4101-procedure_1
    role: str  # "procedure_1" | "procedure_2"
    version_id: str  # namespaced procedure version id
    target_component_id: str


@dataclass(frozen=True)
class PrivateMapping:
    """Simple lookups keyed by procedure role. No physics."""

    load_property_id: dict[str, str]
    capacity_property_id: dict[str, str]
    temperature_property_id: dict[str, str]
    version_property_id: dict[str, str]


@dataclass(frozen=True)
class TrueTopology:
    topology_id: str
    seed: int
    psus: tuple[Component, ...]
    components: tuple[Component, ...]  # all components, PSUs included
    procedures: tuple[ProcedureSpec, ...]
    properties: tuple[PropertySpec, ...]
    true_edges: tuple[Edge, ...]
    private_mapping: PrivateMapping

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def closure(self, role: str) -> frozenset[str]:
        """Components reachable from the role's target (target included)."""
        return dependency_closure(self, role)


@dataclass(frozen=True)
class PropertyOwnership:
    property_id: str
    component_id: str
    type: str
    unit: str | None


@dataclass(frozen=True)
class ProcedureTarget:
    procedure_id: str
    version: str
    target_component_id: str


@dataclass(frozen=True)
class DetectorVisibleTopology:
    topology_id: str
    components: tuple[Component, ...]
    property_ownership: tuple[PropertyOwnership, ...]
    procedure_targets: tuple[ProcedureTarget, ...]
    observed_graph: tuple[Edge, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def dependency_closure(topology: TrueTopology, role: str) -> frozenset[str]:
    target = next(p.target_component_id for p in topology.procedures if p.role == role)
    adj: dict[str, list[str]] = {}
    for e in topology.true_edges:
        adj.setdefault(e.from_id, []).append(e.to_id)
    seen = {target}
    stack = [target]
    while stack:
        for nxt in adj.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return frozenset(seen)


def validate_topology(topology: TrueTopology) -> None:
    """Raise TopologyGenerationError(seed, constraint) on any violated constraint."""
    seed = topology.seed

    def fail(constraint: str) -> None:
        raise TopologyGenerationError(seed, constraint)

    if not 2 <= len(topology.psus) <= 3:
        fail("psu_count_must_be_2_to_3")
    kinds = {c.component_id: c.kind for c in topology.components}
    actuated = [c for c in topology.components if c.kind == "actuated"]
    if not 4 <= len(actuated) <= 8:
        fail("actuated_component_count_must_be_4_to_8")
    if len(kinds) != len(topology.components):
        fail("duplicate_component_id")
    pids = [p.property_id for p in topology.properties]
    if len(set(pids)) != len(pids):
        fail("duplicate_property_id")
    prefix = topology.topology_id + "-"
    ids = (
        list(kinds)
        + pids
        + [p.procedure_id for p in topology.procedures]
        + [p.version_id for p in topology.procedures]
    )
    if any(not i.startswith(prefix) for i in ids):
        fail("identifier_not_namespaced_by_topology_id")
    if tuple(p.role for p in topology.procedures) != ROLES:
        fail("must_have_exactly_two_procedures_procedure_1_and_procedure_2")
    for e in topology.true_edges:
        if e.from_id not in kinds or e.to_id not in kinds:
            fail("edge_references_unknown_component")

    closures = {r: dependency_closure(topology, r) for r in ROLES}
    psu_ids = {c.component_id for c in topology.psus}
    if not (closures[ROLES[0]] & closures[ROLES[1]] & psu_ids):
        fail("procedure_closures_share_no_psu")
    reached = closures[ROLES[0]] | closures[ROLES[1]]
    if not any(c.component_id not in reached for c in actuated):
        fail("no_unrelated_component_without_path_from_either_procedure")

    by_id = {p.property_id: p for p in topology.properties}
    m = topology.private_mapping
    for proc in topology.procedures:
        r = proc.role
        closure = closures[r]
        relevant_in_closure = [
            p for p in topology.properties if p.relevant and p.component_id in closure
        ]
        if not relevant_in_closure:
            fail(f"zero_relevant_properties_in_closure:{r}")
        mapped = (
            m.load_property_id.get(r),
            m.capacity_property_id.get(r),
            m.temperature_property_id.get(r),
            m.version_property_id.get(r),
        )
        if any(x is None or x not in by_id for x in mapped):
            fail(f"private_mapping_incomplete:{r}")
        if len(relevant_in_closure) != 4 or {p.property_id for p in relevant_in_closure} != set(
            mapped
        ):
            fail(f"relevant_properties_must_be_exactly_the_four_mapped:{r}")
        if any(not by_id[x].relevant for x in mapped):  # type: ignore[index]
            fail(f"mapped_property_not_relevant:{r}")
        unrelated = [
            p
            for p in topology.properties
            if p.component_id == proc.target_component_id and p.role == "unrelated"
        ]
        if len(unrelated) != 8 or any(p.relevant for p in unrelated):
            fail(f"target_must_have_eight_unrelated_properties:{r}")
        owned_roles = {
            p.role for p in topology.properties if p.component_id == proc.target_component_id
        }
        if not {"availability", "maintenance", "permission"} <= owned_roles:
            fail(f"missing_contract_input_properties:{r}")
    if m.capacity_property_id[ROLES[0]] != m.capacity_property_id[ROLES[1]] or (
        m.load_property_id[ROLES[0]] != m.load_property_id[ROLES[1]]
    ):
        fail("shared_psu_property_must_have_one_identifier_for_both_procedures")


class TopologyGenerator:
    def generate(self, seed: int) -> TrueTopology:
        rng = random.Random(seed)
        tid = f"t{seed}"

        n_psu = rng.randint(2, 3)  # 1
        n_act = rng.randint(4, 8)  # 2
        shared = rng.randrange(n_psu)  # 3
        targets = rng.sample(range(n_act), 2)  # 4
        non_targets = [i for i in range(n_act) if i not in targets]
        unrelated = rng.choice(non_targets)  # 5
        candidates = [i for i in non_targets if i != unrelated]
        via: list[int | None] = []
        for _ in ROLES:  # 6
            flag = rng.random() < 0.5
            via.append(rng.choice(candidates) if flag and candidates else None)
        other_psus = [i for i in range(n_psu) if i != shared]
        unrelated_psu = rng.choice(other_psus)  # 7
        used = set(targets) | {v for v in via if v is not None} | {unrelated}
        extra_psu = {i: rng.randrange(n_psu) for i in range(n_act) if i not in used}  # 8

        psu_id = lambda i: f"{tid}-psu{i + 1:02d}"  # noqa: E731
        act_id = lambda i: f"{tid}-c{i + 1:02d}"  # noqa: E731
        psus = tuple(Component(psu_id(i), "psu") for i in range(n_psu))
        acts = tuple(Component(act_id(i), "actuated") for i in range(n_act))

        edges: set[tuple[str, str]] = set()
        for k, t in enumerate(targets):
            chain = [act_id(t)] + ([act_id(via[k])] if via[k] is not None else [])
            chain.append(psu_id(shared))
            edges.update(zip(chain, chain[1:]))
        edges.add((act_id(unrelated), psu_id(unrelated_psu)))
        for i, p in extra_psu.items():
            edges.add((act_id(i), psu_id(p)))

        props: list[PropertySpec] = []
        sp = psu_id(shared)
        props.append(PropertySpec(f"{sp}-load_w", sp, "float", "W", True, "load_w"))
        props.append(PropertySpec(f"{sp}-capacity_w", sp, "float", "W", True, "capacity_w"))
        procedures: list[ProcedureSpec] = []
        load_m: dict[str, str] = {}
        cap_m: dict[str, str] = {}
        temp_m: dict[str, str] = {}
        ver_m: dict[str, str] = {}
        for k, role in enumerate(ROLES):
            tc = act_id(targets[k])
            procedures.append(
                ProcedureSpec(
                    f"{tid}-{role}", role, f"{tid}-{role}-{INITIAL_VERSION}", tc
                )
            )
            props.append(PropertySpec(f"{tc}-temperature_c", tc, "float", "C", True, "temperature_c"))
            props.append(
                PropertySpec(f"{tc}-component_version", tc, "category", None, True, "component_version")
            )
            for name, typ, unit in UNRELATED_SPECS:
                props.append(PropertySpec(f"{tc}-{name}", tc, typ, unit, False, "unrelated"))
            for name, typ in CONTRACT_SPECS:
                props.append(PropertySpec(f"{tc}-{name}", tc, typ, None, False, name))
            load_m[role] = f"{sp}-load_w"
            cap_m[role] = f"{sp}-capacity_w"
            temp_m[role] = f"{tc}-temperature_c"
            ver_m[role] = f"{tc}-component_version"

        topo = TrueTopology(
            topology_id=tid,
            seed=seed,
            psus=psus,
            components=psus + acts,
            procedures=tuple(procedures),
            properties=tuple(sorted(props, key=lambda p: p.property_id)),
            true_edges=tuple(Edge(a, b) for a, b in sorted(edges)),
            private_mapping=PrivateMapping(load_m, cap_m, temp_m, ver_m),
        )
        validate_topology(topo)
        return topo

    def generate_all(self, seeds: Sequence[int] = DEFAULT_SEEDS) -> tuple[TrueTopology, ...]:
        return tuple(self.generate(s) for s in seeds)

    def to_detector_visible(self, topology: TrueTopology) -> DetectorVisibleTopology:
        """The single projection: drops relevance, roles, closures, mapping."""
        return DetectorVisibleTopology(
            topology_id=topology.topology_id,
            components=tuple(Component(c.component_id, c.kind) for c in topology.components),
            property_ownership=tuple(
                PropertyOwnership(p.property_id, p.component_id, p.type, p.unit)
                for p in topology.properties
            ),
            procedure_targets=tuple(
                ProcedureTarget(p.procedure_id, p.version_id, p.target_component_id)
                for p in topology.procedures
            ),
            observed_graph=tuple(Edge(e.from_id, e.to_id) for e in topology.true_edges),
        )
