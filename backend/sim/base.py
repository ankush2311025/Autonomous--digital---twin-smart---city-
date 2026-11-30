"""Abstract simulation interface implemented by both SUMO and Python Fallback."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List

from backend.twin_state import SignalState, TwinState


class SimulationBackend(ABC):
    """Unified simulation contract for the Digital Twin and Multi-Agent System."""

    name: str = "base"

    @abstractmethod
    def reset(self, seed: int, demand_per_min: int = 18) -> TwinState:
        """Initialize or reset the simulation with a deterministic random seed."""

    @abstractmethod
    def step(self) -> TwinState:
        """Advance simulation by one tick (1.0 s) and return updated TwinState."""

    @abstractmethod
    def set_signal_state(self, node_id: str, signal_state: SignalState) -> None:
        """Apply a target signal state (EW_GREEN, EW_YELLOW, NS_GREEN, NS_YELLOW)."""

    @abstractmethod
    def block_edge(self, edge_id: str) -> None:
        """Simulate a road accident / lane closure on the given edge."""

    @abstractmethod
    def unblock_edge(self, edge_id: str) -> None:
        """Clear a simulated accident on the given edge."""

    @abstractmethod
    def spawn_ambulance(self, origin_edge: str, route: List[str], target_edge: str) -> bool:
        """Spawn an emergency vehicle along the specified route."""

    @abstractmethod
    def reroute_ambulance(self, new_route: List[str]) -> bool:
        """Update the active ambulance's route dynamically."""

    @abstractmethod
    def get_edge_travel_times(self) -> Dict[str, float]:
        """Return current estimated travel time (seconds) for every edge."""

    @abstractmethod
    def close(self) -> None:
        """Cleanly release simulation resources."""
