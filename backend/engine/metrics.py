"""Tracks system phase transitions and computes network recovery time."""

from __future__ import annotations

from collections import deque
from typing import Deque

from backend.config import (
    RECOVERY_MAX_TICKS,
    RECOVERY_SUSTAINED_TICKS,
    RECOVERY_TOLERANCE_RATIO,
)
from backend.twin_state import AgentDecisionLog, SystemPhase, TwinState


class MetricsTracker:
    """Maintains pre-incident waiting-time baseline and detects post-incident recovery."""

    def __init__(self) -> None:
        self._pre_incident_waits: Deque[float] = deque(maxlen=30)
        self._post_clear_waits: Deque[float] = deque(maxlen=8)
        self._within_band_ticks: int = 0
        self._baseline_wait: float = 0.0

    def reset(self) -> None:
        self._pre_incident_waits.clear()
        self._post_clear_waits.clear()
        self._within_band_ticks = 0
        self._baseline_wait = 0.0

    def update(self, state: TwinState) -> AgentDecisionLog | None:
        wait = state.metrics.avg_waiting_time_s

        # Record pre-incident baseline during NORMAL operation
        if not state.blocked_edges and state.incident_clear_tick is None:
            self._pre_incident_waits.append(wait)
            self._baseline_wait = (
                sum(self._pre_incident_waits) / len(self._pre_incident_waits)
                if self._pre_incident_waits
                else wait
            )
            state.metrics.pre_incident_wait_baseline_s = round(self._baseline_wait, 2)
            state.system_phase = (
                SystemPhase.EMERGENCY_PRIORITY if state.ambulance.active else SystemPhase.NORMAL
            )
            return None

        # Active blockage
        if state.blocked_edges:
            state.system_phase = (
                SystemPhase.EMERGENCY_PRIORITY if state.ambulance.active else SystemPhase.INCIDENT
            )
            self._within_band_ticks = 0
            self._post_clear_waits.clear()
            return None

        # Post-incident recovery window
        if state.incident_clear_tick is not None and state.recovery_complete_tick is None:
            state.system_phase = SystemPhase.RECOVERY
            self._post_clear_waits.append(wait)
            rolling_wait = sum(self._post_clear_waits) / len(self._post_clear_waits)
            # Tolerance threshold: within +15% or +2.5s of pre-incident baseline (min 3.0s floor)
            tolerance = max(self._baseline_wait * RECOVERY_TOLERANCE_RATIO, self._baseline_wait + 2.5, 3.0)

            elapsed_since_clear = state.tick - state.incident_clear_tick
            if rolling_wait <= tolerance:
                self._within_band_ticks += 1
            else:
                self._within_band_ticks = 0

            if self._within_band_ticks >= RECOVERY_SUSTAINED_TICKS or elapsed_since_clear >= RECOVERY_MAX_TICKS:
                state.recovery_complete_tick = state.tick
                state.metrics.recovery_time_s = float(elapsed_since_clear)
                state.system_phase = (
                    SystemPhase.EMERGENCY_PRIORITY if state.ambulance.active else SystemPhase.NORMAL
                )
                return AgentDecisionLog(
                    tick=state.tick,
                    agent="CoordinatorAgent",
                    action="RECOVERY_COMPLETE",
                    reason=f"Network wait ({rolling_wait:.2f}s) restored within tolerance ({tolerance:.2f}s) in {elapsed_since_clear}s",
                )

        return None
