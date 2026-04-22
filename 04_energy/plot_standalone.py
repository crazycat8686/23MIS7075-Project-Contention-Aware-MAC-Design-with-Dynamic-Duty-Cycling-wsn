#!/usr/bin/env python3
"""
plot_standalone.py  –  04_energy | CASSMAC-only standalone analysis
Metric focus: Energy

Reads:
  - energy_results.csv         (all runs, filters CASSMAC only)
  - energy_ts_n*.csv           (timeseries at seed=1, CASSMAC only)

Outputs (saved to graphs/):
  - standalone_energy_vs_nodes.png        bar chart: mean ± std across seeds
  - standalone_energy_timeseries.png      line chart over sim time (if ts data)

  - standalone_energy_duty_cycle.png
  - standalone_energy_saving_ratio.png
"""
import os, sys
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

NODES  = [500, 1000, 1500, 2000]
METRIC = "avgenergy_j"
YLABEL = "Avg Energy Consumed (J)"
TITLE  = "CASSMAC – Energy vs Number of Nodes"
SHORT  = "energy"
TS_COL = "energy"
OUTDIR = "graphs"

def ensure_dir(): os.makedirs(OUTDIR, exist_ok=True)

def plot_bar_with_errorbars(csv_path):
    if not os.path.exists(csv_path):
        print(f"[WARN] {csv_path} not found – skipping bar chart")
        return
    df = pd.read_csv(csv_path)
    df = df[df["protocol"] == "CASSMAC"]
    if df.empty:
        print("[WARN] No CASSMAC rows found – skipping bar chart")
        return
    grp   = df.groupby("nNodes")[METRIC]
    means = grp.mean()
    stds  = grp.std().fillna(0)

    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(NODES))
    bars = ax.bar(x, [means.get(n, 0) for n in NODES],
                  yerr=[stds.get(n, 0) for n in NODES],
                  color="#1f77b4", alpha=0.85, capsize=5, width=0.5,
                  error_kw=dict(elinewidth=1.5, ecolor="black"))
    ax.set_xticks(x); ax.set_xticklabels([str(n) for n in NODES])
    ax.set_xlabel("Number of Sensor Nodes", fontsize=12)
    ax.set_ylabel(YLABEL, fontsize=12)
    ax.set_title(TITLE, fontsize=14)
    ax.grid(True, linestyle="--", alpha=0.6, axis="y")
    plt.tight_layout()
    out = os.path.join(OUTDIR, f"standalone_{SHORT}_vs_nodes.png")
    plt.savefig(out, dpi=300); plt.close()
    print(f"[OK] Saved {out}")

def plot_timeseries(csv_path):
    if TS_COL is None:
        print(f"[INFO] No direct timeseries column for energy – skipping timeseries plot")
        return
    fig, ax = plt.subplots(figsize=(8, 5))
    found = False
    for n in NODES:
        path = csv_path.format(n=n)
        if not os.path.exists(path):
            print(f"[WARN] {path} not found")
            continue
        ts = pd.read_csv(path)
        if TS_COL not in ts.columns:
            print(f"[WARN] Column {TS_COL} not in {path}")
            continue
        ax.plot(ts["time"], ts[TS_COL], label=f"{n} Nodes", linewidth=2)
        found = True
    if not found:
        print("[WARN] No timeseries data found – skipping")
        plt.close(); return
    ax.set_xlabel("Simulation Time (s)", fontsize=12)
    ax.set_ylabel(YLABEL, fontsize=12)
    ax.set_title(f"CASSMAC – Energy Over Simulation Time", fontsize=14)
    ax.grid(True, linestyle="--", alpha=0.6)
    ax.legend(fontsize=10)
    plt.tight_layout()
    out = os.path.join(OUTDIR, f"standalone_{SHORT}_timeseries.png")
    plt.savefig(out, dpi=300); plt.close()
    print(f"[OK] Saved {out}")


def plot_duty_cycle(csv_path):
    """Extra: CASSMAC duty cycle adaptation over time."""
    fig, ax = plt.subplots(figsize=(8, 5))
    found = False
    for n in NODES:
        path = csv_path.format(n=n)
        if not os.path.exists(path): continue
        ts = pd.read_csv(path)
        if "dc" not in ts.columns: continue
        ax.plot(ts["time"], ts["dc"], label=f"{n} Nodes", linewidth=2)
        found = True
    if not found: plt.close(); return
    ax.set_xlabel("Simulation Time (s)", fontsize=12)
    ax.set_ylabel("Duty Cycle Fraction", fontsize=12)
    ax.set_title("CASSMAC – Duty Cycle Adaptation Over Time", fontsize=14)
    ax.grid(True, linestyle="--", alpha=0.6); ax.legend(fontsize=10)
    plt.tight_layout()
    out = os.path.join(OUTDIR, "standalone_energy_duty_cycle.png")
    plt.savefig(out, dpi=300); plt.close()
    print(f"[OK] Saved {out}")

def plot_esr(csv_path):
    """Extra: Energy Saving Ratio over time."""
    fig, ax = plt.subplots(figsize=(8, 5))
    found = False
    for n in NODES:
        path = csv_path.format(n=n)
        if not os.path.exists(path): continue
        ts = pd.read_csv(path)
        if "esr" not in ts.columns: continue
        ax.plot(ts["time"], ts["esr"], label=f"{n} Nodes", linewidth=2)
        found = True
    if not found: plt.close(); return
    ax.set_xlabel("Simulation Time (s)", fontsize=12)
    ax.set_ylabel("ESR Fraction", fontsize=12)
    ax.set_title("CASSMAC – Energy Saving Ratio Over Time", fontsize=14)
    ax.grid(True, linestyle="--", alpha=0.6); ax.legend(fontsize=10)
    plt.tight_layout()
    out = os.path.join(OUTDIR, "standalone_energy_saving_ratio.png")
    plt.savefig(out, dpi=300); plt.close()
    print(f"[OK] Saved {out}")

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--input",  default=f"{SHORT}_results.csv")
    p.add_argument("--tsglob", default=f"{SHORT}_ts_n{{n}}.csv")
    args = p.parse_args()
    ensure_dir()
    plot_bar_with_errorbars(args.input)
    plot_timeseries(args.tsglob)
    plot_duty_cycle(args.tsglob)
    plot_esr(args.tsglob)
    print("\n[standalone] All plots done. Check graphs/")
