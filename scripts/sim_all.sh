#!/usr/bin/env bash
# Compile and run every RTL reference against its testbench.
set -euo pipefail
cd "$(dirname "$0")/.."

TASKS=(
  "rtl-001-adder:tb"
  "rtl-002-prio:tb"
  "rtl-003-fifo:tb"
  "rtl-004-seqdet:tb"
)

fail=0
for entry in "${TASKS[@]}"; do
  id="${entry%%:*}"
  top="${entry##*:}"
  dir="tasks/rtl/$id"
  echo "== $id =="
  iverilog -g2012 -s "$top" -o "/tmp/${id}.vvp" "$dir/ref.sv" "$dir/tb.sv"
  vvp "/tmp/${id}.vvp" | tee "/tmp/${id}.log"
  if grep -q "TEST_PASS" "/tmp/${id}.log"; then
    echo "PASS $id"
  else
    echo "FAIL $id"
    fail=1
  fi
done

exit "$fail"
