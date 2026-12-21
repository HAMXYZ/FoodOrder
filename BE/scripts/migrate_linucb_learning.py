import argparse
import asyncio
from pathlib import Path

import _bootstrap
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession

from foodorder.core.database import engine
from foodorder.models.linucb_learning_store import metadata
from foodorder.services.linucb_learning import RewardPolicy, provision_state


def _validate_schema(connection) -> None:
    url = connection.engine.url
    backend = url.get_backend_name()
    if backend not in ("sqlite", "mysql", "mariadb"):
        raise RuntimeError("Learning migration supports SQLite and MariaDB only")
    inspector = inspect(connection)
    prerequisites = (
        "users",
        "dishes",
        "orders",
        "order_items",
        "interactions",
        "reviews",
    )
    if any(not inspector.has_table(name) for name in prerequisites):
        raise RuntimeError("Initialize the FoodOrder schema before this migration")
    if backend in ("mysql", "mariadb"):
        for name in prerequisites:
            options = inspector.get_table_options(name)
            if options.get("mysql_engine", "").lower() != "innodb":
                raise RuntimeError("Transactional InnoDB is required")

    existing = [table.name for table in metadata.sorted_tables if inspector.has_table(table.name)]
    if existing and len(existing) != len(metadata.tables):
        raise RuntimeError("Partial LinUCB learning schema found; inspect it manually")
    for table in metadata.sorted_tables:
        if not inspector.has_table(table.name):
            continue
        columns = {column["name"] for column in inspector.get_columns(table.name)}
        if columns != set(table.c.keys()):
            raise RuntimeError(f"Existing table {table.name} has unexpected columns")
        primary_key = set(inspector.get_pk_constraint(table.name)["constrained_columns"])
        if primary_key != {column.name for column in table.primary_key}:
            raise RuntimeError(f"Existing table {table.name} has an unexpected primary key")
    metadata.create_all(connection)


async def migrate() -> None:
    database = engine.url.database or ""
    database_name = Path(database).name if database != ":memory:" else database
    parser = argparse.ArgumentParser(
        description="Add the optional LinUCB online-learning tables."
    )
    parser.add_argument(
        "--confirm-database",
        required=True,
        help="Must exactly match the configured database name/path",
    )
    parser.add_argument("--schema-version", type=int, choices=[1, 2], default=2,
                        help="Initial bundle version; existing state is never upgraded implicitly")
    args = parser.parse_args()
    if args.confirm_database != database_name:
        raise RuntimeError(
            f"Target confirmation mismatch; configured database is {database_name!r}"
        )
    async with engine.begin() as connection:
        await connection.run_sync(_validate_schema)
        async with AsyncSession(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as db:
            async with db.begin():
                await provision_state(db, RewardPolicy(), version=args.schema_version)
    print("LinUCB learning tables provisioned additively.")


if __name__ == "__main__":
    asyncio.run(migrate())
