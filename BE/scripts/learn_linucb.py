import argparse
import asyncio

import _bootstrap

from foodorder.core.database import AsyncSessionLocal, engine
from foodorder.services.linucb_learning import learning_enabled, run_learning_cycle


async def run() -> None:
    parser = argparse.ArgumentParser(
        description="Reconcile verified LinUCB feedback and publish one model generation."
    )
    parser.add_argument(
        "--enable",
        action="store_true",
        required=True,
        help="Explicitly confirm this one learning cycle",
    )
    parser.parse_args()
    if not learning_enabled():
        raise RuntimeError("Set FOODORDER_ONLINE_LEARNING=1 before running the learner")
    try:
        generation = await run_learning_cycle(AsyncSessionLocal)
        print(f"Published LinUCB generation {generation}.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run())
