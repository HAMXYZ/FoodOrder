"""Explicit additive migration, restricted to isolated test targets in this US.

No CLI/startup invocation, no .env access. Development/production rollout requires
separate operational approval and a reviewed target guard; this helper refuses it.
"""
from sqlalchemy import inspect
import re
from linucb_learning_store import metadata
from linucb_learning import provision_state, RewardPolicy
from sqlalchemy.ext.asyncio import AsyncSession


async def migrate(connection, policy=RewardPolicy()):
    url = connection.engine.url
    if url.get_backend_name() != 'sqlite' and not (url.get_backend_name() in ('mysql','mariadb') and (url.database or '').startswith('foodorder_test_us95_')):
        raise RuntimeError('US9.5 migration restricted to isolated test databases')
    def apply(sync):
        inspector = inspect(sync)
        for name in ('users', 'dishes'):
            if not inspector.has_table(name): raise RuntimeError('Missing prerequisites')
            if url.get_backend_name() != 'sqlite' and inspector.get_table_options(name).get('mysql_engine','').lower() != 'innodb':
                raise RuntimeError('Transactional InnoDB required')
        # Validate ALL existing names before creating anything; never alter/drop.
        for table in metadata.sorted_tables:
            if inspector.has_table(table.name):
                columns = {c['name']:c for c in inspector.get_columns(table.name)}
                if set(columns) != set(table.c.keys()): raise RuntimeError('Existing learning table differs')
                if set(inspector.get_pk_constraint(table.name)['constrained_columns']) != {c.name for c in table.primary_key}:
                    raise RuntimeError('Existing learning primary key differs')
                for column in table.c:
                    actual = columns[column.name]
                    if actual['nullable'] != column.nullable: raise RuntimeError('Existing nullability differs')
                    expected = column.type.dialect_impl(sync.dialect)
                    # MariaDB reflects native JSON as LONGTEXT; schema rollout on
                    # that engine must additionally be inspected by an operator.
                    if url.get_backend_name() == 'sqlite' and actual['type']._type_affinity != expected._type_affinity:
                        raise RuntimeError('Existing learning column type differs')
                actual_fks = {(tuple(f['constrained_columns']), f['referred_table'], tuple(f['referred_columns']),
                               f.get('options',{}).get('ondelete')) for f in inspector.get_foreign_keys(table.name)}
                expected_fks = {(tuple(c.name for c in fk.columns), fk.elements[0].column.table.name,
                                 tuple(e.column.name for e in fk.elements), fk.ondelete) for fk in table.foreign_key_constraints}
                if actual_fks != expected_fks: raise RuntimeError('Existing learning foreign keys differ')
                normalize = lambda value: re.sub(r'\s+', '', str(value)).lower()
                checks = {normalize(c['sqltext']) for c in inspector.get_check_constraints(table.name)}
                from sqlalchemy import CheckConstraint
                expected_checks = {normalize(c.sqltext) for c in table.constraints if isinstance(c,CheckConstraint)}
                if url.get_backend_name() == 'sqlite' and checks != expected_checks:
                    raise RuntimeError('Existing learning check constraints differ')
                if url.get_backend_name() != 'sqlite':
                    raise RuntimeError('Existing MariaDB schema requires explicit operator verification')
        metadata.create_all(sync)
    await connection.run_sync(apply)
    # Join the caller's migration transaction; no commit/rollback of it here.
    async with AsyncSession(bind=connection, join_transaction_mode='create_savepoint') as db:
        async with db.begin(): await provision_state(db,policy)
