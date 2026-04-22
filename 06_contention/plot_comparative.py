#!/usr/bin/env python3
"""
plot_comparative.py  –  06_contention | All-protocol comparison
Metric focus: Contention Rate

Reads : contention_results.csv
Outputs: graphs/comparative_contention_all_protocols.png
"""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PALETTE = {"CASSMAC":"#1f77b4","SMAC":"#ff7f0e","BMAC":"#2ca02c",
            "AlwaysOn":"#d62728","LowDC":"#9467bd","RiDMAC":"#8c564b"}
MARKERS = {"CASSMAC":"o","SMAC":"s","BMAC":"^","AlwaysOn":"D","LowDC":"v","RiDMAC":"P"}

METRIC = "contentionrate_pct"
YLABEL = "Contention Loss Rate (%)"
TITLE  = "Contention Rate Comparison"
SHORT  = "contention"
OUTDIR = "graphs"

def main(csv_path):
    if not os.path.exists(csv_path):
        print(f"[ERR] {csv_path} not found"); return
    df = pd.read_csv(csv_path)
    os.makedirs(OUTDIR, exist_ok=True)

    grouped = df.groupby(["protocol","nNodes"])[METRIC].mean().unstack(level=0)
    fig, ax = plt.subplots(figsize=(8, 5))
    for proto, color in PALETTE.items():
        if proto in grouped.columns:
            ax.plot(grouped.index, grouped[proto],
                    marker=MARKERS[proto], color=color, label=proto,
                    linewidth=2, markersize=8)
    ax.set_xlabel("Number of Sensor Nodes", fontsize=12)
    ax.set_ylabel(YLABEL, fontsize=12)
    ax.set_title(TITLE, fontsize=14)
    ax.set_xticks([500, 1000, 1500, 2000])
    ax.grid(True, linestyle="--", alpha=0.7)
    ax.legend(fontsize=10)
    plt.tight_layout()
    out = os.path.join(OUTDIR, f"comparative_{SHORT}_all_protocols.png")
    plt.savefig(out, dpi=300); plt.close()
    print(f"[OK] Saved {out}")

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--input", default=f"{SHORT}_results.csv")
    args = p.parse_args()
    main(args.input)
    print("\n[comparative] Done. Check graphs/")
