"""Reproducible batch experiment runner: Fixed-Time vs Coordinated Multi-Agent."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import DEFAULT_ACCIDENT_EDGE, DEFAULT_AMBULANCE_ORIGIN_EDGE, RESULTS_DIR
from backend.engine.runner import SimulationRunner
from backend.twin_state import ControlMode


def run_single_episode(
    runner: SimulationRunner,
    mode: ControlMode,
    seed: int,
    total_ticks: int = 360,
    incident_tick: int = 90,
    dispatch_tick: int = 105,
    clear_tick: int = 180,
    demand_per_min: int = 24,
) -> tuple[Dict, List[Dict]]:
    """Run one deterministic episode and return summary + per-tick series."""
    runner.reset(seed=seed, mode=mode, demand_per_min=demand_per_min)
    series: List[Dict] = []

    wait_samples: List[float] = []
    queue_samples: List[float] = []
    max_queue = 0

    for t in range(1, total_ticks + 1):
        if t == incident_tick:
            runner.trigger_accident(DEFAULT_ACCIDENT_EDGE)
        if t == dispatch_tick:
            runner.dispatch_ambulance(DEFAULT_AMBULANCE_ORIGIN_EDGE, DEFAULT_ACCIDENT_EDGE)
        if t == clear_tick:
            runner.clear_accident(DEFAULT_ACCIDENT_EDGE)

        st = runner.step_once()
        wait_samples.append(st.metrics.avg_waiting_time_s)
        queue_samples.append(st.metrics.mean_queue_length)
        max_queue = max(max_queue, st.metrics.max_queue_length)

        series.append(
            {
                "mode": mode.value,
                "seed": seed,
                "tick": st.tick,
                "backend": st.backend_name,
                "avg_waiting_time_s": st.metrics.avg_waiting_time_s,
                "total_queue_length": st.metrics.total_queue_length,
            }
        )

    final_state = runner.get_state()
    summary = {
        "backend": final_state.backend_name,
        "mode": mode.value,
        "seed": seed,
        "demand_per_min": demand_per_min,
        "avg_waiting_time_s": round(sum(wait_samples) / len(wait_samples), 2),
        "mean_queue_length": round(sum(queue_samples) / len(queue_samples), 2),
        "max_queue_length": max_queue,
        "throughput_vehicles": final_state.metrics.throughput_vehicles,
        "ambulance_travel_time_s": final_state.metrics.ambulance_travel_time_s,
        "ambulance_arrived": final_state.ambulance.arrived,
        "recovery_time_s": (
            final_state.metrics.recovery_time_s
            if final_state.metrics.recovery_time_s is not None
            else total_ticks - clear_tick
        ),
    }
    return summary, series


def main() -> None:
    parser = argparse.ArgumentParser(description="Run reproducible Digital Twin experiments.")
    parser.add_argument("--seeds", type=int, nargs="+", default=[101, 102, 103, 104, 105])
    parser.add_argument("--demand", type=int, default=24, help="Vehicles per minute")
    parser.add_argument("--ticks", type=int, default=360, help="Simulation ticks per run")
    parser.add_argument("--fallback", action="store_true", help="Force Python fallback backend")
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    runner = SimulationRunner(prefer_sumo=not args.fallback)

    summaries: List[Dict] = []
    all_series: List[Dict] = []

    try:
        for seed in args.seeds:
            for mode in (ControlMode.FIXED_TIME, ControlMode.COORDINATED):
                summary, series = run_single_episode(
                    runner=runner,
                    mode=mode,
                    seed=seed,
                    total_ticks=args.ticks,
                    demand_per_min=args.demand,
                )
                summaries.append(summary)
                all_series.extend(series)
                print(
                    f"[{summary['backend']}] seed={seed} mode={mode.value:11s} | "
                    f"amb_tt={summary['ambulance_travel_time_s']:5.1f}s | "
                    f"avg_wait={summary['avg_waiting_time_s']:5.2f}s | "
                    f"max_q={summary['max_queue_length']:2d} | "
                    f"recovery={summary['recovery_time_s']:5.1f}s"
                )
    finally:
        runner.close()

    summary_csv = RESULTS_DIR / "summary_comparison.csv"
    with summary_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summaries[0].keys()))
        writer.writeheader()
        writer.writerows(summaries)

    ts_csv = RESULTS_DIR / "timeseries_comparison.csv"
    with ts_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_series[0].keys()))
        writer.writeheader()
        writer.writerows(all_series)

    print(f"\nSaved summary CSV: {summary_csv}")
    print(f"Saved timeseries CSV: {ts_csv}")


if __name__ == "__main__":
    main()
