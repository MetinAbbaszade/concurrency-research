"""Gantt-style timelines (one bar per job) -> results/charts/*.png.

Each panel shows ONE run: the run whose wall time is closest to that scenario's
median (ties -> lower run number). All panels share the same time axis.
"""
import csv
import math
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

RESULTS = Path(__file__).resolve().parent.parent / "results"
CHARTS = RESULTS / "charts"

# Reference palette slots 1-2 (blue, orange) and recessive chrome.
COLORS = {"sleep": "#257de0", "cpu": "#f47230"}
LEGEND = {"sleep": "sleep job (100 ms)", "cpu": "CPU job (1 s busy spin)"}
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

LABELS = {
    ("go", "baseline"): "Go: goroutines + channel semaphore",
    ("python", "baseline"): "Python: asyncio + Semaphore",
    ("go", "cpu"): "Go (GOMAXPROCS=10)",
    ("python", "cpu"): "Python: spin on the event loop",
    ("go", "cpu_gomaxprocs1"): "Go, GOMAXPROCS=1, async preemption ON",
    ("go", "cpu_gomaxprocs1_noasyncpreempt"): "Go, GOMAXPROCS=1, async preemption OFF",
    ("go", "cpu_callfree_gomaxprocs1"): "Go, GOMAXPROCS=1, async preemption ON",
    ("go", "cpu_callfree_gomaxprocs1_noasyncpreempt"): "Go, GOMAXPROCS=1, async preemption OFF",
    ("python", "cpu_thread"): "Python: spin in ThreadPoolExecutor",
    ("python", "cpu_process"): "Python: spin in ProcessPoolExecutor",
}

FIGURES = [
    ("1_baseline", "Baseline: 20 jobs × 100 ms sleep, at most 5 at once",
     [("go", "baseline"), ("python", "baseline")]),
    ("2_cpu_job", "Job 4 busy-spins for 1 s instead of sleeping",
     [("go", "cpu"), ("python", "cpu")]),
    ("3_go_gomaxprocs1", "Go, one P: spin loop that calls time.Now() each iteration",
     [("go", "cpu_gomaxprocs1"), ("go", "cpu_gomaxprocs1_noasyncpreempt")]),
    ("4_go_async_preemption", "Go, one P: spin loop with no function calls",
     [("go", "cpu_callfree_gomaxprocs1"), ("go", "cpu_callfree_gomaxprocs1_noasyncpreempt")]),
    ("5_python_executors", "Python: where the CPU job runs",
     [("python", "cpu"), ("python", "cpu_thread"), ("python", "cpu_process")]),
]


def load_wall():
    wall, hung = defaultdict(dict), defaultdict(int)
    for r in csv.DictReader(open(RESULTS / "wall_times.csv")):
        key = r["lang"], r["scenario"]
        if r["wall_ms"] == "hung":
            hung[key] += 1
        else:
            wall[key][int(r["run"])] = float(r["wall_ms"])
    return wall, hung


def load_jobs(lang, scenario, run):
    return list(csv.DictReader(open(RESULTS / "raw" / f"{lang}_{scenario}_{run}.csv")))


def representative(runs):
    med = st.median(runs.values())
    return min(runs, key=lambda r: (abs(runs[r] - med), r))


def x_limit():
    ends = [float(r["end_ms"]) for p in (RESULTS / "raw").glob("*.csv") for r in csv.DictReader(open(p))]
    return math.ceil(max(ends) / 100) * 100 + 100


def draw(ax, key, wall, hung, xmax, kinds):
    ax.set_xlim(0, xmax)
    ax.set_ylim(19.6, -0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("time since pool start (ms)", color=INK2, fontsize=9)

    runs = wall.get(key)
    if not runs:
        ax.set_title(LABELS[key], loc="left", fontsize=10, color=INK)
        ax.text(0.5, 0.5, f"No timeline: did not finish within the 5 s timeout\n"
                          f"in {hung[key]} of {hung[key]} runs (killed, no job data)",
                transform=ax.transAxes, ha="center", va="center", color=INK, fontsize=10)
        return
    run = representative(runs)
    ax.set_title(f"{LABELS[key]}\nrun {run} of {len(runs)} (median-wall run), wall {runs[run]:.1f} ms",
                 loc="left", fontsize=10, color=INK)
    for job in load_jobs(*key, run):
        start, end = float(job["start_ms"]), float(job["end_ms"])
        ax.barh(int(job["job_id"]), end - start, left=start, height=0.7,
                color=COLORS[job["kind"]], edgecolor="white", linewidth=0.5)
        kinds.add(job["kind"])
    ax.axvline(runs[run], color=INK2, linewidth=1, linestyle="--")


def main():
    CHARTS.mkdir(exist_ok=True)
    wall, hung = load_wall()
    xmax = x_limit()
    for name, title, keys in FIGURES:
        fig, axes = plt.subplots(1, len(keys), figsize=(6 * len(keys), 4.8), sharey=True)
        kinds = set()
        for ax, key in zip(axes, keys):
            draw(ax, key, wall, hung, xmax, kinds)
        axes[0].set_ylabel("job id", color=INK2, fontsize=9)
        axes[0].set_yticks(range(20))
        fig.suptitle(title, x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold")
        if len(kinds) > 1:
            fig.legend(handles=[Patch(color=COLORS[k], label=LEGEND[k]) for k in ("sleep", "cpu")],
                       loc="upper right", frameon=False, fontsize=9, ncols=2)
        fig.tight_layout()
        out = CHARTS / f"{name}.png"
        fig.savefig(out, dpi=200, facecolor="white")
        plt.close(fig)
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
