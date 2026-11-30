"""Central configuration and city topology constants for the Digital Twin."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
SUMO_CONFIG_DIR = ROOT_DIR / "sumo_config"
SUMO_CFG_PATH = SUMO_CONFIG_DIR / "city.sumocfg"
SUMO_NET_PATH = SUMO_CONFIG_DIR / "city.net.xml"
EXPERIMENTS_DIR = ROOT_DIR / "experiments"
RESULTS_DIR = EXPERIMENTS_DIR / "results"
PLOTS_DIR = EXPERIMENTS_DIR / "plots"

# ---------------------------------------------------------------------------
# 2x3 Virtual City Topology (6 Signalized Intersections + 10 Boundary Nodes)
# Coordinates are in meters (matches SUMO city.nod.xml)
# ---------------------------------------------------------------------------
SIGNALIZED_NODES: Dict[str, Tuple[float, float]] = {
    "J1": (200.0, 400.0),
    "J2": (400.0, 400.0),
    "J3": (600.0, 400.0),
    "J4": (200.0, 200.0),
    "J5": (400.0, 200.0),
    "J6": (600.0, 200.0),
}

BOUNDARY_NODES: Dict[str, Tuple[float, float]] = {
    "W1": (0.0, 400.0),
    "W2": (0.0, 200.0),
    "E1": (800.0, 400.0),
    "E2": (800.0, 200.0),
    "N1": (200.0, 600.0),
    "N2": (400.0, 600.0),
    "N3": (600.0, 600.0),
    "S1": (200.0, 0.0),
    "S2": (400.0, 0.0),
    "S3": (600.0, 0.0),
}

ALL_NODES: Dict[str, Tuple[float, float]] = {**SIGNALIZED_NODES, **BOUNDARY_NODES}

# Undirected road segments -> converted into bidirectional edges A_B and B_A
ROAD_SEGMENTS: List[Tuple[str, str]] = [
    # Top row (East-West)
    ("W1", "J1"),
    ("J1", "J2"),
    ("J2", "J3"),
    ("J3", "E1"),
    # Bottom row (East-West)
    ("W2", "J4"),
    ("J4", "J5"),
    ("J5", "J6"),
    ("J6", "E2"),
    # Column 1 (North-South)
    ("N1", "J1"),
    ("J1", "J4"),
    ("J4", "S1"),
    # Column 2 (North-South)
    ("N2", "J2"),
    ("J2", "J5"),
    ("J5", "S2"),
    # Column 3 (North-South)
    ("N3", "J3"),
    ("J3", "J6"),
    ("J6", "S3"),
]

EDGE_LENGTH_M = 200.0
SPEED_LIMIT_MPS = 13.89  # ~50 km/h
LANES_PER_EDGE = 2

# ---------------------------------------------------------------------------
# Signal & Control Timing Parameters (in simulation seconds)
# ---------------------------------------------------------------------------
STEP_DURATION_S = 1.0
FIXED_GREEN_DURATION_S = 20
YELLOW_DURATION_S = 3
MIN_GREEN_DURATION_S = 6
MAX_GREEN_DURATION_S = 35

# Agent & Recovery Thresholds
CONGESTION_QUEUE_THRESHOLD = 4          # vehicles queued on an approach edge
ANOMALY_SUSTAINED_TICKS = 10            # ticks above threshold to flag anomaly
EMERGENCY_PREEMPTION_DIST_M = 180.0     # distance ahead of intersection to grant green
RECOVERY_TOLERANCE_RATIO = 1.15         # within +15% of pre-incident wait time
RECOVERY_SUSTAINED_TICKS = 8            # consecutive ticks within tolerance
RECOVERY_MAX_TICKS = 180                # safety cap if demand remains saturated

# Default Scenario Settings
DEFAULT_SEED = 42
DEFAULT_ACCIDENT_EDGE = "J1_J2"
DEFAULT_AMBULANCE_ORIGIN_EDGE = "W1_J1"
DEFAULT_DEMAND_PER_MIN = 18             # vehicles spawned per minute across entries
SIM_TICK_SLEEP_S = 0.25                 # real-time pacing for interactive dashboard
