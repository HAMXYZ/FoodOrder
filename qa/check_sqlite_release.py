"""Inspect a consistent OFFLINE SQLite backup, without app/engine imports.

Uses SQLite immutable+read-only mode, refuses active journals, never creates a
database and only emits schema/count/model summaries, not customer records.
This is a compatibility aid, never production deploy/migration approval.
"""
import argparse
import ast
import json
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'BE/src'))
from foodorder.services.linucb_core import SharedLinUCB
from foodorder.services.linucb_personalization import (
    ONLINE_SCHEMA_ID, LEARNING_SETTINGS, PreferenceProfile,
)
from foodorder.services.recommendation_model import CONTEXT_SCHEMA_ID


def expected_policy():
    """Read literal defaults without importing the application's DB module."""
    source=ROOT/'BE/src/foodorder/services/linucb_learning.py'
    tree=ast.parse(source.read_text())
    policy=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='RewardPolicy')
    result={node.target.id:ast.literal_eval(node.value) for node in policy.body
            if isinstance(node,ast.AnnAssign) and node.value is not None}
    result['rating_rewards']=list(result['rating_rewards'])
    return result


def validate_bundle(bundle):
    version=bundle.get('bundle_version')
    if type(version) is not int or version not in (1,2):raise ValueError('Unsupported bundle version')
    dimension,schema=(57,CONTEXT_SCHEMA_ID) if version==1 else (91,ONLINE_SCHEMA_ID)
    required={'bundle_version','schema_id','model'} | ({'users','learning'} if version==2 else set())
    if set(bundle)!=required or bundle['schema_id']!=schema:raise ValueError('Bundle fields/schema mismatch')
    def restore(state):
        model=SharedLinUCB.from_state(state,expected_dimension=dimension,
            expected_schema_id=schema,expected_purpose='serving')
        if model.alpha!=.25 or model.regularization!=1.:raise ValueError('Serving alpha/lambda differs from accepted release')
    restore(bundle['model'])
    users=bundle.get('users',{})
    if version==2:
        if not isinstance(users,dict) or bundle['learning']!=LEARNING_SETTINGS:
            raise ValueError('Learning configuration mismatch')
        for entry in users.values():
            if not isinstance(entry,dict) or set(entry)!={'model','preferences','observations'}:
                raise ValueError('Invalid user model fields')
            if type(entry['observations']) is not int or not 1<=entry['observations']<=64:
                raise ValueError('Invalid observation count')
            PreferenceProfile.restore(entry['preferences']);restore(entry['model'])
    return dict(bundle_version=version,schema_id=schema,dimension=dimension,
                private_models_restored=len(users),aggregate_restored=True,
                upgrade_to_v2_required=version==1)


def inspect_snapshot(database,confirmation,*,integrity=False):
    path=Path(database).expanduser().resolve(strict=True)
    if not path.is_file() or str(path)!=confirmation:raise ValueError('Confirm the existing absolute snapshot path')
    with path.open('rb') as stream:
        if stream.read(16)!=b'SQLite format 3\x00':raise ValueError('Only SQLite offline snapshots are supported')
    for suffix in ['-wal','-journal']:
        journal=Path(str(path)+suffix)
        if journal.exists() and journal.stat().st_size:
            raise ValueError('Use a consistent offline backup without a pending WAL/journal; do not inspect a live file as immutable')
    schema=json.loads((ROOT/'qa/evidence/schema-inventory.json').read_text())
    problems=[];warnings=[]
    report=dict(scope='offline SQLite backup, not verified production',read_only=True,
                deployment_approved=False,missing_tables=[],missing_columns={},
                column_differences={},counts={},online=None,
                not_assessed=['deployed database vendor/driver/mount',
                    'all historical decision contexts, attribution and ledger replay',
                    'indexes/triggers/constraints beyond the listed column checks',
                    'migration rehearsal on an actual production backup',
                    'production backup retention, scheduler and recovery time'])
    with sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for group,expected in schema.items():
            for table,columns in expected.items():
                if table not in tables:
                    report['missing_tables'].append(table);continue
                actual={row[1]:row for row in db.execute(f'PRAGMA table_info("{table}")')}
                absent=[col['name'] for col in columns if col['name'] not in actual]
                if absent:report['missing_columns'][table]=absent
                differences=[]
                for col in columns:
                    if col['name'] not in actual:continue
                    row=actual[col['name']]
                    normalize=lambda value:''.join(value.upper().split())
                    if (normalize(str(col['type']))!=normalize(row[2]) or
                        bool(col['primary_key'])!=bool(row[5]) or
                        bool(col['nullable'])==bool(row[3])):
                        differences.append(col['name'])
                known={col['name'] for col in columns}
                differences += [name for name,row in actual.items() if name not in known and row[3] and row[4] is None and not row[5]]
                if differences:report['column_differences'][table]=differences
        if report['missing_tables']:problems.append('Missing application/online tables; additive provisioning or schema review requires separate approval')
        if report['missing_columns'] or report['column_differences']:problems.append('Schema differs from accepted SQLite schema; manual compatibility review required')
        for table in ['users','orders','order_items','reviews']:
            if table in tables:
                report['counts'][table]=db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        if integrity:
            quick=db.execute('PRAGMA quick_check').fetchone()[0]
            violations=sum(1 for _ in db.execute('PRAGMA foreign_key_check'))
            report['integrity']=dict(quick_check_ok=quick=='ok',foreign_key_violations=violations)
            if quick!='ok' or violations:problems.append('Snapshot integrity/foreign-key check failed')
        else:warnings.append('Full integrity/foreign-key scan not run; use --integrity on an authorized offline backup')
        if not (report['missing_tables'] or report['missing_columns'] or report['column_differences']):
            cfg=db.execute('SELECT generation,policy FROM linucb_learning_config WHERE id=1').fetchone()
            if cfg is None:problems.append('Online configuration is not provisioned')
            else:
                metadata=db.execute('SELECT length(bundle) FROM linucb_learning_generations WHERE generation=?',(cfg[0],)).fetchone()
                if metadata is None:problems.append('Active generation is missing')
                elif metadata[0]>32*1024*1024:problems.append('Active bundle exceeds32MiB inspection budget; arrange a larger offline validation')
                else:
                    raw=db.execute('SELECT bundle FROM linucb_learning_generations WHERE generation=?',(cfg[0],)).fetchone()[0]
                    try:
                        state=validate_bundle(json.loads(raw))
                        report['online']=dict(active_generation=cfg[0],**state)
                        if json.loads(cfg[1])!=expected_policy():problems.append('Provisioned reward policy differs from accepted learner')
                    except (ValueError,TypeError,KeyError,AttributeError):problems.append('Active bundle cannot be restored with accepted model/settings')
        db.rollback()
    report.update(compatibility_checks_passed=not problems,blockers=problems,warnings=warnings)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',type=Path,required=True)
    parser.add_argument('--confirm-database',required=True)
    parser.add_argument('--integrity',action='store_true')
    args=parser.parse_args()
    try:result=inspect_snapshot(args.database,args.confirm_database,integrity=args.integrity)
    except (OSError,ValueError,sqlite3.Error):
        parser.exit(2,'Cannot inspect snapshot: verify path, confirmation, SQLite format and offline consistency. No database was modified.\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['compatibility_checks_passed'] else 1)
