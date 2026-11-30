"""Generates publication-ready Matplotlib comparison charts from experiment CSVs."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import PLOTS_DIR, RESULTS_DIR


def plot_baseline_comparison(summary_df: pd.DataFrame, out_path: Path) -> None:
    metrics = [
        ("ambulance_travel_time_s", "Ambulance Travel Time (s)"),
        ("avg_waiting_time_s", "Avg Waiting Time (s)"),
        ("max_queue_length", "Max Queue Length (veh)"),
        ("recovery_time_s", "Recovery Time (s)"),
    ]

    grouped = summary_df.groupby("mode")
    means = grouped.mean(numeric_only=True)
    stds = grouped.std(numeric_only=True).fillna(0.0)

    fig, axes = plt.subplots(1, 4, figsize=(14, 3.8), dpi=200)
    colors = {"fixed_time": "#64748b", "coordinated": "#2563eb"}
    labels = {"fixed_time": "Fixed-Time", "coordinated": "Coordinated"}

    for ax, (col, title) in zip(axes, metrics):
        modes = [m for m in ("fixed_time", "coordinated") if m in means.index]
        vals = [means.loc[m, col] for m in modes]
        errs = [stds.loc[m, col] for m in modes]
        x = range(len(modes))
        bars = ax.bar(
            x,
            vals,
            yerr=errs,
            capsize=5,
            color=[colors[m] for m in modes],
            width=0.55,
            edgecolor="#0f172a",
        )
        ax.set_xticks(list(x))
        ax.set_xticklabels([labels[m] for m in modes], fontsize=9)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                f"{val:.1f}",
                ha="center",
                va="bottom",
                fontsize=8.5,
            )

    backend_label = summary_df["backend"].iloc[0] if "backend" in summary_df.columns else "sim"
    fig.suptitle(
        f"Baseline Comparison: Fixed-Time vs. Coordinated Multi-Agent ({backend_label})",
        fontsize=11.5,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_recovery_curve(ts_df: pd.DataFrame, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 4.2), dpi=200)

    styles = {
        "fixed_time": ("Fixed-Time Baseline", "#64748b", "--"),
        "coordinated": ("Coordinated Multi-Agent", "#2563eb", "-"),
    }

    for mode, (label, color, ls) in styles.items():
        sub = ts_df[ts_df["mode"] == mode]
        if sub.empty:
            continue
        agg = sub.groupby("tick")["avg_waiting_time_s"].agg(["mean", "std"]).fillna(0.0)
        ax.plot(agg.index, agg["mean"], label=label, color=color, linestyle=ls, linewidth=2.0)
        ax.fill_between(
            agg.index,
            (agg["mean"] - agg["std"]).clip(lower=0),
            agg["mean"] + agg["std"],
            color=color,
            alpha=0.15,
        )

    ax.axvline(90, color="#dc2626", linestyle=":", linewidth=1.5, label="Accident Triggered (t=90s)")
    ax.axvline(180, color="#059669", linestyle=":", linewidth=1.5, label="Accident Cleared (t=180s)")
    ax.set_xlabel("Simulation Time (s)")
    ax.set_ylabel("Average Vehicle Waiting Time (s)")
    ax.set_title("Network Disruption & Post-Incident Recovery Curve (Mean ± Std)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(fontsize=8.5)
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    summary_path = RESULTS_DIR / "summary_comparison.csv"
    ts_path = RESULTS_DIR / "timeseries_comparison.csv"
    if not summary_path.exists() or not ts_path.exists():
        raise FileNotFoundError("Run experiments/run_experiments.py first to generate CSV results.")

    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    summary_df = pd.read_csv(summary_path)
    ts_df = pd.read_csv(ts_path)

    bar_out = PLOTS_DIR / "baseline_comparison.png"
    curve_out = PLOTS_DIR / "recovery_curve.png"
    plot_baseline_comparison(summary_df, bar_out)
    plot_recovery_curve(ts_df, curve_out)

    print(f"Generated: {bar_out}")
    print(f"Generated: {curve_out}")


if __name__ == "__main__":
    main()
