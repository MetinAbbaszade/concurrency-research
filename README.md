# Goroutines vs async/await: bounded worker pool in Go and Python

The same bounded worker pool is written twice: **20 jobs, at most 5 running at once, each sleeps 100 ms**.

- `go/pool.go`: goroutines, a buffered channel as a semaphore, and `sync.WaitGroup`.
- `python/pool.py`: `asyncio.TaskGroup` and `asyncio.Semaphore(5)`.

We measure wall-clock time, per-job latency and lines of code. Then we make one job CPU-bound (a 1 s busy spin)
and record what happens to the other jobs.

All measured numbers are in **`results/summary.md`**. This README deliberately contains none, so it can't go
out of date.

## Requirements

- Go ≥ 1.25 (the code uses `sync.WaitGroup.Go`). Async preemption needs Go ≥ 1.14.
- Python ≥ 3.11 (for `asyncio.TaskGroup`)
- `cloc`
- `git`, because `loc.sh` reads the baseline versions of the pool from git history

The versions we used are in `results/environment.txt`.

## Setup (once)

```sh
python3 -m venv .venv
.venv/bin/pip install matplotlib
chmod +x run_all.sh loc.sh
```

All commands below are run from the project root.

## Reproduce everything

```sh
./run_all.sh
```

This takes about 2.5 minutes and **overwrites** everything in `results/`. It:

1. builds the Go binary once (`go/pool`), so compile time isn't measured
2. runs every scenario 10 times, all scenarios interleaved within each round
3. writes `results/raw/<lang>_<scenario>_<run>.csv`, one row per job, with the schema
   `lang,scenario,run,job_id,kind,start_ms,end_ms`
4. writes `results/wall_times.csv` (`lang,scenario,run,wall_ms`). A run killed by the 5 s timeout is recorded
   as `hung`.
5. writes `results/loc.txt` (current files) and `results/loc_baseline.txt` (the baseline-only pool from the
   first commit that added `go/pool.go`), using cloc without blanks or comments
6. writes `results/summary.md` and the charts in `results/charts/`, and prints the statistics table

Timings are measured inside each program, from right before the jobs are spawned until all have finished.
Process start-up is excluded in both languages.

## Run one scenario by hand

Useful for a quick check or a live demo. These commands write to `/tmp`, so they don't touch `results/`.

### Program options

| Program | Option | Meaning |
|---|---|---|
| both | `--out FILE` | CSV file for the per-job rows |
| both | `--run N`, `--scenario NAME` | labels written into the CSV and the printed line (defaults: `1`, `baseline`) |
| `go/pool` | `--cpu` | job 4 busy-spins 1 s instead of sleeping |
| `go/pool` | `--callfree` | with `--cpu`: spin in a loop with no function calls |
| `python/pool.py` | `--cpu inline` | job 4 spins on the event-loop thread |
| `python/pool.py` | `--cpu thread` | job 4 spins in a `ThreadPoolExecutor` |
| `python/pool.py` | `--cpu process` | job 4 spins in a `ProcessPoolExecutor` |

Each program prints one line, `lang,scenario,run,wall_ms`, and writes one CSV row per job to `--out`.

### Go

Build once (after any change to `pool.go`):

```sh
(cd go && go build -o pool .)
```

```sh
# baseline
./go/pool --scenario baseline --out /tmp/go_baseline.csv

# cpu
./go/pool --scenario cpu --cpu --out /tmp/go_cpu.csv

# cpu_gomaxprocs1
GOMAXPROCS=1 ./go/pool --scenario cpu_gomaxprocs1 --cpu --out /tmp/go_cpu_gomaxprocs1.csv

# cpu_gomaxprocs1_noasyncpreempt
GOMAXPROCS=1 GODEBUG=asyncpreemptoff=1 ./go/pool --scenario cpu_gomaxprocs1_noasyncpreempt --cpu \
  --out /tmp/go_cpu_gomaxprocs1_noasyncpreempt.csv

# cpu_callfree_gomaxprocs1
GOMAXPROCS=1 ./go/pool --scenario cpu_callfree_gomaxprocs1 --cpu --callfree \
  --out /tmp/go_cpu_callfree_gomaxprocs1.csv

# cpu_callfree_gomaxprocs1_noasyncpreempt: expected NOT to finish. Stop it with Ctrl+C.
GOMAXPROCS=1 GODEBUG=asyncpreemptoff=1 ./go/pool --scenario cpu_callfree_gomaxprocs1_noasyncpreempt --cpu --callfree \
  --out /tmp/go_cpu_callfree_gomaxprocs1_noasyncpreempt.csv
```

