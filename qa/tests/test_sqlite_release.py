"""Readiness checks use local fixtures, never any production URL or database."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
os.environ['DATABASE_URL']='sqlite+aiosqlite:///:memory:'
sys.path[:0]=[str(ROOT/'qa'),str(ROOT/'BE/src'),str(ROOT/'BE/tests')]
from check_sqlite_release import inspect_snapshot,expected_policy
from test_linucb_personalization import legacy_database
from foodorder.services.linucb_learning import RewardPolicy
from foodorder.services.linucb_migration import migrate_local


def fixture_database(tmp_path):
    path=(tmp_path/'snapshot.db').resolve()
    asyncio.run(legacy_database(path))
    return path


def test_absent_wrong_confirmation_and_non_sqlite_do_not_create_database(tmp_path):
    missing=tmp_path/'absent.db'
    with pytest.raises(FileNotFoundError):inspect_snapshot(missing,str(missing))
    assert not missing.exists()
    other=tmp_path/'not-db';other.write_text('not a database')
    with pytest.raises(ValueError):inspect_snapshot(other,str(other))
    assert other.read_text()=='not a database'


def test_v1_read_only_summary_matches_accepted_policy_and_contains_no_customer_rows(tmp_path):
    path=fixture_database(tmp_path);before=hashlib.sha256(path.read_bytes()).hexdigest()
    files=set(tmp_path.iterdir())
    with pytest.raises(ValueError):inspect_snapshot(path,'wrong')
    result=inspect_snapshot(path,str(path),integrity=True)
    assert result['compatibility_checks_passed'],result
    assert result['online']['dimension']==57 and result['online']['upgrade_to_v2_required']
    assert result['counts']=={'users':1,'orders':1,'order_items':1,'reviews':0}
    assert result['integrity']=={'quick_check_ok':True,'foreign_key_violations':0}
    assert expected_policy()==RewardPolicy().payload()
    assert '@example.com' not in json.dumps(result)
    assert not result['deployment_approved']
    assert before==hashlib.sha256(path.read_bytes()).hexdigest() and set(tmp_path.iterdir())==files


def test_v2_snapshot_restores_private_and_aggregate_without_migration(tmp_path):
    path=fixture_database(tmp_path)
    asyncio.run(migrate_local(path,confirmation=str(path),action='upgrade',backup_directory=tmp_path/'backups'))
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    result=inspect_snapshot(path,str(path),integrity=True)
    assert result['compatibility_checks_passed'],result
    assert result['online']['bundle_version']==2 and result['online']['dimension']==91
    assert result['online']['private_models_restored']==1 and result['online']['aggregate_restored']
    assert not result['online']['upgrade_to_v2_required']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before


def test_partial_online_schema_is_a_blocker(tmp_path):
    path=fixture_database(tmp_path)
    with sqlite3.connect(path) as db:db.execute('DROP TABLE linucb_feedback_bindings')
    result=inspect_snapshot(path,str(path))
    assert not result['compatibility_checks_passed']
    assert 'linucb_feedback_bindings' in result['missing_tables']


def test_pending_wal_is_refused_instead_of_ignoring_uncheckpointed_data(tmp_path):
    path=fixture_database(tmp_path);wal=Path(str(path)+'-wal');wal.write_bytes(b'pending')
    with pytest.raises(ValueError,match='offline backup'):inspect_snapshot(path,str(path))
    assert wal.read_bytes()==b'pending'


def test_cli_never_imports_ambient_application_database_or_emits_customer_records(tmp_path):
    path=fixture_database(tmp_path)
    result=subprocess.run([sys.executable,str(ROOT/'qa/check_sqlite_release.py'),
        '--database',str(path),'--confirm-database',str(path)],
        env=dict(os.environ,DATABASE_URL='not-a-valid-sqlalchemy-url'),
        text=True,capture_output=True,check=True)
    report=json.loads(result.stdout)
    assert report['compatibility_checks_passed'] and not report['deployment_approved']
    assert '@example.com' not in result.stdout


@pytest.mark.parametrize('failure',['policy','matrix','column'])
def test_policy_model_or_schema_difference_blocks_release(tmp_path,failure):
    path=fixture_database(tmp_path)
    with sqlite3.connect(path) as db:
        if failure=='policy':db.execute("UPDATE linucb_learning_config SET policy='{}' WHERE id=1")
        elif failure=='column':db.execute('ALTER TABLE orders RENAME COLUMN delivery_address TO legacy_address')
        else:
            generation,raw=db.execute('SELECT generation,bundle FROM linucb_learning_generations ORDER BY generation DESC LIMIT 1').fetchone()
            bundle=json.loads(raw);bundle['model']['a'][0][0]=-100
            db.execute('UPDATE linucb_learning_generations SET bundle=? WHERE generation=?',(json.dumps(bundle),generation))
    result=inspect_snapshot(path,str(path))
    assert not result['compatibility_checks_passed']
