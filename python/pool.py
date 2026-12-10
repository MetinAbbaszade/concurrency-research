"""Bounded worker pool: 20 jobs, at most 5 running, each sleeps 100 ms.
With --cpu, job 4 busy-spins for 1 s instead of sleeping: on the event loop
itself (inline), or in a thread or process executor."""
import argparse
import asyncio
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

NUM_JOBS, MAX_CONC, SLEEP_S = 20, 5, 0.1
CPU_JOB, CPU_S = 4, 1.0
EXECUTORS = {"thread": ThreadPoolExecutor, "process": ProcessPoolExecutor}


def spin(seconds):
    """Burn CPU until the deadline passes."""
    deadline = time.perf_counter() + seconds
    while time.perf_counter() < deadline:
        pass


async def main(run, scenario, cpu, out):
    start, end = [0.0] * NUM_JOBS, [0.0] * NUM_JOBS
    sem = asyncio.Semaphore(MAX_CONC)

    async def job(i):
        async with sem:
            start[i] = time.perf_counter() - t0
            if cpu == "inline" and i == CPU_JOB:
                spin(CPU_S)
            elif cpu and i == CPU_JOB:
                await asyncio.get_running_loop().run_in_executor(pool, spin, CPU_S)
            else:
                await asyncio.sleep(SLEEP_S)
            end[i] = time.perf_counter() - t0

    t0 = time.perf_counter()
    pool = EXECUTORS[cpu]() if cpu in EXECUTORS else None
    async with asyncio.TaskGroup() as tg:
        for i in range(NUM_JOBS):
            tg.create_task(job(i))
    wall = time.perf_counter() - t0
    if pool:
        pool.shutdown()

    with open(out, "w") as f:
        f.write("lang,scenario,run,job_id,kind,start_ms,end_ms\n")
        for i in range(NUM_JOBS):
            kind = "cpu" if cpu and i == CPU_JOB else "sleep"
            f.write(f"python,{scenario},{run},{i},{kind},{start[i]*1000:.3f},{end[i]*1000:.3f}\n")
    print(f"python,{scenario},{run},{wall*1000:.3f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=int, default=1)
    p.add_argument("--scenario", default="baseline")
    p.add_argument("--cpu", choices=["inline", "thread", "process"])
    p.add_argument("--out", default="pool_py.csv")
    args = p.parse_args()
    asyncio.run(main(args.run, args.scenario, args.cpu, args.out))
