"""Incident Agent: injects/clears simulated accidents and detects sustained anomalies."""

from __future__ import annotations

from typing import Dict, List, Optional

from backend.config import ANOMALY_SUSTAINED_TICKS, CONGESTION_QUEUE_THRESHOLD
from backend.sim.base import SimulationBackend
from backend.twin_state import AgentDecisionLog, TwinState


class IncidentAgent:
    """Manages road blockages and detects sustained queue anomalies in TwinState."""

    def __init__(self) -> None:
        self._anomaly_counters: Dict[str, int] = {}

    def reset(self) -> None:
        self._anomaly_counters.clear()

    def trigger_accident(
        self,
        backend: SimulationBackend,
        state: TwinState,
        edge_id: str,
    ) -> AgentDecisionLog:
        # Block both directions of the incident road segment so no traffic crosses the crash site
        targets = [edge_id]
        if "_" in edge_id:
            u, v = edge_id.split("_", 1)
            rev = f"{v}_{u}"
            if rev in state.edges and rev not in targets:
                targets.append(rev)

        for eid in targets:
            backend.block_edge(eid)
            if eid not in state.blocked_edges:
                state.blocked_edges.append(eid)
            if eid in state.edges:
                state.edges[eid].is_blocked = True

        state.incident_detected = True
        if state.incident_trigger_tick is None:
            state.incident_trigger_tick = state.tick
        state.incident_clear_tick = None
        state.recovery_complete_tick = None
        state.metrics.recovery_time_s = None
        return AgentDecisionLog(
            tick=state.tick,
            agent="IncidentAgent",
            action=f"BLOCK_ROAD:{edge_id}",
            reason=f"Simulated road accident closed segment {edge_id} (both directions blocked)",
        )

    def clear_accident(
        self,
        backend: SimulationBackend,
        state: TwinState,
        edge_id: Optional[str] = None,
    ) -> List[AgentDecisionLog]:
        if edge_id and "_" in edge_id:
            u, v = edge_id.split("_", 1)
            targets = [e for e in (edge_id, f"{v}_{u}") if e in state.blocked_edges]
            if not targets:
                targets = [edge_id]
        elif edge_id:
            targets = [edge_id]
        else:
            targets = list(state.blocked_edges)
        logs: List[AgentDecisionLog] = []
        for eid in targets:
            backend.unblock_edge(eid)
            if eid in state.edges:
                state.edges[eid].is_blocked = False
            logs.append(
                AgentDecisionLog(
                    tick=state.tick,
                    agent="IncidentAgent",
                    action=f"CLEAR_EDGE:{eid}",
                    reason=f"Road blockage cleared on {eid}; initiating recovery monitoring",
                )
            )
        state.blocked_edges = [e for e in state.blocked_edges if e not in targets]
        if not state.blocked_edges:
            state.incident_detected = False
            state.incident_clear_tick = state.tick
        return logs

    def inspect(self, state: TwinState) -> List[AgentDecisionLog]:
        """Detect sustained queue anomalies even without explicit blockage flags."""
        logs: List[AgentDecisionLog] = []
        for eid, edge in state.edges.items():
            if edge.queue_length >= CONGESTION_QUEUE_THRESHOLD and not edge.is_blocked:
                self._anomaly_counters[eid] = self._anomaly_counters.get(eid, 0) + 1
                if self._anomaly_counters[eid] == ANOMALY_SUSTAINED_TICKS:
                    edge.has_congestion_anomaly = True
                    logs.append(
                        AgentDecisionLog(
                            tick=state.tick,
                            agent="IncidentAgent",
                            action=f"ANOMALY_DETECTED:{eid}",
                            reason=f"Sustained queue ({edge.queue_length} veh) for {ANOMALY_SUSTAINED_TICKS}s",
                        )
                    )
            else:
                self._anomaly_counters[eid] = 0
                edge.has_congestion_anomaly = False
        return logs
