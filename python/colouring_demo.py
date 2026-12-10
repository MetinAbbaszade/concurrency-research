"""Function colouring in Python (Nystrom, "What Color is Your Function?"): four runnable consequences.

Run: .venv/bin/python python/colouring_demo.py
"""
import asyncio
import time
import warnings

# Demos 1-3 deliberately create coroutines that are never awaited; hide the
# resulting "coroutine ... was never awaited" RuntimeWarnings to keep output readable.
warnings.simplefilter("ignore", RuntimeWarning)


async def price(item):
    """A 'red' (async) function, e.g. one that would query a remote service."""
    await asyncio.sleep(0.01)
    return len(item)


def demo_1_call_from_sync():
    print("1) A sync caller cannot just call an async function:")
    result = price("apple")
    print(f"   price('apple') returned {result!r}, not a number")


def demo_2_sync_higher_order():
    print("2) Sync library functions cannot take async callbacks:")
    try:
        sorted(["kiwi", "apple"], key=price)
    except TypeError as e:
        print(f"   sorted(..., key=price) -> TypeError: {e}")


def sync_helper():
    """A sync library function that tries to hide async code from its callers."""
    return asyncio.run(price("apple"))


async def demo_3_run_inside_loop():
    print("3) Hiding async code behind a sync wrapper breaks inside a running loop:")
    print(f"   in a thread with no running loop: sync_helper() -> {await asyncio.to_thread(sync_helper)}")
    try:
        sync_helper()
    except RuntimeError as e:
        print(f"   from async code: sync_helper() -> RuntimeError: {e}")


async def ticker(t0, ticks):
    while True:
        ticks.append(round((time.perf_counter() - t0) * 1000))
        await asyncio.sleep(0.05)


async def demo_4_blocking_call(blocking):
    t0, ticks = time.perf_counter(), []
    task = asyncio.create_task(ticker(t0, ticks))
    await asyncio.sleep(0)  # let the ticker start
    if blocking:
        time.sleep(0.3)  # sync ('blue') sleep: the loop cannot run anything else
    else:
        await asyncio.sleep(0.3)  # async ('red') sleep: the loop keeps running other tasks
    task.cancel()
    label = "time.sleep(0.3)        " if blocking else "await asyncio.sleep(0.3)"
    print(f"   {label}: ticker ran at ms {ticks}")


async def async_demos():
    await demo_3_run_inside_loop()
    print("4) A ticker that should run every 50 ms, while another task waits 300 ms:")
    await demo_4_blocking_call(blocking=False)
    await demo_4_blocking_call(blocking=True)


if __name__ == "__main__":
    demo_1_call_from_sync()
    demo_2_sync_higher_order()
    asyncio.run(async_demos())
