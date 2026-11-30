"""Eclipse SUMO + TraCI simulation backend."""

from __future__ import annotations

import shutil
import uuid
from typing import Dict, List, Optional

from backend.config import (
    ALL_NODES,
    EDGE_LENGTH_M,
    LANES_PER_EDGE,
    ROAD_SEGMENTS,
    SIGNALIZED_NODES,
    SPEED_LIMIT_MPS,
    SUMO_CFG_PATH,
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
from sumo_config.build_network import generate_routes_xml


class SumoBackend(SimulationBackend):
    """Controls a headless Eclipse SUMO instance over TraCI."""

    name = "sumo"

    def __init__(self) -> None:
        self._traci = None
        self._label: Optional[str] = None
        self._conn = None
        self._state = TwinState(backend_name=self.name)
        self._phase_map: Dict[str, Dict[SignalState, int]] = {}
        self._blocked_edges: set[str] = set()
        self._throughput: int = 0
        self._ambulance_id = "ambulance_0"
        self._amb_dispatch_tick: Optional[int] = None
        self._amb_arrival_tick: Optional[int] = None
        self._amb_seen_in_sim: bool = False
        self._amb_target_edge: Optional[str] = None
        self._amb_route: List[str] = []

    def reset(self, seed: int, demand_per_min: int = 18) -> TwinState:
        self.close()
        import traci  # imported lazily so environments without traci never fail at import time

        self._traci = traci
        generate_routes_xml(seed=seed, duration_s=1800, demand_per_min=demand_per_min)

        from backend.sim import find_sumo_binary

        sumo_bin = find_sumo_binary("sumo")
        if not sumo_bin:
            raise RuntimeError("sumo executable not found in PATH or eclipse-sumo package")

        self._label = f"twin_{uuid.uuid4().hex[:8]}"
        cmd = [
            sumo_bin,
            "-c",
            str(SUMO_CFG_PATH),
            "--seed",
            str(seed),
            "--no-warnings",
            "true",
            "--no-step-log",
            "true",
        ]
        traci.start(cmd, label=self._label)
        self._conn = traci.getConnection(self._label)

        self._blocked_edges.clear()
        self._throughput = 0
        self._amb_dispatch_tick = None
        self._amb_arrival_tick = None
        self._amb_seen_in_sim = False
        self._amb_target_edge = None
        self._amb_route = []

        self._build_phase_map()
        self._state = self._init_twin_state(seed)
        return self._sync_state()

    def _init_twin_state(self, seed: int) -> TwinState:
        edges: Dict[str, EdgeState] = {}
        for u, v in ROAD_SEGMENTS:
            for a, b in ((u, v), (v, u)):
                eid = f"{a}_{b}"
                edges[eid] = EdgeState(edge_id=eid, from_node=a, to_node=b, length_m=EDGE_LENGTH_M)

        intersections: Dict[str, IntersectionState] = {}
        for nid, (x, y) in SIGNALIZED_NODES.items():
            intersections[nid] = IntersectionState(node_id=nid, x=x, y=y)

        return TwinState(
            tick=0,
            backend_name=self.name,
            seed=seed,
            intersections=intersections,
            edges=edges,
        )

    def _build_phase_map(self) -> None:
        """Inspect SUMO traffic light programs to map EW/NS green & yellow indices."""
        self._phase_map.clear()
        for nid in SIGNALIZED_NODES:
            programs = self._conn.trafficlight.getAllProgramLogics(nid)
            if not programs:
                continue
            phases = programs[0].phases
            links = self._conn.trafficlight.getControlledLinks(nid)
            ew_idx, ns_idx = 0, 2

            for idx, phase in enumerate(phases):
                state_str = phase.state
                if "y" in state_str or "Y" in state_str:
                    continue
                ew_green = 0
                ns_green = 0
                for link_idx, link_group in enumerate(links):
                    if link_idx >= len(state_str) or not link_group:
                        continue
                    if state_str[link_idx] in ("G", "g"):
                        in_lane = link_group[0][0]
                        in_edge = in_lane.rsplit("_", 1)[0]
                        if "_" in in_edge:
                            u, v = in_edge.split("_", 1)
                            if u in ALL_NODES and v in ALL_NODES:
                                dx = abs(ALL_NODES[u][0] - ALL_NODES[v][0])
                                dy = abs(ALL_NODES[u][1] - ALL_NODES[v][1])
                                if dx >= dy:
                                    ew_green += 1
                                else:
                                    ns_green += 1
                if ew_green > ns_green:
                    ew_idx = idx
                elif ns_green > ew_green:
                    ns_idx = idx

            ew_yel = (ew_idx + 1) % len(phases)
            ns_yel = (ns_idx + 1) % len(phases)
            self._phase_map[nid] = {
                SignalState.EW_GREEN: ew_idx,
                SignalState.EW_YELLOW: ew_yel,
                SignalState.NS_GREEN: ns_idx,
                SignalState.NS_YELLOW: ns_yel,
            }

    def step(self) -> TwinState:
        self._conn.simulationStep()
        self._state.tick += 1
        self._throughput += self._conn.simulation.getArrivedNumber()
        return self._sync_state()

    def set_signal_state(self, node_id: str, signal_state: SignalState) -> None:
        if node_id not in self._phase_map:
            return
        target_idx = self._phase_map[node_id].get(signal_state)
        if target_idx is not None:
            self._conn.trafficlight.setPhase(node_id, target_idx)
        inter = self._state.intersections[node_id]
        if inter.signal_state != signal_state:
            inter.signal_state = signal_state
            inter.phase_elapsed_s = 0
        else:
            inter.phase_elapsed_s += 1

    def block_edge(self, edge_id: str) -> None:
        self._blocked_edges.add(edge_id)
        for lane_idx in range(LANES_PER_EDGE):
            self._conn.lane.setDisallowed(f"{edge_id}_{lane_idx}", ["all"])

    def unblock_edge(self, edge_id: str) -> None:
        self._blocked_edges.discard(edge_id)
        for lane_idx in range(LANES_PER_EDGE):
            self._conn.lane.setAllowed(f"{edge_id}_{lane_idx}", ["all"])

    def spawn_ambulance(self, origin_edge: str, route: List[str], target_edge: str) -> bool:
        if not route:
            return False
        route_id = f"amb_route_{self._state.tick}"
        self._conn.route.add(route_id, route)
        if self._ambulance_id in self._conn.vehicle.getIDList():
            self._conn.vehicle.remove(self._ambulance_id)
        self._conn.vehicle.add(
            vehID=self._ambulance_id,
            routeID=route_id,
            typeID="emergency",
            depart="now",
            departLane="best",
            departPos="free",
            departSpeed="max",
        )
        self._amb_dispatch_tick = self._state.tick
        self._amb_arrival_tick = None
        self._amb_seen_in_sim = False
        self._amb_target_edge = target_edge
        self._amb_route = list(route)
        return True

    def reroute_ambulance(self, new_route: List[str]) -> bool:
        if not new_route or self._ambulance_id not in self._conn.vehicle.getIDList():
            return False
        self._conn.vehicle.setRoute(self._ambulance_id, new_route)
        self._amb_route = list(new_route)
        return True

    def get_edge_travel_times(self) -> Dict[str, float]:
        times: Dict[str, float] = {}
        for eid in self._state.edges:
            if eid in self._blocked_edges:
                times[eid] = 1e6
            else:
                tt = float(self._conn.edge.getTraveltime(eid))
                times[eid] = max(tt, EDGE_LENGTH_M / SPEED_LIMIT_MPS)
        return times

    def _sync_state(self) -> TwinState:
        edge_waits: List[float] = []
        edge_queues: List[int] = []

        for eid, estate in self._state.edges.items():
            q = int(self._conn.edge.getLastStepHaltingNumber(eid))
            vc = int(self._conn.edge.getLastStepVehicleNumber(eid))
            wt = float(self._conn.edge.getWaitingTime(eid))
            estate.queue_length = q
            estate.vehicle_count = vc
            estate.avg_wait_time_s = round(wt / vc, 2) if vc > 0 else 0.0
            estate.travel_time_s = round(float(self._conn.edge.getTraveltime(eid)), 2)
            estate.is_blocked = eid in self._blocked_edges
            edge_queues.append(q)
            if vc > 0:
                edge_waits.append(estate.avg_wait_time_s)

        # Update intersection queues
        for nid, inter in self._state.intersections.items():
            ew_q = 0
            ns_q = 0
            for eid, estate in self._state.edges.items():
                if estate.to_node == nid:
                    dx = abs(ALL_NODES[estate.from_node][0] - ALL_NODES[nid][0])
                    dy = abs(ALL_NODES[estate.from_node][1] - ALL_NODES[nid][1])
                    if dx >= dy:
                        ew_q += estate.queue_length
                    else:
                        ns_q += estate.queue_length
            inter.ew_queue = ew_q
            inter.ns_queue = ns_q

        # Vehicle snapshots
        veh_ids = self._conn.vehicle.getIDList()
        vehicles: List[VehicleSnapshot] = []
        amb_active = False
        amb_edge: Optional[str] = None
        amb_dist = 0.0

        for vid in veh_ids:
            road_id = self._conn.vehicle.getRoadID(vid)
            if road_id not in self._state.edges:
                continue
            lane_pos = float(self._conn.vehicle.getLanePosition(vid))
            speed = float(self._conn.vehicle.getSpeed(vid))
            wait = float(self._conn.vehicle.getWaitingTime(vid))
            is_emg = vid == self._ambulance_id
            vehicles.append(
                VehicleSnapshot(
                    vehicle_id=vid,
                    edge_id=road_id,
                    progress_ratio=min(max(lane_pos / EDGE_LENGTH_M, 0.0), 1.0),
                    speed_mps=round(speed, 2),
                    waiting_time_s=round(wait, 2),
                    is_emergency=is_emg,
                )
            )
            if is_emg:
                amb_active = True
                self._amb_seen_in_sim = True
                amb_edge = road_id
                amb_dist = max(0.0, EDGE_LENGTH_M - lane_pos)
                if self._amb_target_edge and road_id == self._amb_target_edge and lane_pos >= EDGE_LENGTH_M * 0.75:
                    if self._amb_arrival_tick is None:
                        self._amb_arrival_tick = self._state.tick

        if self._amb_dispatch_tick is not None and self._amb_seen_in_sim and not amb_active and self._amb_arrival_tick is None:
            self._amb_arrival_tick = self._state.tick

        amb_tt = 0.0
        if self._amb_dispatch_tick is not None:
            end_tick = self._amb_arrival_tick if self._amb_arrival_tick is not None else self._state.tick
            amb_tt = float(end_tick - self._amb_dispatch_tick)

        self._state.vehicles = vehicles
        self._state.blocked_edges = sorted(self._blocked_edges)
        self._state.ambulance = AmbulanceState(
            active=amb_active,
            arrived=self._amb_arrival_tick is not None,
            vehicle_id=self._ambulance_id,
            current_edge=amb_edge,
            target_node=self._amb_target_edge.split("_")[1] if self._amb_target_edge else None,
            target_edge=self._amb_target_edge,
            route=self._amb_route,
            dispatch_tick=self._amb_dispatch_tick,
            arrival_tick=self._amb_arrival_tick,
            travel_time_s=amb_tt,
            distance_to_next_junction_m=round(amb_dist, 1),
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
        if self._conn is not None and self._traci is not None and self._label is not None:
            try:
                self._conn.close()
            except Exception:
                pass
        self._conn = None
        self._label = None
