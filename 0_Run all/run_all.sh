#!/bin/bash
NS3_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$NS3_DIR" || exit 1

PROTOCOLS=("CASSMAC" "SMAC" "BMAC" "AlwaysOn" "LowDC" "RiDMAC")
NODES=(500 1000 1500 2000)
SEEDS=(1 2 3 4 5)
OUTPUT="cassmac_results.csv"

rm -f "$OUTPUT" cassmac_ts_*.csv

TOTAL=$((${#PROTOCOLS[@]} * ${#NODES[@]} * ${#SEEDS[@]}))
COUNT=0

echo "========================================"
echo "  CASSMAC Full Simulation Suite"
echo "  $TOTAL runs total"
echo "========================================"

for PROTO in "${PROTOCOLS[@]}"; do
  for N in "${NODES[@]}"; do
    for S in "${SEEDS[@]}"; do
      COUNT=$((COUNT + 1))
      
      ANIM=0
      if [[ "$PROTO" == "CASSMAC" && "$N" == "500" && "$S" == "1" ]]; then ANIM=1; fi

      echo "[$COUNT/$TOTAL] proto=$PROTO  nodes=$N  seed=$S"
      ./ns3 run "cassmac --protocol=$PROTO --nNodes=$N --seed=$S --output=$OUTPUT --netanim=$ANIM"
    done
  done
done

echo "========================================"
echo "  Done! Generating graphs..."
mkdir -p graphs
python3 scratch/process_results.py --input "$OUTPUT" --outdir graphs/
echo "========================================"