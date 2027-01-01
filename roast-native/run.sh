#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
ARENA_DIR="${ARENA_DIR:?Set ARENA_DIR to CompilerBench/leaderboards/fighters/sidra}"
BENCH_GC="${BENCH_GC:?Set BENCH_GC to sidra.sdr/scripts/bench_gc/workload.sdr}"
python3 "$ROOT/scripts/bench.py" \
  --arena-dir "$ARENA_DIR" \
  --bench-gc "$BENCH_GC" \
  --json "$ROOT/.bench_data/results.json" \
  --csv "$ROOT/.bench_data/results.csv" \
  --summary-md "$ROOT/.bench_data/summary.md" \
  "$@"
