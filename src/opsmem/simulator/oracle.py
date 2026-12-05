"""Self-contained synthetic Oracle for M1.

Imports only the standard library and ``opsmem.domain``. This file is meant to
be reviewed top to bottom on its own.

SYNTHETIC LAWS, NOT EQUIPMENT SPECIFICATIONS
    The failure laws below are invented for the OpsMem synthetic evaluation.
    They do not describe any real power supply, thermal limit or firmware
    compatibility rule, and must not be presented as such.

Laws (all evaluated independently on the complete, unmasked LatentState):
    OVERLOAD              iff load_w + draw_w > capacity_w   (strict; equality is OK)
    THERMAL_FAILURE       iff temperature_c > 40.0           (strict; 40 is OK)
    VERSION_INCOMPATIBLE  iff version == "v3" for procedure_1,
                          or version == "v1" for procedure_2
    Known versions: v1, v2, v3. Any other version raises UnknownVersionError.
    Known procedures: the keys of ACTION_DRAW_W. Others raise
    UnknownProcedureError.
    draw_w must equal ACTION_DRAW_W[procedure_id]; a different draw raises
    DrawMismatchError.

PRECEDENCE (fixed, recorded here and in the Preregistration):
    1. OVERLOAD
    2. THERMAL_FAILURE
    3. VERSION_INCOMPATIBLE
    The outcome is the first triggered condition in this order, or SUCCESS if
    none is triggered. OracleRecord.triggered lists EVERY triggered condition
    in this order, so lower-precedence conditions are preserved.

Inputs: only a LatentState. The Oracle never reads masked observations,
contract inputs, detector output, the observed graph, or any unrelated
property value.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from opsmem.domain import Outcome


class FailureCondition(Enum):
    OVERLOAD = "OVERLOAD"
    THERMAL_FAILURE = "THERMAL_FAILURE"
    VERSION_INCOMPATIBLE = "VERSION_INCOMPATIBLE"


# Fixed precedence, highest first.
PRECEDENCE: tuple[FailureCondition, ...] = (
    FailureCondition.OVERLOAD,
    FailureCondition.THERMAL_FAILURE,
    FailureCondition.VERSION_INCOMPATIBLE,
)

# Synthetic action draw in watts, keyed by procedure identifier.
ACTION_DRAW_W: dict[str, float] = {"procedure_1": 45.0, "procedure_2": 25.0}

THERMAL_LIMIT_C: float = 40.0
KNOWN_VERSIONS: frozenset[str] = frozenset({"v1", "v2", "v3"})
# Synthetic: the one incompatible version per procedure.
_INCOMPATIBLE_VERSION: dict[str, str] = {"procedure_1": "v3", "procedure_2": "v1"}


class UnknownProcedureError(Exception):
    """The procedure identifier is not defined."""


class UnknownVersionError(Exception):
    """The component version is not one of v1, v2, v3."""


class DrawMismatchError(ValueError):
    """draw_w differs from ACTION_DRAW_W for the procedure."""


@dataclass(frozen=True)
class LatentState:
    procedure_id: str
    load_w: float
    draw_w: float
    capacity_w: float
    temperature_c: float
    component_version: str


@dataclass(frozen=True)
class OracleRecord:
    triggered: tuple[FailureCondition, ...]  # in PRECEDENCE order
    outcome: Outcome


class Oracle:
    def evaluate(self, state: LatentState) -> OracleRecord:
        if state.procedure_id not in ACTION_DRAW_W:
            raise UnknownProcedureError(state.procedure_id)
        if state.component_version not in KNOWN_VERSIONS:
            raise UnknownVersionError(state.component_version)
        expected = ACTION_DRAW_W[state.procedure_id]
        if state.draw_w != expected:
            raise DrawMismatchError(
                f"{state.procedure_id}: draw_w {state.draw_w!r} != defined {expected!r}"
            )

        hit = {
            FailureCondition.OVERLOAD: state.load_w + state.draw_w > state.capacity_w,
            FailureCondition.THERMAL_FAILURE: state.temperature_c > THERMAL_LIMIT_C,
            FailureCondition.VERSION_INCOMPATIBLE: (
                state.component_version == _INCOMPATIBLE_VERSION[state.procedure_id]
            ),
        }
        triggered = tuple(c for c in PRECEDENCE if hit[c])
        outcome = Outcome[triggered[0].name] if triggered else Outcome.SUCCESS
        return OracleRecord(triggered=triggered, outcome=outcome)
