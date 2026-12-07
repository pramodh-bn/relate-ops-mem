"""Single-owner persistent Relate repository: open, close, load and record paths.

Every statement binds parameters; no value is interpolated into Cypher text.
Writes are batched with ``UNWIND $rows`` because each autocommit statement
fsyncs. All validation and duplicate checks finish before the first write, so
a rejected load leaves the store unchanged.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import relate
from relate.exceptions import Error as RelateError
from relate.exceptions import OperationalError

from opsmem.repository import loader, queries
from opsmem.repository.errors import (
    ContractChainError,
    DuplicateIdError,
    FixtureLoadError,
    RepositoryError,
    StoreClosedError,
    StoreLockedError,
    UnknownIdError,
)
from opsmem.repository.records import (
    ClosureEntry,
    ContractRecord,
    ExecutionRecord,
    HistoryStats,
    LoadSummary,
    PredicateRecord,
    StatsGroup,
    TopologyData,
)

# Fixed label names (constants, never caller input) for counts().
_LABELS = (
    "ProcedureVersion",
    "Component",
    "Property",
    "Execution",
    "Observation",
    "ContractVersion",
    "Predicate",
)


_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _epoch_millis(ts: str, where: str) -> int:
    """Parse an ISO-8601 timestamp (``Z`` or offset) to integer epoch milliseconds.

    Sub-millisecond digits are truncated (integer arithmetic, no float rounding).
    """
    try:
        text = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
        dt = datetime.fromisoformat(text)
    except (ValueError, TypeError) as exc:
        raise FixtureLoadError(f"{where}: invalid timestamp {ts!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (dt - _EPOCH) // timedelta(milliseconds=1)


def _is_numeric(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _seen_key(v: object) -> tuple:
    """Deterministic order across mixed kinds: bool, number, string."""
    if isinstance(v, bool):
        return (0, int(v), "")
    if _is_numeric(v):
        return (1, v, "")
    return (2, 0, str(v))


class OpsMemRepository:
    """Owner of one persistent Relate store. Not thread-safe."""

    def __init__(self, path: str | os.PathLike, *, read_only: bool = False) -> None:
        self._path = os.fspath(path)
        self._read_only = read_only
        self._db = None
        try:
            self._db = relate.connect(self._path, read_only=read_only)
        except OperationalError as exc:
            if "locked" in str(exc).lower():
                raise StoreLockedError(self._path) from exc
            raise RepositoryError(f"cannot open store {self._path}: {exc}") from exc

    # lifecycle -------------------------------------------------------------
    def __enter__(self) -> "OpsMemRepository":
        self._require_open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        """Release the store; safe to call more than once."""
        db, self._db = self._db, None
        if db is not None:
            db.close()

    @property
    def closed(self) -> bool:
        return self._db is None

    def _require_open(self):
        if self._db is None:
            raise StoreClosedError()
        return self._db

    def _require_writable(self):
        db = self._require_open()
        if self._read_only:
            raise RepositoryError("repository opened read-only")
        return db

    # helpers ---------------------------------------------------------------
    def _run(self, name: str, cypher: str, params: dict | None = None):
        """Execute one statement; Relate errors become RepositoryError naming the query."""
        db = self._require_open()
        try:  # Relate's own errors only; programming errors still propagate
            return db.execute(cypher) if params is None else db.execute(cypher, params)
        except RelateError as exc:
            raise RepositoryError(f"query {name} failed: {exc}") from exc

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        """One Relate transaction: commit on success, roll back and raise RepositoryError on failure.

        Uses ``autocommit = False`` / ``commit()`` / ``rollback()`` (probed in
        results/m2/probe_transactions.txt). Autocommit is always restored.
        """
        db = self._require_writable()
        db.autocommit = False
        try:
            try:
                yield
                db.commit()
            except BaseException as exc:
                try:
                    db.rollback()
                except RelateError as rb:
                    raise RepositoryError(f"rollback failed after {exc!r}: {rb}") from exc
                if isinstance(exc, RepositoryError):
                    raise
                if isinstance(exc, RelateError):
                    raise RepositoryError(f"transaction failed and was rolled back: {exc}") from exc
                raise
        finally:
            db.autocommit = True

    def _existing(self, label: str, ids: Sequence[str]) -> set[str]:
        """Ids from ``ids`` already present under a fixed ``label`` constant."""
        if label not in _LABELS:
            raise ValueError(f"unknown label {label}")
        if not ids:
            return set()
        res = self._run(
            f"existing_{label}",
            f"MATCH (n:{label}) WHERE n.id IN $ids RETURN n.id AS id", {"ids": list(ids)}
        )
        return {r["id"] for r in res}

    # writes ----------------------------------------------------------------
    def load_topology_view(self, path: str | os.PathLike) -> LoadSummary:
        """Validate then write one topology view; reject re-loads."""
        self._require_writable()
        topo = loader.read_topology_view(path)
        self._write_topology(topo)
        return LoadSummary(
            source=os.fspath(path),
            counts={
                "components": len(topo.components),
                "edges": len(topo.edges),
                "procedure_versions": len(topo.procedure_targets),
                "properties": len(topo.property_ownership),
            },
        )

    def _write_topology(self, topo: TopologyData) -> None:
        self._require_writable()
        comp_ids = [c.component_id for c in topo.components]
        ver_ids = [t.version for t in topo.procedure_targets]
        prop_ids = [p.property_id for p in topo.property_ownership]
        dup = (
            self._existing("Component", comp_ids)
            | self._existing("ProcedureVersion", ver_ids)
            | self._existing("Property", prop_ids)
        )
        if dup:
            raise DuplicateIdError(
                f"topology '{topo.topology_id}' already loaded or overlaps: {sorted(dup)[:5]}"
            )
        with self._transaction():
            if topo.components:
                self._run(
                    "create_components",
                    "UNWIND $rows AS r CREATE (:Component {id: r.id, kind: r.kind})",
                    {"rows": [{"id": c.component_id, "kind": c.kind} for c in topo.components]},
                )
            if topo.property_ownership:
                rows = [
                    {"c": p.component_id, "id": p.property_id, "type": p.type, "unit": p.unit}
                    for p in topo.property_ownership
                ]
                self._run(
                    "create_properties",
                    "UNWIND $rows AS r CREATE (:Property {id: r.id, type: r.type, unit: r.unit})",
                    {"rows": rows},
                )
                self._run(
                    "link_has_property",
                    "UNWIND $rows AS r MATCH (c:Component {id: r.c}), (p:Property {id: r.id}) "
                    "CREATE (c)-[:HAS_PROPERTY]->(p)",
                    {"rows": rows},
                )
            if topo.edges:
                self._run(
                    "create_depends_on",
                    "UNWIND $rows AS r MATCH (a:Component {id: r.a}), (b:Component {id: r.b}) "
                    "CREATE (a)-[:DEPENDS_ON]->(b)",
                    {"rows": [{"a": e.from_id, "b": e.to_id} for e in topo.edges]},
                )
            if topo.procedure_targets:
                rows = [
                    {"id": t.version, "proc": t.procedure_id, "ver": t.version, "c": t.target_component_id}
                    for t in topo.procedure_targets
                ]
                self._run(
                    "create_procedure_versions",
                    "UNWIND $rows AS r CREATE (:ProcedureVersion "
                    "{id: r.id, procedure_id: r.proc, version: r.ver})",
                    {"rows": rows},
                )
                self._run(
                    "link_actuates",
                    "UNWIND $rows AS r MATCH (pv:ProcedureVersion {id: r.id}), (c:Component {id: r.c}) "
                    "CREATE (pv)-[:ACTUATES]->(c)",
                    {"rows": rows},
                )

    def load_history(self, path: str | os.PathLike) -> LoadSummary:
        """Validate then write one history file; reject re-loads."""
        self._require_writable()
        records = loader.read_history(path)
        self._write_executions(records)
        return LoadSummary(
            source=os.fspath(path),
            counts={
                "executions": len(records),
                "observations": sum(len(r.observations) for r in records),
            },
        )

    def record_execution(self, record: ExecutionRecord) -> None:
        """Append one Execution with its observations."""
        self._require_writable()
        self._write_executions((record,))

    def _write_executions(self, records: Sequence[ExecutionRecord]) -> None:
        self._require_writable()
        if not records:
            return
        exec_ids = [r.execution_id for r in records]
        if len(set(exec_ids)) != len(exec_ids):
            raise DuplicateIdError("duplicate execution ids within one batch")
        already = self._existing("Execution", exec_ids)
        if already:
            raise DuplicateIdError(f"execution ids already in store: {sorted(already)[:5]}")
        versions = sorted({r.procedure_version_id for r in records})
        missing_v = set(versions) - self._existing("ProcedureVersion", versions)
        if missing_v:
            raise UnknownIdError(f"unknown procedure versions: {sorted(missing_v)}")
        prop_ids = sorted({o.property_id for r in records for o in r.observations})
        missing_p = set(prop_ids) - self._existing("Property", prop_ids)
        if missing_p:
            raise UnknownIdError(f"unknown property ids: {sorted(missing_p)[:5]}")

        # Timestamps are parsed before the first write so a bad one writes nothing.
        exec_rows = []
        obs_rows = []
        for r in records:
            exec_rows.append(
                {
                    "id": r.execution_id,
                    "pv": r.procedure_version_id,
                    "outcome": r.outcome,
                    "at": r.action_time,
                    "at_ms": _epoch_millis(r.action_time, r.execution_id),
                }
            )
            for k, o in enumerate(r.observations):
                # Same type and value-kind rules as the file loader, before any write.
                loader.check_observation(
                    o.type, o.value, f"observations[{k}] of {r.execution_id}", "record"
                )
                obs_rows.append(
                    {
                        "eid": r.execution_id,
                        "oid": f"{r.execution_id}-o{k}",
                        "prop": o.property_id,
                        "value": o.value,
                        "type": o.type,
                        "unit": o.unit,
                        "at": o.observed_at,
                        "at_ms": _epoch_millis(o.observed_at, f"{r.execution_id}-o{k}"),
                        "conflict": o.conflict,
                    }
                )
        with self._transaction():
            self._run(
                "create_executions",
                "UNWIND $rows AS r MATCH (pv:ProcedureVersion {id: r.pv}) "
                "CREATE (pv)-[:HAS_EXECUTION]->(:Execution "
                "{id: r.id, outcome: r.outcome, started_at: r.at, started_at_ms: r.at_ms})",
                {"rows": exec_rows},
            )
            if obs_rows:
                self._run(
                    "create_observations",
                    "UNWIND $rows AS r MATCH (e:Execution {id: r.eid}), (p:Property {id: r.prop}) "
                    "CREATE (e)-[:HAS_OBSERVATION]->(o:Observation {id: r.oid, value: r.value, "
                    "type: r.type, unit: r.unit, observed_at: r.at, observed_at_ms: r.at_ms, "
                    "conflict: r.conflict})-[:OF_PROPERTY]->(p)",
                    {"rows": obs_rows},
                )

    # reads -----------------------------------------------------------------
    def has_procedure_version(self, proc_version: str) -> bool:
        return bool(self._existing("ProcedureVersion", [proc_version]))

    def property_meta(self, property_ids: Sequence[str]) -> dict[str, tuple[str, str | None]]:
        if not property_ids:
            self._require_open()
            return {}
        res = self._run(
            "property_meta",
            "MATCH (p:Property) WHERE p.id IN $ids RETURN p.id AS id, p.type AS type, p.unit AS unit",
            {"ids": list(property_ids)},
        )
        return {r["id"]: (r["type"], r["unit"]) for r in res}

    def closure(self, proc_version: str) -> list[ClosureEntry]:
        """Properties reachable from the version's target, sorted by property id.

        Traversal and shortest-path choice (shortest, then lexicographically
        smallest node-id list) run inside Relate. Unknown version or no
        reachable property gives an empty list.
        """
        res = self._run("CLOSURE", queries.CLOSURE, {"pv": proc_version})
        out = [
            ClosureEntry(
                property_id=r["pid"],
                path_nodes=tuple(r["ids"]),
                path_rels=tuple(r["rels"]),
                type=r["type"],
                unit=r["unit"],
            )
            for r in res
        ]
        out.sort(key=lambda e: e.property_id)
        return out

    def unread(self, proc_version: str, *, contract_version_id: str | None = None) -> list[str]:
        """Closure property ids not read by any contract predicate, sorted.

        Two scoped Relate queries and a Python set difference. By default the
        reads of every contract of the version count (M2 behavior). With
        ``contract_version_id`` only the reads of that one revision count.
        """
        closure_ids = {e.property_id for e in self.closure(proc_version)}
        if contract_version_id is None:
            rows = self._run("CONTRACT_READS", queries.CONTRACT_READS, {"pv": proc_version})
        else:
            rows = self._run(
                "CONTRACT_READS_ONE", queries.CONTRACT_READS_ONE, {"cv": contract_version_id}
            )
        read_ids = {r["pid"] for r in rows}
        return sorted(closure_ids - read_ids)

    def contract_versions(self, proc_version: str) -> list[ContractRecord]:
        """Contract revisions of a version, ordered by revision, each with its predicates.

        Nodes without a revision (written by the M2 test helper) are skipped.
        Unknown version or no contract gives an empty list.
        """
        out: list[ContractRecord] = []
        for r in self._run("CONTRACT_VERSIONS", queries.CONTRACT_VERSIONS, {"pv": proc_version}):
            if r["revision"] is None:
                continue
            out.append(self._contract_record(proc_version, r))
        return out

    def get_contract_version(self, contract_version_id: str) -> ContractRecord | None:
        """One contract revision by id, or None."""
        rows = self._run(
            "contract_by_id",
            "MATCH (pv:ProcedureVersion)-[:HAS_CONTRACT]->(c:ContractVersion {id: $cv}) "
            "RETURN pv.id AS pvid, c.id AS id, c.revision AS revision, c.supersedes AS supersedes, "
            "c.content_hash AS hash, c.provenance_json AS prov",
            {"cv": contract_version_id},
        )
        for r in rows:
            if r["revision"] is None:
                return None
            return self._contract_record(r["pvid"], r)
        return None

    def _contract_record(self, proc_version: str, r) -> ContractRecord:
        cv = r["id"]
        reads: dict[str, list[str]] = {}
        for x in self._run(
            "CONTRACT_PREDICATE_READS", queries.CONTRACT_PREDICATE_READS, {"cv": cv}
        ):
            reads.setdefault(x["pid"], []).append(x["prop"])
        preds = tuple(
            PredicateRecord(
                predicate_id=p["id"],
                kind=p["kind"],
                spec_json=p["spec"],
                ordinal=p["ordinal"],
                reads=tuple(sorted(reads.get(p["id"], ()))),
            )
            for p in self._run("CONTRACT_PREDICATES", queries.CONTRACT_PREDICATES, {"cv": cv})
        )
        return ContractRecord(
            contract_version_id=cv,
            procedure_version_id=proc_version,
            revision=r["revision"],
            supersedes=r["supersedes"],
            content_hash=r["hash"],
            provenance_json=r["prov"],
            predicates=preds,
        )

    def add_contract_version(self, record: ContractRecord) -> None:
        """Append one contract revision with its predicates and READS edges.

        All checks finish before the first write; the write is one transaction.
        There is no update or delete path.
        """
        self._require_writable()
        pv = record.procedure_version_id
        cv = record.contract_version_id
        if not self.has_procedure_version(pv):
            raise UnknownIdError(f"unknown procedure version: {pv}")
        if self._existing("ContractVersion", [cv]):
            raise DuplicateIdError(f"contract version id already in store: {cv}")
        pred_ids = [p.predicate_id for p in record.predicates]
        if len(set(pred_ids)) != len(pred_ids):
            raise DuplicateIdError(f"duplicate predicate ids within {cv}")
        taken = self._existing("Predicate", pred_ids)
        if taken:
            raise DuplicateIdError(f"predicate ids already in store: {sorted(taken)[:5]}")
        ordinals = [p.ordinal for p in record.predicates]
        if len(set(ordinals)) != len(ordinals):
            raise FixtureLoadError(f"duplicate predicate ordinals within {cv}")
        read_ids = sorted({prop for p in record.predicates for prop in p.reads})
        missing = set(read_ids) - self._existing("Property", read_ids)
        if missing:
            raise UnknownIdError(f"unknown property ids read by {cv}: {sorted(missing)[:5]}")
        if isinstance(record.revision, bool) or not isinstance(record.revision, int) or record.revision < 1:
            raise ContractChainError(f"revision must be an integer >= 1, got {record.revision!r}")
        existing = {c.revision: c for c in self.contract_versions(pv)}
        if record.revision in existing:
            raise ContractChainError(f"{pv} already has revision {record.revision}")
        if record.revision == 1:
            if record.supersedes is not None:
                raise ContractChainError("revision 1 must not supersede another revision")
        else:
            prev = existing.get(record.revision - 1)
            if prev is None or record.supersedes != prev.contract_version_id:
                raise ContractChainError(
                    f"revision {record.revision} must supersede the existing revision "
                    f"{record.revision - 1} of {pv}"
                )

        with self._transaction():
            self._run(
                "create_contract_version",
                "MATCH (pv:ProcedureVersion {id: $pv}) "
                "CREATE (pv)-[:HAS_CONTRACT]->(:ContractVersion {id: $id, revision: $rev, "
                "supersedes: $sup, content_hash: $hash, provenance_json: $prov})",
                {
                    "pv": pv,
                    "id": cv,
                    "rev": record.revision,
                    "sup": record.supersedes,
                    "hash": record.content_hash,
                    "prov": record.provenance_json,
                },
            )
            if record.predicates:
                self._run(
                    "create_predicates",
                    "UNWIND $rows AS r MATCH (c:ContractVersion {id: r.cv}) "
                    "CREATE (c)-[:REQUIRES]->(:Predicate {id: r.id, kind: r.kind, "
                    "spec_json: r.spec, ordinal: r.ord})",
                    {
                        "rows": [
                            {"cv": cv, "id": p.predicate_id, "kind": p.kind,
                             "spec": p.spec_json, "ord": p.ordinal}
                            for p in record.predicates
                        ]
                    },
                )
                reads = [
                    {"p": p.predicate_id, "prop": prop}
                    for p in record.predicates
                    for prop in p.reads
                ]
                if reads:
                    self._run(
                        "link_reads",
                        "UNWIND $rows AS r MATCH (p:Predicate {id: r.p}), (prop:Property {id: r.prop}) "
                        "CREATE (p)-[:READS]->(prop)",
                        {"rows": reads},
                    )

    def history_stats(
        self, proc_version: str, property_ids: Sequence[str]
    ) -> HistoryStats:
        """Per-property, per-(type, unit) statistics over SUCCESS executions.

        Counting, min, max, distinct values and conflict detection run inside
        Relate (queries.HISTORY_STATS, queries.CONFLICT_COUNT). Python only
        sorts unordered collections and drops min/max for non-numeric groups.
        Unknown version, unknown property ids or no matching history give no
        entries.
        """
        self._require_open()
        pids = sorted(set(property_ids))
        if not pids:
            return HistoryStats()
        params = {"pv": proc_version, "pids": pids}
        groups: dict[str, list[StatsGroup]] = {}
        for r in self._run("HISTORY_STATS", queries.HISTORY_STATS, params):
            seen = sorted(r["seen"], key=_seen_key)
            numeric = bool(seen) and all(_is_numeric(v) for v in seen)
            groups.setdefault(r["pid"], []).append(
                StatsGroup(
                    type=r["type"],
                    unit=r["unit"],
                    n_exec=r["n_exec"],
                    n_obs=r["n_obs"],
                    vmin=float(r["vmin"]) if numeric else None,
                    vmax=float(r["vmax"]) if numeric else None,
                    seen=tuple(seen),
                    evidence=tuple(sorted(r["evidence"])),
                )
            )
        for lst in groups.values():
            lst.sort(key=lambda g: (g.type, g.unit is not None, g.unit or ""))
        excluded = {
            r["pid"]: r["n_conflict"]
            for r in self._run("CONFLICT_COUNT", queries.CONFLICT_COUNT, params)
        }
        return HistoryStats(groups=groups, excluded_conflicts=excluded)

    def counts(self) -> dict[str, int]:
        """Label counts plus total relationships (``rel_total``); no graph content."""
        out: dict[str, int] = {}
        for label in _LABELS:
            out[label] = self._run(f"count_{label}", f"MATCH (n:{label}) RETURN count(n) AS n").single()["n"]
        out["rel_total"] = self._run("count_rel_total", "MATCH ()-[r]->() RETURN count(r) AS n").single()["n"]
        return out


__all__ = ["OpsMemRepository"]
