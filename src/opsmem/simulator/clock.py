"""Deterministic simulated clock (Requirements 4.18, 4.19, 5.19, 6.4, 9.1).

Evaluation offset rule
----------------------
History uses at most ``MAX_ATTEMPTS_PER_PROCEDURE`` (1000) attempts for each of
``MAX_PROCEDURES`` (2) procedures, so history indices are 0..1999 and the latest
possible history action time is ``ORIGIN + 120 * 1999`` s. Evaluation decision
times start at index ``EVAL_START_INDEX = 1000 * 2 = 2000``, i.e.
``ORIGIN + 120 * (2000 + state_index)`` s. That is 120 s after the latest
possible history action, so every decision time, and every evaluation
observation (decision - 5 s), is strictly later than every history action and
observation time. The offset is a constant and independent of the seed, so it
is deterministic. ``topology_seed`` is accepted for interface stability only.
Evaluation observations lie 5 s before the decision, inside the 60 s freshness
window.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import ClassVar


class SimulatedClock:
    ORIGIN: ClassVar[datetime] = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    STEP_SECONDS: ClassVar[int] = 120
    OBSERVATION_LEAD_SECONDS: ClassVar[int] = 5
    FRESHNESS_WINDOW_SECONDS: ClassVar[int] = 60
    MAX_ATTEMPTS_PER_PROCEDURE: ClassVar[int] = 1000
    MAX_PROCEDURES: ClassVar[int] = 2
    EVAL_START_INDEX: ClassVar[int] = MAX_ATTEMPTS_PER_PROCEDURE * MAX_PROCEDURES

    def _at(self, index: int) -> datetime:
        return self.ORIGIN + timedelta(seconds=self.STEP_SECONDS * index)

    def history_action_time(self, topology_seed: int, index: int) -> datetime:
        if index < 0 or index >= self.EVAL_START_INDEX:
            raise ValueError(f"history index out of range: {index}")
        return self._at(index)

    def history_observation_time(self, action_time: datetime) -> datetime:
        return action_time - timedelta(seconds=self.OBSERVATION_LEAD_SECONDS)

    def eval_decision_time(self, topology_seed: int, state_index: int) -> datetime:
        if state_index < 0:
            raise ValueError(f"state_index must be >= 0: {state_index}")
        return self._at(self.EVAL_START_INDEX + state_index)

    def eval_observation_time(self, decision_time: datetime) -> datetime:
        return decision_time - timedelta(seconds=self.OBSERVATION_LEAD_SECONDS)
