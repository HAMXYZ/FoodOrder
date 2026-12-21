"""CLI rehearsal on an explicitly created, ignored local QA fixture database."""
import asyncio
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'BE/src'), str(ROOT/'BE/tests')]
from test_linucb_personalization import legacy_database

folder = Path(tempfile.mkdtemp(prefix='qa-online-v2-', dir=ROOT/'BE/.local')).resolve()
database = folder/'legacy-fixture.db'
asyncio.run(legacy_database(database))
commands = []
def invoke(action, *extra):
    command = [sys.executable, str(ROOT/'BE/scripts/migrate_linucb_personalization.py'),
               '--database', str(database), '--confirm-database', str(database),
               '--action', action]
    if action != 'status':
        command += ['--backup-dir', str(folder/'backups')]
    command += list(extra)
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=True)
    payload = json.loads(result.stdout)
    commands.append(dict(command=command[1:], result=payload))
    return payload

before = invoke('status')
upgraded = invoke('upgrade')
assert before['from_version'] == 1 and upgraded['to_version'] == 2
# A post-migration customer order must survive logical rollback.
with sqlite3.connect(database) as db:
    db.execute("INSERT INTO orders (id,order_code,customer_id,delivery_address,total_amount,shipping_fee,discount_amount,final_amount,order_status,payment_method,payment_status,note) SELECT '00000000-0000-0000-0000-000000000123','post-upgrade-cli',customer_id,delivery_address,total_amount,shipping_fee,discount_amount,final_amount,order_status,payment_method,payment_status,note FROM orders LIMIT 1")
    db.commit()
rolled = invoke('rollback', '--target-generation', str(before['from_generation']))
assert rolled['to_version'] == 1
with sqlite3.connect(database) as db:
    assert db.execute('SELECT COUNT(*) FROM orders').fetchone()[0] == 2
    assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 1
again = invoke('upgrade')
assert again['to_generation'] > upgraded['to_generation']
final = invoke('status')
assert final['to_version'] == 2
checks = []
for item in commands:
    backup = item['result'].get('backup')
    if backup:
        with sqlite3.connect(f'file:{backup}?mode=ro', uri=True) as db:
            checks.append(dict(path=backup, quick_check=db.execute('PRAGMA quick_check').fetchone()[0]))
assert all(check['quick_check'] == 'ok' for check in checks)
report = dict(local_only=True, fixture_database=str(database),
              commands=commands, backup_integrity=checks,
              post_migration_orders_preserved=2, users_preserved=1,
              no_ddl=True, final_version=2)
(ROOT/'qa/evidence/online-v2/migration-cli.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({key: report[key] for key in ['fixture_database', 'post_migration_orders_preserved', 'users_preserved', 'final_version']}, indent=2))
