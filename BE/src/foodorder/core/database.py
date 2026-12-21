from pathlib import Path
import os
from dotenv import load_dotenv
from fastapi import Request
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

BACKEND_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(BACKEND_ROOT / '.env')
data_dir = BACKEND_ROOT / '.local'
data_dir.mkdir(exist_ok=True)
DATABASE_URL = os.getenv('DATABASE_URL', f"sqlite+aiosqlite:///{(data_dir / 'foodorder.db').as_posix()}")
class Base(DeclarativeBase):
    pass
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True,
    connect_args={'timeout': 30} if DATABASE_URL.startswith('sqlite') else {})
if DATABASE_URL.startswith('sqlite'):
    @event.listens_for(engine.sync_engine, 'connect')
    def configure_sqlite(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('PRAGMA busy_timeout=30000')
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
async def get_db(request: Request):
    async with AsyncSessionLocal() as session:
        # Lock before reads in mutations: SQLite has no SELECT FOR UPDATE.
        # Online recommendations also write decision logs despite using GET.
        decision_read = (request.method == 'GET' and request.url.path == '/api/recommendations'
                         and os.getenv('FOODORDER_ONLINE_LEARNING') == '1')
        if DATABASE_URL.startswith('sqlite') and (decision_read or request.method not in ('GET', 'HEAD', 'OPTIONS')):
            await session.execute(text('BEGIN IMMEDIATE'))
        try:
            yield session
        finally:
            await session.rollback()
async def ping_db():
    async with engine.connect() as conn:
        await conn.execute(text('SELECT 1'))
