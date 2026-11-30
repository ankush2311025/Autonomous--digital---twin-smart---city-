"""Traffic Agent: monitors per-intersection queues and proposes adaptive green phases."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from backend.config import CONGESTION_QUEUE_THRESHOLD
from backend.twin_state import SignalState, TwinState


@dataclass
class TrafficProposal:
    node_id: str
    desired_axis: str  # "EW" or "NS"
    queue_diff: int
    max_queue: int
    reason: str


class TrafficAgent:
    """Evaluates congestion across the 6 intersections and proposes queue-balancing phases."""

    def propose(self, state: TwinState) -> Dict[str, TrafficProposal]:
        proposals: Dict[str, TrafficProposal] = {}
        for nid, inter in state.intersections.items():
            current_axis = "EW" if inter.signal_state in (SignalState.EW_GREEN, SignalState.EW_YELLOW) else "NS"
            ew_q = inter.ew_queue
            ns_q = inter.ns_queue
            max_q = max(ew_q, ns_q)

            if ew_q > ns_q:
                desired = "EW"
                diff = ew_q - ns_q
            elif ns_q > ew_q:
                desired = "NS"
                diff = ns_q - ew_q
            else:
                desired = current_axis
                diff = 0

            if max_q >= CONGESTION_QUEUE_THRESHOLD and desired != current_axis and diff >= 2:
                reason = f"High queue imbalance (EW={ew_q}, NS={ns_q}); switch to {desired}"
            else:
                reason = f"Balanced/active flow (EW={ew_q}, NS={ns_q})"

            proposals[nid] = TrafficProposal(
                node_id=nid,
                desired_axis=desired,
                queue_diff=diff,
                max_queue=max_q,
                reason=reason,
            )
        return proposals
