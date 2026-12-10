#!/usr/bin/env bash
# Runs each worker pool RUNS times (Go and Python interleaved) and writes:
#   results/raw/<lang>_<scenario>_<run>.csv   per-job timestamps
#   results/wall_times.csv                    lang,scenario,run,wall_ms
#   results/loc.txt                           cloc output
set -euo pipefail
cd "$(dirname "$0")"

RUNS=10
RAW=results/raw
PY=.venv/bin/python

mkdir -p "$RAW"
rm -f "$RAW"/*.csv
(cd go && go build -o pool .)

echo "lang,scenario,run,wall_ms" > results/wall_times.csv
for run in $(seq 1 "$RUNS"); do
  ./go/pool --run "$run" --out "$RAW/go_baseline_$run.csv" >> results/wall_times.csv
  "$PY" python/pool.py --run "$run" --out "$RAW/python_baseline_$run.csv" >> results/wall_times.csv
done

cloc --quiet --by-file go/pool.go python/pool.py > results/loc.txt
cat results/wall_times.csv
