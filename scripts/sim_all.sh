#!/usr/bin/env bash
# Compile and run every RTL reference against its testbench.
set -euo pipefail
cd "$(dirname "$0")/.."

fail=0
for ref in tasks/rtl/*/ref.sv; do
  dir="$(dirname "$ref")"
  id="$(basename "$dir")"
  echo "== $id =="
  iverilog -g2012 -s tb -o "/tmp/${id}.vvp" "$ref" "$dir/tb.sv"
  vvp "/tmp/${id}.vvp" | tee "/tmp/${id}.log"
  if grep -q "TEST_PASS" "/tmp/${id}.log"; then
    echo "PASS $id"
  else
    echo "FAIL $id"
    fail=1
  fi
done

exit "$fail"
