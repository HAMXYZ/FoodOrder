"""Explicit one-cycle isolated operator runner. Never invoked by web startup."""
import argparse
import asyncio
import os
from pathlib import Path
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from linucb_learning import run_learning_cycle, export_generation

async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--enable', action='store_true')
    parser.add_argument('--checkpoint-directory', type=Path)
    args = parser.parse_args()
    if not args.enable: raise RuntimeError('Explicit --enable required; production remains disabled')
    url = make_url(os.environ.get('DATABASE_URL',''))
    if not (url.database or '').startswith('foodorder_test_us95_'):
        raise RuntimeError('This runner only accepts isolated foodorder_test_us95_* databases')
    engine = create_async_engine(url, echo=False)
    try:
        sessions = async_sessionmaker(engine,expire_on_commit=False,autoflush=False)
        generation = await run_learning_cycle(sessions,enabled=True)
        if args.checkpoint_directory: await export_generation(sessions,args.checkpoint_directory)
        print('Published generation:',generation)
    finally: await engine.dispose()

if __name__ == '__main__':
    try: asyncio.run(run())
    except Exception:
        # No engine URL, SQL parameters, secret or private review details in CLI logs.
        raise SystemExit('Learning did not finish; verify isolated target, schema, sources and policy.')
