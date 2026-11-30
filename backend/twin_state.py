"""Canonical Digital Twin state models shared across agents, backends, and API."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional


class ControlMode(str, Enum):
    FIXED_TIME = "fixed_time"
    COORDINATED = "coordinated"


class SystemPhase(str, Enum):
    NORMAL = "NORMAL"
    INCIDENT = "INCIDENT"
    EMERGENCY_PRIORITY = "EMERGENCY_PRIORITY"
    RECOVERY = "RECOVERY"


class SignalState(str, Enum):
    EW_GREEN = "EW_GREEN"
    EW_YELLOW = "EW_YELLOW"
    NS_GREEN = "NS_GREEN"
    NS_YELLOW = "NS_YELLOW"


@dataclass
class EdgeState:
    edge_id: str
    from_node: str
    to_node: str
    length_m: float
    vehicle_count: int = 0
    queue_length: int = 0
    avg_wait_time_s: float = 0.0
    travel_time_s: float = 14.4
    is_blocked: bool = False
    has_congestion_anomaly: bool = False


@dataclass
class IntersectionState:
    node_id: str
    x: float
    y: float
    signal_state: SignalState = SignalState.EW_GREEN
    phase_elapsed_s: int = 0
    pending_target_axis: Optional[str] = None  # "EW" or "NS" while in yellow
    priority_active: bool = False
    ew_queue: int = 0
    ns_queue: int = 0


@dataclass
class VehicleSnapshot:
    vehicle_id: str
    edge_id: str
    progress_ratio: float  # 0.0 (start of edge) -> 1.0 (end of edge)
    speed_mps: float
    waiting_time_s: float
    is_emergency: bool = False


@dataclass
class AmbulanceState:
    active: bool = False
    arrived: bool = False
    vehicle_id: str = "ambulance_0"
    current_edge: Optional[str] = None
    target_node: Optional[str] = None
    target_edge: Optional[str] = None
    route: List[str] = field(default_factory=list)
    dispatch_tick: Optional[int] = None
    arrival_tick: Optional[int] = None
    travel_time_s: float = 0.0
    distance_to_next_junction_m: float = 0.0


@dataclass
class MetricsSnapshot:
    avg_waiting_time_s: float = 0.0
    mean_queue_length: float = 0.0
    max_queue_length: int = 0
    total_queue_length: int = 0
    throughput_vehicles: int = 0
    ambulance_travel_time_s: float = 0.0
    recovery_time_s: Optional[float] = None
    pre_incident_wait_baseline_s: float = 0.0
    active_vehicles: int = 0


@dataclass
class AgentDecisionLog:
    tick: int
    agent: str
    action: str
    reason: str


@dataclass
class TwinState:
    tick: int = 0
    running: bool = False
    backend_name: str = "fallback"
    mode: ControlMode = ControlMode.COORDINATED
    seed: int = 42
    system_phase: SystemPhase = SystemPhase.NORMAL
    blocked_edges: List[str] = field(default_factory=list)
    incident_detected: bool = False
    incident_trigger_tick: Optional[int] = None
    incident_clear_tick: Optional[int] = None
    recovery_complete_tick: Optional[int] = None
    intersections: Dict[str, IntersectionState] = field(default_factory=dict)
    edges: Dict[str, EdgeState] = field(default_factory=dict)
    vehicles: List[VehicleSnapshot] = field(default_factory=list)
    ambulance: AmbulanceState = field(default_factory=AmbulanceState)
    metrics: MetricsSnapshot = field(default_factory=MetricsSnapshot)
    decision_logs: List[AgentDecisionLog] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return asdict(self)
