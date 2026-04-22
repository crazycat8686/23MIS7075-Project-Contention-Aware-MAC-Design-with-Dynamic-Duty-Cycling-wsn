#!/usr/bin/env python3
import os, argparse
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PALETTE = {"CASSMAC":"#1f77b4", "SMAC":"#ff7f0e", "BMAC":"#2ca02c", "AlwaysOn":"#d62728", "LowDC":"#9467bd", "RiDMAC":"#8c564b"}
MARKERS = {"CASSMAC":"o", "SMAC":"s", "BMAC":"^", "AlwaysOn":"D", "LowDC":"v", "RiDMAC":"P"}

def plot_comparison(df, metric, ylabel, title, filename, outdir):
    plt.figure(figsize=(8, 5))
    grouped = df.groupby(['protocol', 'nNodes'])[metric].mean().unstack(level=0)
    for proto in PALETTE.keys():
        if proto in grouped.columns:
            plt.plot(grouped.index, grouped[proto], marker=MARKERS[proto], color=PALETTE[proto], label=proto, linewidth=2, markersize=8)
    
    plt.xlabel("Number of Sensor Nodes", fontsize=12)
    plt.ylabel(ylabel, fontsize=12)
    plt.title(title, fontsize=14)
    plt.xticks([500, 1000, 1500, 2000])
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.legend(fontsize=10)
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, filename), dpi=300)
    plt.close()

def plot_timeseries(outdir):
    nodes = [500, 1000, 1500, 2000]
    metrics = {
        'dc': ('Duty Cycle Adaptation', 'Duty Cycle Fraction', 'standalone_duty_cycle_adaptation.png'),
        'score': ('Contention Score Evolution', 'Contention Score', 'standalone_contention_score_dist.png'),
        'energy': ('Residual Energy Over Time', 'Average Energy (Joules)', 'standalone_residual_energy.png'),
        'queue': ('Queue Length Convergence', 'Average Queue Length (Packets)', 'standalone_queue_length.png'),
        'esr': ('Energy Saving Ratio', 'ESR Fraction', 'standalone_energy_saving_ratio.png')
    }
    
    for key, (title, ylabel, fname) in metrics.items():
        plt.figure(figsize=(8, 5))
        for n in nodes:
            path = f"cassmac_ts_n{n}.csv"
            if os.path.exists(path):
                df = pd.read_csv(path)
                plt.plot(df['time'], df[key], label=f"{n} Nodes", linewidth=2)
        plt.xlabel("Simulation Time (s)", fontsize=12)
        plt.ylabel(ylabel, fontsize=12)
        plt.title(title, fontsize=14)
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.legend(fontsize=10)
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, fname), dpi=300)
        plt.close()

    # Special handling for State Distribution (Stacked Bar)
    plt.figure(figsize=(8, 5))
    bottom = pd.Series(0.0, index=nodes)
    for state, color in zip(['s1', 's2', 's3', 's4'], ['#2196F3', '#4CAF50', '#FF9800', '#F44336']):
        means = []
        for n in nodes:
            path = f"cassmac_ts_n{n}.csv"
            means.append(pd.read_csv(path)[state].mean() if os.path.exists(path) else 0)
        plt.bar(nodes, means, bottom=bottom, width=250, label=f"State {state.upper()}", color=color)
        bottom += pd.Series(means, index=nodes)
    
    plt.xlabel("Number of Sensor Nodes", fontsize=12)
    plt.ylabel("Time Fraction in State", fontsize=12)
    plt.title("Contention State Distribution", fontsize=14)
    plt.xticks([500, 1000, 1500, 2000])
    plt.legend(fontsize=10, loc='center left', bbox_to_anchor=(1, 0.5))
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'standalone_contention_state_distribution.png'), dpi=300)
    plt.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="cassmac_results.csv")
    parser.add_argument("--outdir", default="graphs/")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    if os.path.exists(args.input):
        df = pd.read_csv(args.input)
        plot_comparison(df, "throughput_kbps", "Throughput (kbps)", "Throughput Comparison", "throughput_kbps_comparison.png", args.outdir)
        plot_comparison(df, "pdr_pct", "Packet Delivery Ratio (%)", "PDR Comparison", "pdr_pct_comparison.png", args.outdir)
        plot_comparison(df, "delay_ms", "End-to-End Delay (ms)", "Delay Comparison", "delay_ms_comparison.png", args.outdir)
        plot_comparison(df, "avgenergy_j", "Average Energy Consumed (J)", "Energy Consumption", "avgenergy_j_comparison.png", args.outdir)
        plot_comparison(df, "lifetime_s", "Estimated Lifetime (s)", "Network Lifetime", "lifetime_s_comparison.png", args.outdir)
        plot_comparison(df, "contentionrate_pct", "Contention Loss Rate (%)", "Contention Rate", "contentionrate_pct_comparison.png", args.outdir)
    
    plot_timeseries(args.outdir)