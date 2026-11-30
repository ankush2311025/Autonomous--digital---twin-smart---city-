"""Pure-Python 2x3 microscopic grid fallback simulator (when SUMO is unavailable)."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from backend.config import (
    ALL_NODES,
    EDGE_LENGTH_M,
    ROAD_SEGMENTS,
    SIGNALIZED_NODES,
    SPEED_LIMIT_MPS,
)
from backend.sim.base import SimulationBackend
from backend.twin_state import (
    AmbulanceState,
    EdgeState,
    IntersectionState,
    MetricsSnapshot,
    SignalState,
    TwinState,
    VehicleSnapshot,
)

# Same corridor routes as sumo_config/build_network.py for consistent demand
CORRIDOR_ROUTES: List[List[str]] = [
    ["W1_J1", "J1_J2", "J2_J3", "J3_E1"],
    ["E1_J3", "J3_J2", "J2_J1", "J1_W1"],
    ["W2_J4", "J4_J5", "J5_J6", "J6_E2"],
    ["E2_J6", "J6_J5", "J5_J4", "J4_W2"],
    ["N1_J1", "J1_J4", "J4_S1"],
    ["S1_J4", "J4_J1", "J1_N1"],
    ["N2_J2", "J2_J5", "J5_S2"],
    ["S2_J5", "J5_J2", "J2_N2"],
    ["N3_J3", "J3_J6", "J6_S3"],
    ["S3_J6", "J6_J3", "J3_N3"],
    ["W1_J1", "J1_J4", "J4_J5", "J5_J6", "J6_E2"],
    ["N1_J1", "J1_J2", "J2_J5", "J5_S2"],
    ["S1_J4", "J4_J5", "J5_J2", "J2_J3", "J3_E1"],
    ["E1_J3", "J3_J6", "J6_J5", "J5_J4", "J4_W2"],
]


@dataclass
class _SimVehicle:
    vehicle_id: str
    route: List[str]
    route_idx: int = 0
    pos_m: float = 0.0
    speed_mps: float = SPEED_LIMIT_MPS
    waiting_time_s: float = 0.0
    is_emergency: bool = False

    @property
    def current_edge(self) -> str:
        return self.route[self.route_idx]


class PythonFallbackBackend(SimulationBackend):
    """Deterministic seeded 2x3 traffic & queue simulator matching SUMO topology."""

    name = "fallback"

    def __init__(self) -> None:
        self._rng = random.Random(42)
        self._demand_per_min = 18
        self._vehicles: Dict[str, _SimVehicle] = {}
        self._next_veh_num = 0
        self._blocked_edges: set[str] = set()
        self._throughput = 0
        self._amb_id = "ambulance_0"
        self._amb_dispatch_tick: Optional[int] = None
        self._amb_arrival_tick: Optional[int] = None
        self._amb_target_edge: Optional[str] = None
        self._state = TwinState(backend_name=self.name)
        self._edge_axis: Dict[str, str] = {}
        self._precompute_edge_axes()

    def _precompute_edge_axes(self) -> None:
        for u, v in ROAD_SEGMENTS:
            dx = abs(ALL_NODES[u][0] - ALL_NODES[v][0])
            dy = abs(ALL_NODES[u][1] - ALL_NODES[v][1])
            axis = "EW" if dx >= dy else "NS"
            self._edge_axis[f"{u}_{v}"] = axis
            self._edge_axis[f"{v}_{u}"] = axis

    def reset(self, seed: int, demand_per_min: int = 18) -> TwinState:
        self._rng = random.Random(seed)
        self._demand_per_min = demand_per_min
        self._vehicles.clear()
        self._next_veh_num = 0
        self._blocked_edges.clear()
        self._throughput = 0
        self._amb_dispatch_tick = None
        self._amb_arrival_tick = None
        self._amb_target_edge = None

        edges: Dict[str, EdgeState] = {}
        for u, v in ROAD_SEGMENTS:
            for a, b in ((u, v), (v, u)):
                eid = f"{a}_{b}"
                edges[eid] = EdgeState(edge_id=eid, from_node=a, to_node=b, length_m=EDGE_LENGTH_M)

        intersections: Dict[str, IntersectionState] = {}
        for idx, (nid, (x, y)) in enumerate(SIGNALIZED_NODES.items()):
            initial_sig = SignalState.EW_GREEN if idx % 2 == 0 else SignalState.NS_GREEN
            intersections[nid] = IntersectionState(node_id=nid, x=x, y=y, signal_state=initial_sig)

        self._state = TwinState(
            tick=0,
            backend_name=self.name,
            seed=seed,
            intersections=intersections,
            edges=edges,
        )
        return self._sync_state()

    def step(self) -> TwinState:
        self._state.tick += 1
        self._spawn_background_traffic()
        self._advance_vehicles()
        return self._sync_state()

    def _spawn_background_traffic(self) -> None:
        spawn_prob = self._demand_per_min / 60.0
        # Allow occasional bursts under higher demand
        attempts = 2 if spawn_prob > 0.5 else 1
        prob = spawn_prob / attempts
        for _ in range(attempts):
            if self._rng.random() < prob:
                route = list(CORRIDOR_ROUTES[self._rng.randrange(len(CORRIDOR_ROUTES))])
                entry_edge = route[0]
                if entry_edge in self._blocked_edges:
                    continue
                # Prevent spawning on top of a completely full entry edge
                entry_count = sum(1 for v in self._vehicles.values() if v.current_edge == entry_edge and v.pos_m < 25.0)
                if entry_count >= 2:
                    continue
                vid = f"veh_{self._next_veh_num}"
                self._next_veh_num += 1
                self._vehicles[vid] = _SimVehicle(vehicle_id=vid, route=route, pos_m=0.0)

    def _can_cross_junction(self, edge_id: str, is_emergency: bool) -> bool:
        to_node = self._state.edges[edge_id].to_node
        if to_node not in self._state.intersections:
            return True  # boundary exit node
        inter = self._state.intersections[to_node]
        axis = self._edge_axis[edge_id]
        if axis == "EW":
            return inter.signal_state == SignalState.EW_GREEN
        return inter.signal_state == SignalState.NS_GREEN

    def _advance_vehicles(self) -> None:
        # Group vehicles per edge sorted by position descending (front-most first)
        by_edge: Dict[str, List[_SimVehicle]] = {eid: [] for eid in self._state.edges}
        for veh in self._vehicles.values():
            by_edge[veh.current_edge].append(veh)
        for vlist in by_edge.values():
            vlist.sort(key=lambda v: v.pos_m, reverse=True)

        to_remove: List[str] = []
        discharged_per_edge: Dict[str, int] = {eid: 0 for eid in self._state.edges}

        for eid, vlist in by_edge.items():
            edge_blocked = eid in self._blocked_edges
            front_pos = EDGE_LENGTH_M + 100.0

            for veh in vlist:
                max_speed = 19.44 if veh.is_emergency else SPEED_LIMIT_MPS
                # Emergency vehicle can use shoulder/second lane to pass slightly closer
                min_gap = 4.0 if veh.is_emergency else 7.0
                stop_line = EDGE_LENGTH_M - 6.0

                next_edge: Optional[str] = (
                    veh.route[veh.route_idx + 1] if veh.route_idx + 1 < len(veh.route) else None
                )
                next_blocked = next_edge is not None and next_edge in self._blocked_edges
                green_light = self._can_cross_junction(eid, veh.is_emergency)

                # If current edge is blocked mid-link, stop before blockage at 100m
                if edge_blocked and veh.pos_m < 100.0:
                    target_limit = min(front_pos - min_gap, 95.0)
                elif veh.is_emergency:
                    # Emergency vehicle uses clear lane/shoulder to pass queued normal cars
                    target_limit = EDGE_LENGTH_M if green_light else stop_line
                elif not green_light or next_blocked:
                    target_limit = min(front_pos - min_gap, stop_line)
                else:
                    target_limit = front_pos - min_gap

                # Allow normal vehicles facing a blocked downstream link to divert at green
                if not veh.is_emergency and next_blocked and green_light and veh.pos_m >= stop_line - 5.0:
                    to_node = self._state.edges[eid].to_node
                    alt_edges = [
                        e for e, est in self._state.edges.items()
                        if est.from_node == to_node and e not in self._blocked_edges and e != f"{to_node}_{self._state.edges[eid].from_node}"
                    ]
                    if alt_edges:
                        alt = self._rng.choice(alt_edges)
                        veh.route = veh.route[:veh.route_idx + 1] + [alt]
                        next_edge = alt
                        next_blocked = False

                desired_pos = veh.pos_m + max_speed
                if desired_pos <= target_limit:
                    veh.pos_m = desired_pos
                    veh.speed_mps = max_speed
                else:
                    moved = max(0.0, target_limit - veh.pos_m)
                    veh.pos_m += moved
                    veh.speed_mps = moved
                    if moved < 0.5:
                        veh.waiting_time_s += 1.0

                # Check intersection discharge
                if veh.pos_m >= EDGE_LENGTH_M - 1.0 and green_light and not next_blocked and not edge_blocked:
                    # 2 lanes -> up to 2 vehicles/sec discharge (plus emergency)
                    if discharged_per_edge[eid] < 2 or veh.is_emergency:
                        discharged_per_edge[eid] += 1
                        if veh.is_emergency and self._amb_target_edge == eid:
                            self._amb_arrival_tick = self._state.tick
                            to_remove.append(veh.vehicle_id)
                        elif next_edge is not None:
                            veh.route_idx += 1
                            veh.pos_m = 0.0
                        else:
                            to_remove.append(veh.vehicle_id)
                            if not veh.is_emergency:
                                self._throughput += 1
                        continue

                # Emergency vehicle arrives when it reaches the end of target_edge
                if veh.is_emergency and self._amb_target_edge == eid and veh.pos_m >= EDGE_LENGTH_M * 0.75:
                    if self._amb_arrival_tick is None:
                        self._amb_arrival_tick = self._state.tick
                    to_remove.append(veh.vehicle_id)
                    continue

                front_pos = veh.pos_m

        for vid in to_remove:
            self._vehicles.pop(vid, None)

    def set_signal_state(self, node_id: str, signal_state: SignalState) -> None:
        inter = self._state.intersections.get(node_id)
        if not inter:
            return
        if inter.signal_state != signal_state:
            inter.signal_state = signal_state
            inter.phase_elapsed_s = 0
        else:
            inter.phase_elapsed_s += 1

    def block_edge(self, edge_id: str) -> None:
        if edge_id in self._state.edges:
            self._blocked_edges.add(edge_id)

    def unblock_edge(self, edge_id: str) -> None:
        self._blocked_edges.discard(edge_id)

    def spawn_ambulance(self, origin_edge: str, route: List[str], target_edge: str) -> bool:
        if not route:
            return False
        self._vehicles[self._amb_id] = _SimVehicle(
            vehicle_id=self._amb_id,
            route=list(route),
            route_idx=0,
            pos_m=0.0,
            speed_mps=19.44,
            is_emergency=True,
        )
        self._amb_dispatch_tick = self._state.tick
        self._amb_arrival_tick = None
        self._amb_target_edge = target_edge
        return True

    def reroute_ambulance(self, new_route: List[str]) -> bool:
        amb = self._vehicles.get(self._amb_id)
        if not amb or not new_route:
            return False
        if amb.current_edge == new_route[0]:
            amb.route = list(new_route)
            amb.route_idx = 0
        else:
            amb.route = [amb.current_edge] + list(new_route)
            amb.route_idx = 0
        return True

    def get_edge_travel_times(self) -> Dict[str, float]:
        times: Dict[str, float] = {}
        for eid in self._state.edges:
            if eid in self._blocked_edges:
                times[eid] = 1e6
            else:
                q = sum(1 for v in self._vehicles.values() if v.current_edge == eid and v.speed_mps < 1.0)
                base_tt = EDGE_LENGTH_M / SPEED_LIMIT_MPS
                times[eid] = base_tt + q * 2.2
        return times

    def _sync_state(self) -> TwinState:
        edge_waits: List[float] = []
        edge_queues: List[int] = []
        vehicles: List[VehicleSnapshot] = []

        per_edge_vehs: Dict[str, List[_SimVehicle]] = {eid: [] for eid in self._state.edges}
        for v in self._vehicles.values():
            per_edge_vehs[v.current_edge].append(v)
            vehicles.append(
                VehicleSnapshot(
                    vehicle_id=v.vehicle_id,
                    edge_id=v.current_edge,
                    progress_ratio=min(max(v.pos_m / EDGE_LENGTH_M, 0.0), 1.0),
                    speed_mps=round(v.speed_mps, 2),
                    waiting_time_s=round(v.waiting_time_s, 2),
                    is_emergency=v.is_emergency,
                )
            )

        for eid, estate in self._state.edges.items():
            vlist = per_edge_vehs[eid]
            q = sum(1 for v in vlist if v.speed_mps < 1.0)
            vc = len(vlist)
            avg_w = (sum(v.waiting_time_s for v in vlist) / vc) if vc > 0 else 0.0
            estate.queue_length = q
            estate.vehicle_count = vc
            estate.avg_wait_time_s = round(avg_w, 2)
            estate.travel_time_s = round((EDGE_LENGTH_M / SPEED_LIMIT_MPS) + q * 2.2, 2)
            estate.is_blocked = eid in self._blocked_edges
            edge_queues.append(q)
            if vc > 0:
                edge_waits.append(avg_w)

        for nid, inter in self._state.intersections.items():
            ew_q = 0
            ns_q = 0
            for eid, estate in self._state.edges.items():
                if estate.to_node == nid:
                    if self._edge_axis[eid] == "EW":
                        ew_q += estate.queue_length
                    else:
                        ns_q += estate.queue_length
            inter.ew_queue = ew_q
            inter.ns_queue = ns_q

        amb = self._vehicles.get(self._amb_id)
        amb_tt = 0.0
        if self._amb_dispatch_tick is not None:
            end_tick = self._amb_arrival_tick if self._amb_arrival_tick is not None else self._state.tick
            amb_tt = float(end_tick - self._amb_dispatch_tick)

        self._state.vehicles = vehicles
        self._state.blocked_edges = sorted(self._blocked_edges)
        self._state.ambulance = AmbulanceState(
            active=amb is not None,
            arrived=self._amb_arrival_tick is not None,
            vehicle_id=self._amb_id,
            current_edge=amb.current_edge if amb else None,
            target_node=self._amb_target_edge.split("_")[1] if self._amb_target_edge else None,
            target_edge=self._amb_target_edge,
            route=amb.route[amb.route_idx:] if amb else [],
            dispatch_tick=self._amb_dispatch_tick,
            arrival_tick=self._amb_arrival_tick,
            travel_time_s=amb_tt,
            distance_to_next_junction_m=round(EDGE_LENGTH_M - amb.pos_m, 1) if amb else 0.0,
        )

        total_q = sum(edge_queues)
        self._state.metrics = MetricsSnapshot(
            avg_waiting_time_s=round(sum(edge_waits) / len(edge_waits), 2) if edge_waits else 0.0,
            mean_queue_length=round(total_q / len(edge_queues), 2) if edge_queues else 0.0,
            max_queue_length=max(edge_queues) if edge_queues else 0,
            total_queue_length=total_q,
            throughput_vehicles=self._throughput,
            ambulance_travel_time_s=amb_tt,
            recovery_time_s=self._state.metrics.recovery_time_s,
            pre_incident_wait_baseline_s=self._state.metrics.pre_incident_wait_baseline_s,
            active_vehicles=len(vehicles),
        )
        return self._state

    def close(self) -> None:
        self._vehicles.clear()
