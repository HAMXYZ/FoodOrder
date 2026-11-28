"""Offline MariaDB DDL/reflection checks; no database connection or actual DDL."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy.engine import URL
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, LONGTEXT, JSON, dialect
from sqlalchemy.schema import CreateTable
import migrate_checkout
from checkout import checkout_records


def reflected_columns():
    return [
        {'name': name, 'nullable': False, 'type': CHAR(36)}
        for name in ('customer_id', 'request_key', 'order_id')
    ] + [
        {'name': 'payload_hash', 'nullable': False, 'type': VARCHAR(64)},
        # MariaDB reflects JSON as LONGTEXT + json_valid CHECK.
        {'name': 'recipient', 'nullable': False, 'type': LONGTEXT(collation='utf8mb4_bin')},
    ]


class MariaDBCheckoutSchema(unittest.IsolatedAsyncioTestCase):
    async def run_migration_mock(self, columns, checks=None):
        connection = SimpleNamespace(engine=SimpleNamespace(url=URL.create(
            'mysql+asyncmy', username='foodorder_app', database='foodorder_dev')))
        inspector = MagicMock()
        inspector.has_table.return_value = True
        inspector.get_table_options.return_value = {'mysql_engine': 'InnoDB'}
        inspector.get_columns.return_value = columns
        inspector.get_check_constraints.return_value = checks if checks is not None else [
            {'sqltext': 'json_valid(`recipient`)'}]
        async def run(callback):
            callback(MagicMock())
        connection.run_sync = run
        with patch.object(migrate_checkout, 'verify_connection', AsyncMock()), \
             patch.object(migrate_checkout, 'inspect', return_value=inspector), \
             patch.object(migrate_checkout, 'inspect_schema', return_value=(set(), [])), \
             patch.object(checkout_records, 'create') as create:
            try:
                await migrate_checkout.migrate(connection)
            finally:
                create.assert_not_called() # Existing data must never be repaired/overwritten.

    async def test_mariadb_longtext_json_alias_is_accepted(self):
        await self.run_migration_mock(reflected_columns())

    async def test_truncated_hash_column_is_rejected(self):
        columns = reflected_columns()
        columns[3]['type'] = VARCHAR(32)
        with self.assertRaises(RuntimeError):
            await self.run_migration_mock(columns)

    async def test_wrong_uuid_storage_is_rejected(self):
        for name in ('customer_id', 'request_key', 'order_id'):
            columns = reflected_columns()
            next(c for c in columns if c['name'] == name)['type'] = VARCHAR(36)
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                await self.run_migration_mock(columns)

    async def test_short_text_instead_of_recipient_json_is_rejected(self):
        columns = reflected_columns()
        columns[4]['type'] = VARCHAR(255)
        with self.assertRaises(RuntimeError):
            await self.run_migration_mock(columns)

    async def test_longtext_without_json_check_is_rejected(self):
        with self.assertRaises(RuntimeError):
            await self.run_migration_mock(reflected_columns(), checks=[])

    async def test_native_json_and_nullable_guard(self):
        columns = reflected_columns()
        columns[4]['type'] = JSON()
        await self.run_migration_mock(columns, checks=[])
        columns[4]['nullable'] = True
        with self.assertRaises(RuntimeError):
            await self.run_migration_mock(columns)

    def test_compiled_ddl_has_transactional_engine_and_database_constraints(self):
        sql = str(CreateTable(checkout_records).compile(dialect=dialect()))
        for fragment in ('PRIMARY KEY (customer_id, request_key)', 'UNIQUE (order_id)',
                         'FOREIGN KEY(customer_id) REFERENCES users (id)',
                         'FOREIGN KEY(order_id) REFERENCES orders (id)',
                         'payload_hash VARCHAR(64) NOT NULL', 'recipient JSON NOT NULL',
                         'ENGINE=InnoDB', 'CHARSET=utf8mb4'):
            self.assertIn(fragment, sql)
        self.assertNotIn('DROP ', sql)
        self.assertNotIn('ALTER ', sql)
