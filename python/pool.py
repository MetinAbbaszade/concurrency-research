"""Bounded worker pool: 20 jobs, at most 5 running, each sleeps 100 ms."""
import argparse
import asyncio
import time

NUM_JOBS, MAX_CONC, SLEEP_S = 20, 5, 0.1


async def job(i, sem, t0, start, end):
    async with sem:
        start[i] = time.perf_counter() - t0
        await asyncio.sleep(SLEEP_S)
        end[i] = time.perf_counter() - t0


async def main(run, out):
    start, end = [0.0] * NUM_JOBS, [0.0] * NUM_JOBS
    sem = asyncio.Semaphore(MAX_CONC)

    t0 = time.perf_counter()
    async with asyncio.TaskGroup() as tg:
        for i in range(NUM_JOBS):
            tg.create_task(job(i, sem, t0, start, end))
    wall = time.perf_counter() - t0

    with open(out, "w") as f:
        f.write("lang,scenario,run,job_id,kind,start_ms,end_ms\n")
        for i in range(NUM_JOBS):
            f.write(f"python,baseline,{run},{i},sleep,{start[i]*1000:.3f},{end[i]*1000:.3f}\n")
    print(f"python,baseline,{run},{wall*1000:.3f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=int, default=1)
    p.add_argument("--out", default="pool_py.csv")
    args = p.parse_args()
    asyncio.run(main(args.run, args.out))
