"""Thread-safe simulation runner coordinating backend, agents, metrics, and CSV history."""

from __future__ import annotations

import copy
import csv
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional

from backend.agents.coordinator_agent import CoordinatorAgent
from backend.agents.emergency_agent import EmergencyAgent
from backend.agents.incident_agent import IncidentAgent
from backend.agents.traffic_agent import TrafficAgent
from backend.config import (
    DEFAULT_ACCIDENT_EDGE,
    DEFAULT_AMBULANCE_ORIGIN_EDGE,
    DEFAULT_DEMAND_PER_MIN,
    DEFAULT_SEED,
    RESULTS_DIR,
    SIM_TICK_SLEEP_S,
)
from backend.engine.metrics import MetricsTracker
from backend.sim import create_backend
from backend.sim.base import SimulationBackend
from backend.twin_state import AgentDecisionLog, ControlMode, TwinState


class SimulationRunner:
    """Owns the simulation lifecycle and ensures thread-safe TraCI/Fallback access."""

    def __init__(self, prefer_sumo: bool = True) -> None:
        self._lock = threading.RLock()
        self._prefer_sumo = prefer_sumo
        self._backend: SimulationBackend = create_backend(prefer_sumo=prefer_sumo)
        self._traffic_agent = TrafficAgent()
        self._incident_agent = IncidentAgent()
        self._emergency_agent = EmergencyAgent()
        self._coordinator = CoordinatorAgent()
        self._metrics_tracker = MetricsTracker()

        self._mode = ControlMode.COORDINATED
        self._seed = DEFAULT_SEED
        self._demand = DEFAULT_DEMAND_PER_MIN
        self._state = TwinState(backend_name=self._backend.name, mode=self._mode, seed=self._seed)
        self._history: List[Dict] = []
        self._logs: List[AgentDecisionLog] = []

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        self.reset(seed=self._seed, mode=self._mode, demand_per_min=self._demand)

    def _append_logs(self, new_logs: List[AgentDecisionLog]) -> None:
        if not new_logs:
            return
        self._logs.extend(new_logs)
        if len(self._logs) > 80:
            self._logs = self._logs[-80:]
        self._state.decision_logs = list(reversed(self._logs[-25:]))

    def reset(
        self,
        seed: Optional[int] = None,
        mode: Optional[ControlMode] = None,
        demand_per_min: Optional[int] = None,
        prefer_sumo: Optional[bool] = None,
    ) -> TwinState:
        with self._lock:
            self._running = False
            if seed is not None:
                self._seed = seed
            if mode is not None:
                self._mode = mode
            if demand_per_min is not None:
                self._demand = demand_per_min
            if prefer_sumo is not None and prefer_sumo != self._prefer_sumo:
                self._backend.close()
                self._prefer_sumo = prefer_sumo
                self._backend = create_backend(prefer_sumo=prefer_sumo)

            self._incident_agent.reset()
            self._metrics_tracker.reset()
            self._history.clear()
            self._logs.clear()

            self._state = self._backend.reset(seed=self._seed, demand_per_min=self._demand)
            self._state.mode = self._mode
            self._state.running = False
            self._append_logs(
                [
                    AgentDecisionLog(
                        tick=0,
                        agent="System",
                        action="RESET",
                        reason=f"Initialized {self._backend.name} backend (mode={self._mode.value}, seed={self._seed})",
                    )
                ]
            )
            return copy.deepcopy(self._state)

    def start(self) -> TwinState:
        with self._lock:
            if not self._running:
                self._running = True
                self._state.running = True
                self._stop_event.clear()
                if self._thread is None or not self._thread.is_alive():
                    self._thread = threading.Thread(target=self._loop, daemon=True)
                    self._thread.start()
            return copy.deepcopy(self._state)

    def pause(self) -> TwinState:
        with self._lock:
            self._running = False
            self._state.running = False
            return copy.deepcopy(self._state)

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                if self._running:
                    self.step_once()
            time.sleep(SIM_TICK_SLEEP_S)

    def step_once(self) -> TwinState:
        with self._lock:
            # Preserve coordinator/incident metadata across backend sync
            prev_blocked = list(self._state.blocked_edges)
            prev_inc_det = self._state.incident_detected
            prev_trig = self._state.incident_trigger_tick
            prev_clear = self._state.incident_clear_tick
            prev_rec = self._state.recovery_complete_tick
            prev_rec_s = self._state.metrics.recovery_time_s

            self._state = self._backend.step()
            self._state.mode = self._mode
            self._state.running = self._running
            self._state.blocked_edges = prev_blocked
            self._state.incident_detected = prev_inc_det
            self._state.incident_trigger_tick = prev_trig
            self._state.incident_clear_tick = prev_clear
            self._state.recovery_complete_tick = prev_rec
            self._state.metrics.recovery_time_s = prev_rec_s

            step_logs: List[AgentDecisionLog] = []
            step_logs.extend(self._incident_agent.inspect(self._state))
            traffic_props = self._traffic_agent.propose(self._state)
            emg_prop = self._emergency_agent.evaluate(self._backend, self._state)
            if emg_prop.log:
                step_logs.append(emg_prop.log)

            step_logs.extend(
                self._coordinator.step(self._backend, self._state, traffic_props, emg_prop)
            )
            rec_log = self._metrics_tracker.update(self._state)
            if rec_log:
                step_logs.append(rec_log)

            self._append_logs(step_logs)
            self._state.decision_logs = list(reversed(self._logs[-25:]))

            self._history.append(
                {
                    "tick": self._state.tick,
                    "backend": self._state.backend_name,
                    "mode": self._state.mode.value,
                    "seed": self._state.seed,
                    "system_phase": self._state.system_phase.value,
                    "avg_waiting_time_s": self._state.metrics.avg_waiting_time_s,
                    "mean_queue_length": self._state.metrics.mean_queue_length,
                    "max_queue_length": self._state.metrics.max_queue_length,
                    "total_queue_length": self._state.metrics.total_queue_length,
                    "throughput_vehicles": self._state.metrics.throughput_vehicles,
                    "ambulance_travel_time_s": self._state.metrics.ambulance_travel_time_s,
                    "recovery_time_s": self._state.metrics.recovery_time_s or "",
                    "active_vehicles": self._state.metrics.active_vehicles,
                }
            )
            return copy.deepcopy(self._state)

    def trigger_accident(self, edge_id: str = DEFAULT_ACCIDENT_EDGE) -> TwinState:
        with self._lock:
            log = self._incident_agent.trigger_accident(self._backend, self._state, edge_id)
            self._append_logs([log])
            return copy.deepcopy(self._state)

    def clear_accident(self, edge_id: Optional[str] = None) -> TwinState:
        with self._lock:
            logs = self._incident_agent.clear_accident(self._backend, self._state, edge_id)
            self._append_logs(logs)
            return copy.deepcopy(self._state)

    def dispatch_ambulance(
        self,
        origin_edge: str = DEFAULT_AMBULANCE_ORIGIN_EDGE,
        accident_edge: Optional[str] = None,
    ) -> TwinState:
        with self._lock:
            log = self._emergency_agent.dispatch(
                self._backend, self._state, origin_edge=origin_edge, accident_edge=accident_edge
            )
            if log:
                self._append_logs([log])
            return copy.deepcopy(self._state)

    def get_state(self) -> TwinState:
        with self._lock:
            return copy.deepcopy(self._state)

    def export_csv(self, filename: Optional[str] = None) -> Path:
        with self._lock:
            RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            fname = filename or f"run_{self._mode.value}_seed{self._seed}.csv"
            out_path = RESULTS_DIR / fname
            fieldnames = [
                "tick",
                "backend",
                "mode",
                "seed",
                "system_phase",
                "avg_waiting_time_s",
                "mean_queue_length",
                "max_queue_length",
                "total_queue_length",
                "throughput_vehicles",
                "ambulance_travel_time_s",
                "recovery_time_s",
                "active_vehicles",
            ]
            with out_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(self._history)
            return out_path

    def close(self) -> None:
        self._stop_event.set()
        with self._lock:
            self._running = False
            self._backend.close()
