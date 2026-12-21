"""Start a loopback-only backend with a disposable database for browser tests."""
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'BE' / 'src'))

with tempfile.TemporaryDirectory(prefix='foodorder-browser-') as directory:
    online = os.getenv('FOODORDER_E2E_ONLINE') == '1'
    # Override inherited configuration before importing any application module.
    os.environ.update(DATABASE_URL='sqlite+aiosqlite:///' + str(Path(directory) / 'browser.db'),
                      SEED_MENU='1', DEMO_RATINGS='0', FOODORDER_ONLINE_LEARNING='1' if online else '0',
                      AI_PROVIDER='', AI_MODEL='',
                      CORS_ORIGINS='http://127.0.0.1:3001')
    from foodorder.api.main import app, password_hash
    from foodorder.core.database import init_db, AsyncSessionLocal, engine
    from foodorder.models.entities import User, UserRole, UserStatus
    async def prepare():
        await init_db()
        if online:
            from foodorder.models.linucb_learning_store import metadata
            from foodorder.services.linucb_learning import provision_state
            async with engine.begin() as connection:
                await connection.run_sync(metadata.create_all)
            async with AsyncSessionLocal.begin() as db:
                await provision_state(db)
        async with AsyncSessionLocal.begin() as db:
            db.add(User(full_name='QA Browser Admin', email='qa-admin@example.com',
                        phone_number='0901234567', password_hash=password_hash.hash('QA-browser-2026'),
                        role=UserRole.ADMIN, status=UserStatus.ACTIVE))
        await engine.dispose()
    asyncio.run(prepare())
    if online:
        # Test-only worker against the same disposable SQLite database.
        # Production scheduling remains an explicit operational decision.
        from foodorder.services.linucb_learning import run_learning_cycle
        original_lifespan = app.router.lifespan_context
        async def learner():
            while True:
                await run_learning_cycle(AsyncSessionLocal)
                await asyncio.sleep(.5)
        @asynccontextmanager
        async def online_lifespan(application):
            async with original_lifespan(application):
                worker = asyncio.create_task(learner())
                try:
                    yield
                finally:
                    worker.cancel()
                    result = await asyncio.gather(worker, return_exceptions=True)
                    if not isinstance(result[0], asyncio.CancelledError):
                        raise RuntimeError('Browser test learner failed') from result[0]
        app.router.lifespan_context = online_lifespan
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8001, log_level='warning')
