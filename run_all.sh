#!/usr/bin/env bash
# Runs every scenario RUNS times (all scenarios interleaved within each run) and writes:
#   results/raw/<lang>_<scenario>_<run>.csv   per-job timestamps
#   results/wall_times.csv                    lang,scenario,run,wall_ms
#   results/loc.txt, results/loc_baseline.txt cloc output (see loc.sh)
#   results/summary.md                        summary table (python/stats.py --md)
#   results/charts/*.png                      timelines (python/plot.py)
# A run killed by the timeout is recorded in wall_times.csv with wall_ms=hung (and has no raw CSV).
set -euo pipefail
cd "$(dirname "$0")"

RUNS=10
RAW=results/raw
WALL=results/wall_times.csv
PY=.venv/bin/python
TIMEOUT_S=5

# go_timed SCENARIO ARGS...: run ./go/pool, SIGKILL it after TIMEOUT_S, record "hung" if killed.
go_timed() {
  local scenario=$1 status=0; shift
  ./go/pool --run "$run" --scenario "$scenario" --out "$RAW/go_${scenario}_$run.csv" "$@" >> "$WALL" &
  local pid=$!
  ( sleep "$TIMEOUT_S" && kill -KILL "$pid" 2>/dev/null ) &
  local watcher=$!
  wait "$pid" || status=$?
  kill "$watcher" 2>/dev/null || true
  wait "$watcher" 2>/dev/null || true
  case $status in
    0) ;;
    137) echo "go,$scenario,$run,hung" >> "$WALL" ;;
    *) echo "go $scenario run $run failed with status $status" >&2; exit "$status" ;;
  esac
}

mkdir -p "$RAW"
rm -f "$RAW"/*.csv
(cd go && go build -o pool .)

echo "lang,scenario,run,wall_ms" > "$WALL"
for run in $(seq 1 "$RUNS"); do
  ./go/pool --run "$run" --scenario baseline --out "$RAW/go_baseline_$run.csv" >> "$WALL"
  ./go/pool --run "$run" --scenario cpu --cpu --out "$RAW/go_cpu_$run.csv" >> "$WALL"
  GOMAXPROCS=1 ./go/pool --run "$run" --scenario cpu_gomaxprocs1 --cpu \
    --out "$RAW/go_cpu_gomaxprocs1_$run.csv" >> "$WALL"
  GOMAXPROCS=1 GODEBUG=asyncpreemptoff=1 ./go/pool --run "$run" --scenario cpu_gomaxprocs1_noasyncpreempt --cpu \
    --out "$RAW/go_cpu_gomaxprocs1_noasyncpreempt_$run.csv" >> "$WALL"
  GOMAXPROCS=1 go_timed cpu_callfree_gomaxprocs1 --cpu --callfree
  GOMAXPROCS=1 GODEBUG=asyncpreemptoff=1 go_timed cpu_callfree_gomaxprocs1_noasyncpreempt --cpu --callfree

  "$PY" python/pool.py --run "$run" --scenario baseline --out "$RAW/python_baseline_$run.csv" >> "$WALL"
  "$PY" python/pool.py --run "$run" --scenario cpu --cpu inline --out "$RAW/python_cpu_$run.csv" >> "$WALL"
  "$PY" python/pool.py --run "$run" --scenario cpu_thread --cpu thread \
    --out "$RAW/python_cpu_thread_$run.csv" >> "$WALL"
  "$PY" python/pool.py --run "$run" --scenario cpu_process --cpu process \
    --out "$RAW/python_cpu_process_$run.csv" >> "$WALL"
done

./loc.sh
"$PY" python/stats.py --md
"$PY" python/plot.py
"$PY" python/stats.py
