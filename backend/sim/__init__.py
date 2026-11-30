"""Simulation backend factory with automatic SUMO -> Python Fallback selection."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional, Tuple

from backend.config import SUMO_NET_PATH
from backend.sim.base import SimulationBackend
from backend.sim.fallback_backend import PythonFallbackBackend
from backend.sim.sumo_backend import SumoBackend


def find_sumo_binary(name: str = "sumo") -> Optional[str]:
    """Locate a SUMO binary via PATH, the eclipse-sumo Python package, or sumolib."""
    found = shutil.which(name)
    if found:
        return found

    try:
        import sumo  # type: ignore

        sumo_home = getattr(sumo, "SUMO_HOME", None)
        if sumo_home:
            for ext in (".exe", ""):
                candidate = Path(sumo_home) / "bin" / f"{name}{ext}"
                if candidate.exists():
                    return str(candidate)
    except Exception:
        pass

    try:
        import sumolib  # type: ignore

        candidate = sumolib.checkBinary(name)
        if candidate and Path(candidate).exists():
            return candidate
    except Exception:
        pass

    return None


def is_sumo_available() -> Tuple[bool, str]:
    """Check whether Eclipse SUMO binary, TraCI, and compiled net exist."""
    try:
        import traci  # noqa: F401
    except ImportError:
        return False, "traci Python package is not installed"

    if not find_sumo_binary("sumo"):
        return False, "sumo executable not found in PATH or eclipse-sumo package"

    if not SUMO_NET_PATH.exists():
        return False, f"SUMO network file missing at {SUMO_NET_PATH}"

    return True, "SUMO and TraCI available"


def create_backend(prefer_sumo: bool = True) -> SimulationBackend:
    """Return SumoBackend when available and requested, otherwise PythonFallbackBackend."""
    if prefer_sumo:
        ok, _ = is_sumo_available()
        if ok:
            return SumoBackend()
    return PythonFallbackBackend()
