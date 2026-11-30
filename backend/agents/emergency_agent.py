"""Emergency Agent: computes fastest unblocked route and requests green-wave priority."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import networkx as nx

from backend.config import (
    ALL_NODES,
    DEFAULT_AMBULANCE_ORIGIN_EDGE,
    EMERGENCY_PREEMPTION_DIST_M,
    ROAD_SEGMENTS,
    SIGNALIZED_NODES,
)
from backend.sim.base import SimulationBackend
from backend.twin_state import AgentDecisionLog, ControlMode, TwinState


@dataclass
class EmergencyProposal:
    priority_axes: Dict[str, str]  # node_id -> "EW" or "NS"
    rerouted: bool
    new_route: List[str]
    log: Optional[AgentDecisionLog] = None


class EmergencyAgent:
    """Computes dynamic shortest-travel-time routes avoiding blocked links."""

    def __init__(self) -> None:
        self._edge_axis: Dict[str, str] = {}
        for u, v in ROAD_SEGMENTS:
            dx = abs(ALL_NODES[u][0] - ALL_NODES[v][0])
            dy = abs(ALL_NODES[u][1] - ALL_NODES[v][1])
            axis = "EW" if dx >= dy else "NS"
            self._edge_axis[f"{u}_{v}"] = axis
            self._edge_axis[f"{v}_{u}"] = axis

    def _build_graph(self, travel_times: Dict[str, float], blocked: set[str]) -> nx.DiGraph:
        g = nx.DiGraph()
        for u, v in ROAD_SEGMENTS:
            for a, b in ((u, v), (v, u)):
                eid = f"{a}_{b}"
                if eid in blocked:
                    continue
                g.add_edge(a, b, edge_id=eid, weight=travel_times.get(eid, 14.4))
        return g

    def compute_route(
        self,
        origin_edge: str,
        target_node: str,
        travel_times: Dict[str, float],
        blocked_edges: List[str],
    ) -> Tuple[List[str], Optional[str]]:
        """Find shortest unblocked edge sequence from origin_edge to an edge reaching target_node."""
        blocked = set(blocked_edges)
        g = self._build_graph(travel_times, blocked)
        start_node = origin_edge.split("_")[1]

        if start_node == target_node:
            return [origin_edge], origin_edge

        try:
            node_path = nx.shortest_path(g, source=start_node, target=target_node, weight="weight")
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return [origin_edge], origin_edge

        route_edges = [origin_edge]
        for idx in range(len(node_path) - 1):
            route_edges.append(f"{node_path[idx]}_{node_path[idx + 1]}")
        return route_edges, route_edges[-1]

    def dispatch(
        self,
        backend: SimulationBackend,
        state: TwinState,
        origin_edge: str = DEFAULT_AMBULANCE_ORIGIN_EDGE,
        accident_edge: Optional[str] = None,
    ) -> Optional[AgentDecisionLog]:
        """Choose the shortest unblocked path to either side of the accident and spawn ambulance."""
        ref_edge = accident_edge or (state.blocked_edges[0] if state.blocked_edges else None)
        start_node = origin_edge.split("_")[1] if "_" in origin_edge else "J1"

        if ref_edge and "_" in ref_edge:
            u, v = ref_edge.split("_", 1)
            # Consider both ends of the incident road; exclude start_node so ambulance traverses at least 1 junction
            candidates = [n for n in (u, v) if n != start_node] or [v]
        else:
            candidates = ["J2"]

        if state.mode == ControlMode.FIXED_TIME:
            weights = {eid: e.length_m / 13.89 for eid, e in state.edges.items()}
        else:
            weights = backend.get_edge_travel_times()

        best_route: List[str] = []
        best_target_edge: Optional[str] = None
        best_target_node = candidates[0]
        best_cost = float("inf")

        for cand in candidates:
            r, t_edge = self.compute_route(origin_edge, cand, weights, state.blocked_edges)
            if len(r) <= 1 and cand != start_node:
                continue
            cost = sum(weights.get(eid, 14.4) for eid in r)
            if cost < best_cost:
                best_cost = cost
                best_route = r
                best_target_edge = t_edge
                best_target_node = cand

        route, target_edge, target_node = best_route, best_target_edge, best_target_node

        if not route or not target_edge:
            return None

        ok = backend.spawn_ambulance(origin_edge, route, target_edge)
        if not ok:
            return None

        state.ambulance.active = True
        state.ambulance.arrived = False
        state.ambulance.route = route
        state.ambulance.target_edge = target_edge
        state.ambulance.target_node = target_node
        state.ambulance.dispatch_tick = state.tick

        return AgentDecisionLog(
            tick=state.tick,
            agent="EmergencyAgent",
            action=f"DISPATCH_AMBULANCE:{'->'.join(route)}",
            reason=f"Dispatched to incident node {target_node} via unblocked path ({state.mode.value})",
        )

    def evaluate(self, backend: SimulationBackend, state: TwinState) -> EmergencyProposal:
        """Check if ambulance needs dynamic rerouting or upcoming signal priority."""
        amb = state.ambulance
        if not amb.active or not amb.current_edge:
            return EmergencyProposal(priority_axes={}, rerouted=False, new_route=[])

        rerouted = False
        new_route: List[str] = []
        log: Optional[AgentDecisionLog] = None

        # Dynamic rerouting if any upcoming edge in current route became blocked
        blocked = set(state.blocked_edges)
        if state.mode == ControlMode.COORDINATED and any(e in blocked for e in amb.route[1:]):
            if amb.target_node:
                travel_times = backend.get_edge_travel_times()
                new_route, _ = self.compute_route(
                    amb.current_edge, amb.target_node, travel_times, state.blocked_edges
                )
                if len(new_route) > 1 and new_route != amb.route:
                    if backend.reroute_ambulance(new_route):
                        rerouted = True
                        log = AgentDecisionLog(
                            tick=state.tick,
                            agent="EmergencyAgent",
                            action=f"REROUTE:{'->'.join(new_route)}",
                            reason="Avoided newly blocked corridor segment",
                        )

        # Request green-wave priority for the immediate downstream junction
        priority_axes: Dict[str, str] = {}
        cur_edge = amb.current_edge
        if cur_edge in state.edges:
            next_node = state.edges[cur_edge].to_node
            if next_node in SIGNALIZED_NODES and amb.distance_to_next_junction_m <= EMERGENCY_PREEMPTION_DIST_M:
                priority_axes[next_node] = self._edge_axis[cur_edge]

        return EmergencyProposal(
            priority_axes=priority_axes,
            rerouted=rerouted,
            new_route=new_route,
            log=log,
        )
