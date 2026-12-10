"""Per-scenario statistics from results/wall_times.csv and results/raw/*.csv.

Sleeper latency = end_ms - start_ms of a sleep job (ideal: 100 ms).
"slow/run" = sleep jobs per run whose latency exceeded 150 ms.
"hung" = runs killed by run_all.sh's timeout (they have no wall time and no raw CSV).
"""
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"


def load():
    wall, hung = defaultdict(list), defaultdict(int)
    for r in csv.DictReader(open(RESULTS / "wall_times.csv")):
        key = r["lang"], r["scenario"]
        if r["wall_ms"] == "hung":
            hung[key] += 1
        else:
            wall[key].append(float(r["wall_ms"]))
    lat = defaultdict(list)
    for path in sorted((RESULTS / "raw").glob("*.csv")):
        for r in csv.DictReader(open(path)):
            lat[r["lang"], r["scenario"], r["kind"]].append(float(r["end_ms"]) - float(r["start_ms"]))
    return wall, hung, lat


def rows():
    wall, hung, lat = load()
    for key in dict.fromkeys([*wall, *hung]):  # keeps first-seen order
        w, sl, cpu = wall.get(key, []), lat.get((*key, "sleep"), []), lat.get((*key, "cpu"))
        yield {
            "lang": key[0], "scenario": key[1], "runs": len(w) + hung[key], "hung": hung[key],
            "wall_med": st.median(w) if w else None,
            "wall_min": min(w) if w else None, "wall_max": max(w) if w else None,
            "sleep_med": st.median(sl) if sl else None, "sleep_max": max(sl) if sl else None,
            "slow_per_run": sum(d > 150 for d in sl) / len(w) if w else None,
            "cpu_med": st.median(cpu) if cpu else None,
        }


def fmt(v, width):
    return f"{v:{width}.1f}" if v is not None else f"{'-':>{width}}"


if __name__ == "__main__":
    print(f"{'lang':7}{'scenario':42}{'runs':>5}{'hung':>5}{'wall med':>10}{'min':>9}{'max':>9}"
          f"{'sleep med':>11}{'sleep max':>11}{'slow/run':>10}{'cpu job med':>13}")
    for r in rows():
        print(f"{r['lang']:7}{r['scenario']:42}{r['runs']:5}{r['hung']:5}"
              + "".join(fmt(r[k], w) for k, w in [("wall_med", 10), ("wall_min", 9), ("wall_max", 9),
                                                  ("sleep_med", 11), ("sleep_max", 11),
                                                  ("slow_per_run", 10), ("cpu_med", 13)]))