Check the Go pool for data races (slower, so don't use these timings):

```sh
(cd go && go run -race . --out /tmp/go_race.csv)
```

### Python

```sh
# baseline
.venv/bin/python python/pool.py --scenario baseline --out /tmp/python_baseline.csv

# cpu
.venv/bin/python python/pool.py --scenario cpu --cpu inline --out /tmp/python_cpu.csv

# cpu_thread
.venv/bin/python python/pool.py --scenario cpu_thread --cpu thread --out /tmp/python_cpu_thread.csv

# cpu_process
.venv/bin/python python/pool.py --scenario cpu_process --cpu process --out /tmp/python_cpu_process.csv
```

asyncio's debug mode reports the blocked event loop itself (look for `Executing <Task ...> took ... seconds`):

```sh
PYTHONASYNCIODEBUG=1 .venv/bin/python python/pool.py --cpu inline --out /tmp/python_debug.csv
```

### Reading a CSV

```sh
cat /tmp/python_cpu.csv
```

For each job, `end_ms - start_ms` is how long it really took. A sleep job should take about 100 ms; much longer
means it was stuck waiting for the CPU. `start_ms` is recorded after the job gets its semaphore slot, so time
spent waiting for a slot is not included.

### Function-colouring demo

```sh
.venv/bin/python python/colouring_demo.py
```

### Analysis only (no new runs)

Recompute statistics and charts from the existing data in `results/`:

```sh
./loc.sh                              # results/loc.txt, results/loc_baseline.txt
.venv/bin/python python/stats.py      # print the statistics table
.venv/bin/python python/stats.py --md # write results/summary.md
.venv/bin/python python/plot.py       # write results/charts/*.png
```

## Scenarios

| lang | scenario | what changes |
|---|---|---|
| go | `baseline` | 20 sleep jobs |
| go | `cpu` | job 4 busy-spins 1 s (`spin`: loop until a deadline, reading the clock each iteration) |
| go | `cpu_gomaxprocs1` | as `cpu`, with `GOMAXPROCS=1` |
| go | `cpu_gomaxprocs1_noasyncpreempt` | as above, plus `GODEBUG=asyncpreemptoff=1` |
| go | `cpu_callfree_gomaxprocs1` | `GOMAXPROCS=1`, job 4 spins in a loop with **no function calls** (`for !done.Load() {}`) |
| go | `cpu_callfree_gomaxprocs1_noasyncpreempt` | as above, with async preemption off (expected to hit the 5 s timeout) |
| python | `baseline` | 20 sleep jobs |
| python | `cpu` | job 4 spins on the event-loop thread |
| python | `cpu_thread` | job 4 spins in a `ThreadPoolExecutor` |
| python | `cpu_process` | job 4 spins in a `ProcessPoolExecutor` |

Job 4 is the CPU job because Python starts tasks in creation order. When job 4 starts spinning, jobs 0–3 are
already in their 100 ms sleep, so a blocked event loop shows up directly as stretched sleeps.

## Other scripts

- `python/stats.py`: prints the per-scenario statistics; `--md` writes `results/summary.md`.
- `python/plot.py`: Gantt-style timelines, one per scenario group. Each panel shows the run whose wall time is
  closest to the scenario's median.
- `python/colouring_demo.py`: runnable examples of function colouring in Python.
- `loc.sh`: line counts (also called by `run_all.sh`).

## Troubleshooting

| Error | Fix |
|---|---|
| `permission denied: ./run_all.sh` | `chmod +x run_all.sh loc.sh` |
| `./go/pool: No such file or directory` | build it: `(cd go && go build -o pool .)` |
| `No module named matplotlib` | run the setup step, and use `.venv/bin/python`, not the system `python3` |
| `go: command not found` | install Go (`brew install go` on macOS) |

## Notes on interpreting results

- Absolute timings depend on the machine and OS timer behaviour; expect differences of about a millisecond
  between sessions.
- The Python results assume a build **with** the GIL (check with `python -c "import sys; print(sys._is_gil_enabled())"`).
  A free-threaded build changes the `cpu_thread` scenario.
- Go's `cpu` wall time varies between runs because goroutine start order isn't fixed (job 4 lands in a different
  wave). Per-job sleeper latency is the metric that matters there.
