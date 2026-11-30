"""Automated tests for simulation backends, multi-agent coordination, and FastAPI."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import backend.main as main_mod
from backend.engine.runner import SimulationRunner
from backend.twin_state import ControlMode


def test_seed_reproducibility():
    r1 = SimulationRunner(prefer_sumo=False)
    r2 = SimulationRunner(prefer_sumo=False)
    try:
        r1.reset(seed=77, mode=ControlMode.COORDINATED, demand_per_min=20)
        r2.reset(seed=77, mode=ControlMode.COORDINATED, demand_per_min=20)
        for _ in range(40):
            s1 = r1.step_once()
            s2 = r2.step_once()
        assert s1.metrics.avg_waiting_time_s == s2.metrics.avg_waiting_time_s
        assert s1.metrics.total_queue_length == s2.metrics.total_queue_length
        assert s1.metrics.throughput_vehicles == s2.metrics.throughput_vehicles
    finally:
        r1.close()
        r2.close()


def test_accident_ambulance_and_recovery_flow():
    runner = SimulationRunner(prefer_sumo=False)
    try:
        runner.reset(seed=42, mode=ControlMode.COORDINATED, demand_per_min=20)
        for _ in range(25):
            runner.step_once()

        runner.trigger_accident("J1_J2")
        runner.dispatch_ambulance("W1_J1", "J1_J2")

        arrived = False
        for _ in range(120):
            st = runner.step_once()
            if st.ambulance.arrived:
                arrived = True
                break
        assert arrived, "Ambulance should arrive at target node via unblocked detour"
        assert st.metrics.ambulance_travel_time_s > 0

        runner.clear_accident("J1_J2")
        for _ in range(190):
            st = runner.step_once()
            if st.metrics.recovery_time_s is not None:
                break
        assert st.metrics.recovery_time_s is not None
    finally:
        runner.close()


def test_fastapi_endpoints():
    main_mod.runner = SimulationRunner(prefer_sumo=False)
    try:
        h = main_mod.health()
        assert h["status"] == "ok"

        res = main_mod.reset_sim(
            main_mod.ResetRequest(seed=42, mode=ControlMode.COORDINATED, demand_per_min=18)
        )
        assert res["tick"] == 0

        step = main_mod.step_sim()
        assert step["tick"] == 1

        trig = main_mod.trigger_accident(main_mod.AccidentRequest(edge_id="J1_J2"))
        assert "J1_J2" in trig["blocked_edges"]

        disp = main_mod.dispatch_ambulance(
            main_mod.AmbulanceRequest(origin_edge="W1_J1", accident_edge="J1_J2")
        )
        assert disp["ambulance"]["active"] is True

        clr = main_mod.clear_accident(main_mod.AccidentRequest(edge_id="J1_J2"))
        assert clr["blocked_edges"] == []

        exp = main_mod.export_csv()
        assert exp["filename"].endswith(".csv")
    finally:
        main_mod.runner.close()
