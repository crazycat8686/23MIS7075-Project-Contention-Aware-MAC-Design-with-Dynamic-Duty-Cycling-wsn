#!/usr/bin/env python3
"""
plot_standalone.py  –  06_contention | CASSMAC-only standalone analysis
Metric focus: Contention Rate

Reads:
  - contention_results.csv         (all runs, filters CASSMAC only)
  - contention_ts_n*.csv           (timeseries at seed=1, CASSMAC only)

Outputs (saved to graphs/):
  - standalone_contention_vs_nodes.png        bar chart: mean ± std across seeds
  - standalone_contention_timeseries.png      line chart over sim time (if ts data)

  - standalone_contention_state_distribution.png
  - standalone_contention_queue_length.png
"""
import os, sys
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

NODES  = [500, 1000, 1500, 2000]
METRIC = "contentionrate_pct"
YLABEL = "Contention Loss Rate (%)"
TITLE  = "CASSMAC – Contention Rate vs Number of Nodes"
SHORT  = "contention"
TS_COL = "score"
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
        print(f"[INFO] No direct timeseries column for contention – skipping timeseries plot")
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
    ax.set_title(f"CASSMAC – Contention Rate Over Simulation Time", fontsize=14)
    ax.grid(True, linestyle="--", alpha=0.6)
    ax.legend(fontsize=10)
    plt.tight_layout()
    out = os.path.join(OUTDIR, f"standalone_{SHORT}_timeseries.png")
    plt.savefig(out, dpi=300); plt.close()
    print(f"[OK] Saved {out}")


def plot_state_distribution(csv_path):
    """Extra: Stacked bar of CASSMAC contention state time fractions."""
    fig, ax = plt.subplots(figsize=(8, 5))
    bottom = [0.0] * len(NODES)
    state_colors = {"s1":"#2196F3","s2":"#4CAF50","s3":"#FF9800","s4":"#F44336"}
    found = False
    for state, color in state_colors.items():
        means = []
        for n in NODES:
            path = csv_path.format(n=n)
            if os.path.exists(path):
                ts = pd.read_csv(path)
                means.append(ts[state].mean() if state in ts.columns else 0.0)
            else:
                means.append(0.0)
        ax.bar(NODES, means, bottom=bottom, width=250,
               label=f"State {state.upper()}", color=color)
        bottom = [b + m for b, m in zip(bottom, means)]
        if any(m > 0 for m in means): found = True
    if not found: plt.close(); return
    ax.set_xlabel("Number of Sensor Nodes", fontsize=12)
    ax.set_ylabel("Time Fraction in State", fontsize=12)
    ax.set_title("CASSMAC – Contention State Distribution", fontsize=14)
    ax.set_xticks(NODES)
    ax.legend(fontsize=10, loc="center left", bbox_to_anchor=(1, 0.5))
    plt.tight_layout()
    out = os.path.join(OUTDIR, "standalone_contention_state_distribution.png")
    plt.savefig(out, dpi=300); plt.close()
    print(f"[OK] Saved {out}")

def plot_queue_length(csv_path):
    """Extra: Queue length convergence over time."""
    fig, ax = plt.subplots(figsize=(8, 5))
    found = False
    for n in NODES:
        path = csv_path.format(n=n)
        if not os.path.exists(path): continue
        ts = pd.read_csv(path)
        if "queue" not in ts.columns: continue
        ax.plot(ts["time"], ts["queue"], label=f"{n} Nodes", linewidth=2)
        found = True
    if not found: plt.close(); return
    ax.set_xlabel("Simulation Time (s)", fontsize=12)
    ax.set_ylabel("Avg Queue Length (Packets)", fontsize=12)
    ax.set_title("CASSMAC – Queue Length Convergence", fontsize=14)
    ax.grid(True, linestyle="--", alpha=0.6); ax.legend(fontsize=10)
    plt.tight_layout()
    out = os.path.join(OUTDIR, "standalone_contention_queue_length.png")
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
    plot_state_distribution(args.tsglob)
    plot_queue_length(args.tsglob)
    print("\n[standalone] All plots done. Check graphs/")
