"""Coordinator Agent: resolves Traffic vs Emergency proposals with safety & recovery rules."""

from __future__ import annotations

from typing import Dict, List

from backend.agents.emergency_agent import EmergencyProposal
from backend.agents.traffic_agent import TrafficProposal
from backend.config import (
    FIXED_GREEN_DURATION_S,
    MAX_GREEN_DURATION_S,
    MIN_GREEN_DURATION_S,
    YELLOW_DURATION_S,
)
from backend.sim.base import SimulationBackend
from backend.twin_state import AgentDecisionLog, ControlMode, SignalState, TwinState


class CoordinatorAgent:
    """Enforces safety constraints, grants emergency green-waves, and drives recovery."""

    def step(
        self,
        backend: SimulationBackend,
        state: TwinState,
        traffic_proposals: Dict[str, TrafficProposal],
        emergency_proposal: EmergencyProposal,
    ) -> List[AgentDecisionLog]:
        if state.mode == ControlMode.FIXED_TIME:
            self._step_fixed_time(backend, state)
            return []
        return self._step_coordinated(backend, state, traffic_proposals, emergency_proposal)

    def _step_fixed_time(self, backend: SimulationBackend, state: TwinState) -> None:
        for nid, inter in state.intersections.items():
            inter.priority_active = False
            sig = inter.signal_state
            elapsed = inter.phase_elapsed_s

            if sig == SignalState.EW_GREEN and elapsed >= FIXED_GREEN_DURATION_S:
                backend.set_signal_state(nid, SignalState.EW_YELLOW)
            elif sig == SignalState.EW_YELLOW and elapsed >= YELLOW_DURATION_S:
                backend.set_signal_state(nid, SignalState.NS_GREEN)
            elif sig == SignalState.NS_GREEN and elapsed >= FIXED_GREEN_DURATION_S:
                backend.set_signal_state(nid, SignalState.NS_YELLOW)
            elif sig == SignalState.NS_YELLOW and elapsed >= YELLOW_DURATION_S:
                backend.set_signal_state(nid, SignalState.EW_GREEN)
            else:
                backend.set_signal_state(nid, sig)

    def _step_coordinated(
        self,
        backend: SimulationBackend,
        state: TwinState,
        traffic_proposals: Dict[str, TrafficProposal],
        emergency_proposal: EmergencyProposal,
    ) -> List[AgentDecisionLog]:
        logs: List[AgentDecisionLog] = []

        for nid, inter in state.intersections.items():
            sig = inter.signal_state
            elapsed = inter.phase_elapsed_s

            # 1. Hard safety rule: complete any active yellow clearance interval
            if sig in (SignalState.EW_YELLOW, SignalState.NS_YELLOW):
                if elapsed >= YELLOW_DURATION_S:
                    next_green = (
                        SignalState.NS_GREEN
                        if (inter.pending_target_axis == "NS" or sig == SignalState.EW_YELLOW)
                        else SignalState.EW_GREEN
                    )
                    if inter.pending_target_axis == "EW":
                        next_green = SignalState.EW_GREEN
                    inter.pending_target_axis = None
                    backend.set_signal_state(nid, next_green)
                else:
                    backend.set_signal_state(nid, sig)
                continue

            current_axis = "EW" if sig == SignalState.EW_GREEN else "NS"

            # 2. Priority 1: Emergency corridor request
            if nid in emergency_proposal.priority_axes:
                req_axis = emergency_proposal.priority_axes[nid]
                if not inter.priority_active:
                    logs.append(
                        AgentDecisionLog(
                            tick=state.tick,
                            agent="CoordinatorAgent",
                            action=f"PRIORITY_GRANT:{nid}->{req_axis}",
                            reason=f"Emergency green-wave requested at {nid} for {req_axis}",
                        )
                    )
                inter.priority_active = True

                if req_axis != current_axis and elapsed >= MIN_GREEN_DURATION_S:
                    yellow = SignalState.EW_YELLOW if current_axis == "EW" else SignalState.NS_YELLOW
                    inter.pending_target_axis = req_axis
                    backend.set_signal_state(nid, yellow)
                else:
                    backend.set_signal_state(nid, sig)
                continue

            inter.priority_active = False

            # 3. Priority 2: Adaptive queue-pressure control (normal & recovery)
            prop = traffic_proposals.get(nid)
            should_switch = False
            if elapsed >= MAX_GREEN_DURATION_S:
                should_switch = True
            elif prop and prop.desired_axis != current_axis and elapsed >= MIN_GREEN_DURATION_S:
                if prop.queue_diff >= 2:
                    should_switch = True

            if should_switch:
                target_axis = "NS" if current_axis == "EW" else "EW"
                yellow = SignalState.EW_YELLOW if current_axis == "EW" else SignalState.NS_YELLOW
                inter.pending_target_axis = target_axis
                backend.set_signal_state(nid, yellow)
                if prop and prop.queue_diff >= 2:
                    logs.append(
                        AgentDecisionLog(
                            tick=state.tick,
                            agent="CoordinatorAgent",
                            action=f"ADAPTIVE_SWITCH:{nid}->{target_axis}",
                            reason=prop.reason,
                        )
                    )
            else:
                backend.set_signal_state(nid, sig)

        return logs
