"""Explicit local SQLite data migration; no production URL or DDL is used."""
import asyncio
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.engine import URL

from foodorder.models.linucb_learning_store import config, generations
from foodorder.services.linucb_learning import (
    LearningError, model_from_bundle, restore_generation, upgrade_personalization,
)


def local_database(path, confirmation):
    database = Path(path).expanduser().resolve(strict=True)
    if not database.is_file() or str(database) != confirmation:
        raise LearningError('Confirmation must exactly match the existing local SQLite absolute path')
    with database.open('rb') as stream:
        if stream.read(16) != b'SQLite format 3\x00':
            raise LearningError('Only an existing local SQLite database is supported')
    return database


def _backup(database, destination, expected_generation):
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(descriptor)
    try:
        with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as source:
            with sqlite3.connect(destination) as backup:
                source.backup(backup)
                if backup.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise LearningError('Backup integrity check failed')
                actual = backup.execute('SELECT generation FROM linucb_learning_config WHERE id=1').fetchone()
                if actual != (expected_generation,):
                    raise LearningError('Backup generation does not match locked source')
        with destination.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest()
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def _write_manifest(path, payload):
    temporary = path.with_suffix('.tmp-' + uuid4().hex)
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


async def migrate_local(database_path, *, confirmation, action='status',
                        backup_directory=None, target_generation=None):
    database = local_database(database_path, confirmation)
    if action not in ('status', 'upgrade', 'rollback'):
        raise LearningError('Unknown migration action')
    if action == 'rollback' and (type(target_generation) is not int or target_generation < 0):
        raise LearningError('Rollback requires a nonnegative target generation')
    if action != 'rollback' and target_generation is not None:
        raise LearningError('Target generation applies only to rollback')
    if action != 'status' and backup_directory is None:
        raise LearningError('A backup directory is required before mutation')
    engine = create_async_engine(URL.create('sqlite+aiosqlite', database=str(database)),
                                 connect_args={'timeout': 30})
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessions() as db:
            if action != 'status':
                await db.execute(text('BEGIN IMMEDIATE'))
            cfg = (await db.execute(select(config).where(config.c.id == 1))).mappings().one()
            previous = (await db.execute(select(generations).where(
                generations.c.generation == cfg['generation']))).mappings().one()
            model_from_bundle(previous['bundle'])
            result = dict(action=action, database=str(database),
                          from_generation=cfg['generation'],
                          from_version=previous['bundle']['bundle_version'])
            if action == 'status':
                return {**result, 'to_generation': cfg['generation'],
                        'to_version': previous['bundle']['bundle_version']}
            folder = Path(backup_directory).expanduser().resolve()
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            backup = folder / f'{database.stem}-before-{action}-{stamp}-{uuid4().hex[:8]}.db'
            checksum = await asyncio.to_thread(_backup, database, backup, cfg['generation'])
            result.update(backup=str(backup), backup_sha256=checksum)
            manifest = backup.with_suffix('.json')
            _write_manifest(manifest, {**result, 'state': 'backup_verified'})
            # A backup must succeed before any generation or pointer is changed.
            if action == 'upgrade':
                target = await upgrade_personalization(db)
            else:
                target = await restore_generation(db, target_generation)
            row = (await db.execute(select(generations.c.bundle).where(
                generations.c.generation == target))).scalar_one()
            result.update(to_generation=target, to_version=row['bundle_version'])
            await db.commit()
            result['state'] = 'committed'
            try:
                _write_manifest(manifest, result)
            except OSError:
                # The initial manifest still has the backup and rollback pointer.
                # Do not falsely report a failed DB transaction after commit.
                result['manifest_warning'] = 'Database committed; final manifest update failed. Run status.'
            return result
    finally:
        await engine.dispose()
