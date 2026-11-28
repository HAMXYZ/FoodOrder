"""Additive checkout migration. Importing never connects or executes DDL.

Not run at application startup. An operator must separately approve execution on
foodorder_dev; checkout returns 503 until this table has been provisioned.
"""
from sqlalchemy import CHAR, JSON, VARCHAR, inspect
from sqlalchemy.dialects.mysql import LONGTEXT
from checkout import checkout_records, metadata
from init_database import validate_target, verify_connection, inspect_schema, normalize_check
import models


def validate_columns(inspector):
    """Reject incompatible existing storage; never repair it automatically."""
    columns = {c['name']: c for c in inspector.get_columns(checkout_records.name)}
    if set(columns) != set(checkout_records.c.keys()) or any(c['nullable'] for c in columns.values()):
        raise RuntimeError('Checkout columns differ or allow nulls; no automatic repair.')
    for name in ('customer_id', 'request_key', 'order_id'):
        storage = columns[name]['type']
        if not isinstance(storage, CHAR) or storage.length != 36:
            raise RuntimeError('Checkout UUID columns must be CHAR(36).')
    storage = columns['payload_hash']['type']
    if not isinstance(storage, VARCHAR) or storage.length != 64:
        raise RuntimeError('Checkout payload hash must be VARCHAR(64).')
    storage = columns['recipient']['type']
    if isinstance(storage, JSON):
        return
    # MariaDB JSON is reflected as LONGTEXT with a JSON_VALID constraint.
    checks = {normalize_check(c['sqltext']) for c in inspector.get_check_constraints(checkout_records.name)}
    if not isinstance(storage, LONGTEXT) or 'json_validrecipient' not in checks:
        raise RuntimeError('Checkout recipient must use validated JSON storage.')


async def migrate(connection):
    validate_target(connection.engine.url, models.Base.metadata)
    await verify_connection(connection)

    def apply(sync):
        inspector = inspect(sync)
        for name in ('users', 'dishes', 'orders', 'order_items'):
            if not inspector.has_table(name):
                raise RuntimeError('Missing prerequisite table; no automatic initialization.')
            if inspector.get_table_options(name).get('mysql_engine', '').lower() != 'innodb':
                raise RuntimeError('Checkout requires transactional InnoDB tables.')
        _, issues = inspect_schema(sync, metadata)
        if issues:
            raise RuntimeError('Checkout schema differs; no automatic repair.')
        if inspector.has_table(checkout_records.name):
            if inspector.get_table_options(checkout_records.name).get('mysql_engine', '').lower() != 'innodb':
                raise RuntimeError('Checkout requires transactional InnoDB tables.')
            validate_columns(inspector)
            return
        checkout_records.create(sync)
    await connection.run_sync(apply)
