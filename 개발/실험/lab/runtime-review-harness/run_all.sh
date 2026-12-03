#!/bin/bash
# 사용: run_all.sh <Demo> <접두어> [시나리오...]
DEMO=$1; PFX=$2; shift 2
for s in "$@"; do
  env $H_ENV timeout 300 python3 h.py "$DEMO" $s > out_${PFX}_$s.txt 2> err_${PFX}_$s.txt
  rc=$?
  echo "== $PFX $s exit=$rc $(grep -c '❌' out_${PFX}_$s.txt) ❌"
  grep -E "^  ❌" out_${PFX}_$s.txt | head -12 | cut -c1-300
  grep -v "^$" err_${PFX}_$s.txt | grep -v "^\[config\]\|propagateSizeHints\|support raise\|^\[fake_worker\]" | head -12
done
