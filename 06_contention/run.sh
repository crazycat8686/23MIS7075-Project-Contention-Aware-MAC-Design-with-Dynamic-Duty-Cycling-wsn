#!/bin/bash
# run.sh  –  06_contention  |  Metric: Contention Rate
# Runs all protocols × node counts × seeds, then generates both plots.

NS3_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$NS3_DIR" || { echo "[ERR] Cannot find NS3 root"; exit 1; }

PROTOCOLS=("CASSMAC" "SMAC" "BMAC" "AlwaysOn" "LowDC" "RiDMAC")
NODES=(500 1000 1500 2000)
SEEDS=(1 2 3 4 5)
OUTCSV="contention_results.csv"

rm -f "$SCRIPT_DIR/$OUTCSV" "$SCRIPT_DIR/contention_ts_n"*.csv

TOTAL=$(( ${#PROTOCOLS[@]} * ${#NODES[@]} * ${#SEEDS[@]} ))
COUNT=0

echo "============================================================"
echo "  06_contention  –  Contention Rate"
echo "  $TOTAL simulation runs"
echo "============================================================"

for PROTO in "${PROTOCOLS[@]}"; do
  for N in "${NODES[@]}"; do
    for S in "${SEEDS[@]}"; do
      COUNT=$(( COUNT + 1 ))
      # NetAnim: CASSMAC only, n=500, seed=1
      ANIM=0
      [[ "$PROTO" == "CASSMAC" && "$N" == "500" && "$S" == "1" ]] && ANIM=1

      echo "[$COUNT/$TOTAL]  proto=$PROTO  nodes=$N  seed=$S"

      # Determine which scratch binary matches node count
      BIN="cassmac_contention_n$N"
      ./ns3 run "$BIN --protocol=$PROTO --seed=$S --output=$SCRIPT_DIR/$OUTCSV --netanim=$ANIM"
    done
  done
done

echo "============================================================"
echo "  Runs complete. Generating graphs..."
mkdir -p "$SCRIPT_DIR/graphs"

cd "$SCRIPT_DIR"
python3 plot_standalone.py  --input "$OUTCSV"
python3 plot_comparative.py --input "$OUTCSV"

echo "============================================================"
echo "  Done!  CSV  → $SCRIPT_DIR/$OUTCSV"
echo "  Plots → $SCRIPT_DIR/graphs/"
echo "============================================================"
