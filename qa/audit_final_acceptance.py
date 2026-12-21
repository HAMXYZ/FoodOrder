"""Read-only acceptance audit; never runs an app, migration, tuner or policy.

Sensitive-content checks emit only rule/path/line, never matching values. This
is a targeted publication check, not a penetration test or a secret-scan proof.
"""
from collections import defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'qa/evidence/final-acceptance'
sys.path.insert(0,str(ROOT/'BE/experiments'))


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_csv(path):
    with path.open(newline='') as stream:return list(csv.DictReader(stream))


def audit():
    import run_quality
    import run_bandit_simulation
    quality=ROOT/'qa/evidence/linucb-quality'
    simulation=ROOT/'qa/evidence/bandit-simulation'
    run_quality.check(quality)
    run_bandit_simulation.check(simulation)
    before=json.loads((OUTPUT/'before-inventory.json').read_text())
    allowed={'README.md','QA_REPORT.md'}
    changed=[name for name,value in before.items()
             if not (ROOT/name).is_file() or fingerprint(ROOT/name)!=value]
    unexpected=[name for name in changed if name not in allowed]
    if unexpected:raise RuntimeError('Earlier source/evidence changed: '+str(unexpected))
    immutable_evidence=[name for name in before if name.startswith('qa/evidence/')]
    for name in immutable_evidence:assert fingerprint(ROOT/name)==before[name],name
    simulation_run=json.loads((simulation/'run.json').read_text())
    for name,value in simulation_run['artifact_sha256'].items():
        assert fingerprint(simulation/name)==value,name
    quality_audit=json.loads((quality/'scope-and-provenance-audit.json').read_text())
    for name,value in quality_audit['frozen_result_hashes'].items():
        assert fingerprint(quality/name)==value,name
    for folder in [quality,simulation]:
        manifest=json.loads((folder/'figure-manifest.json').read_text())
        for name,value in manifest['files'].items():
            assert fingerprint(folder/name)==value,name
    # Recompute every requested simulation checkpoint CI independently of the
    # experiment summary helper, without generating any new outcomes.
    grouped=defaultdict(list)
    for row in load_csv(simulation/'seed-checkpoints.csv'):
        grouped[(row['scenario'],row['policy'],row['interaction'])].append(row)
    summary=load_csv(simulation/'checkpoint-summary.csv')
    assert len(grouped)==175
    for row in summary:
        samples=grouped[(row['scenario'],row['policy'],row['interaction'])]
        assert len(samples)==len({r['seed'] for r in samples})==30
        values=[float(sample[row['metric']]) for sample in samples]
        mean=sum(values)/30
        standard=math.sqrt(sum((value-mean)**2 for value in values)/29)
        half=2.045229642132703*standard/math.sqrt(30)
        for name,expected in [('mean',mean),('ci95_low',mean-half),('ci95_high',mean+half)]:
            assert math.isclose(float(row[name]),expected,abs_tol=1e-8),row
    # Stored historical document hashes describe the old run, not today's README.
    historical_doc_drift=[]
    old=json.loads((simulation/'artifact-manifest.json').read_text())
    for name,value in old.items():
        actual=fingerprint(ROOT/name)
        if actual!=value:
            if name not in allowed:raise RuntimeError('Historical artifact mismatch: '+name)
            historical_doc_drift.append(dict(path=name,recorded_sha256=value,current_sha256=actual))
    files=[name.decode() for name in subprocess.check_output(
        ['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).split(b'\0') if name]
    forbidden=[]; findings=[]; conflicts=[]; large=[]
    rules={
        'private_key':re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
        'provider_key':re.compile(r'\b(?:sk-[A-Za-z0-9_-]{24,}|AIza[A-Za-z0-9_-]{30,}|AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{30,})\b'),
        'credential_url':re.compile(r'\b(?:postgres(?:ql)?|mysql|mariadb)(?:\+\w+)?://[^\s:/]+:[^\s@]+@'),
        'jwt_value':re.compile(r'\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{15,}\b'),
    }
    for name in files:
        path=ROOT/name
        if not path.is_file():continue
        parts=path.relative_to(ROOT).parts
        if (path.name.startswith('.env') and path.name!='.env.example') or (
            path.suffix.lower() in {'.db','.sqlite','.sqlite3','.pem','.key','.tmp','.bak'}
            or any(part in {'.venv','node_modules','__pycache__','.next','.pytest_cache','test-results'} for part in parts)):
            forbidden.append(name)
        if path.stat().st_size>10_000_000:large.append(dict(path=name,bytes=path.stat().st_size))
        if path.suffix.lower() in {'.png','.jpg','.jpeg','.webp','.ico','.woff','.woff2','.zip'}:continue
        try:text=path.read_text(encoding='utf-8')
        except (UnicodeDecodeError,OSError):continue
        # Never echo a candidate value; static detector limitations are reported.
        for number,line in enumerate(text.splitlines(),1):
            for rule,pattern in rules.items():
                if pattern.search(line):findings.append(dict(path=name,line=number,rule=rule))
            if re.match(r'^(?:<<<<<<< |=======\s*$|>>>>>>> )',line):
                conflicts.append(dict(path=name,line=number))
    ignore_paths=['BE/.env','FE/.env.local','BE/.local/foodorder.db',
                  'BE/.local/private-backups/example.db','BE/.venv/bin/python',
                  'FE/node_modules/example','FE/.next/example','FE/test-results/example',
                  'BE/src/foodorder/__pycache__/example.pyc']
    ignored=subprocess.run(['git','check-ignore','--stdin'],input='\n'.join(ignore_paths)+'\n',
                           text=True,capture_output=True,cwd=ROOT)
    missing_ignores=sorted(set(ignore_paths)-set(ignored.stdout.splitlines()))
    diff=subprocess.run(['git','diff','--check'],cwd=ROOT,capture_output=True,text=True)
    branch=subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()
    junit=ET.parse(OUTPUT/'backend-junit.xml').getroot()
    testcases=junit.findall('.//testcase')
    failed=[case.attrib.get('name') for case in testcases if case.find('failure') is not None or case.find('error') is not None]
    skipped=[case.attrib.get('name') for case in testcases if case.find('skipped') is not None]
    backend=dict(total=len(testcases),failures=failed,skipped=skipped)
    modules=defaultdict(int)
    for case in testcases:modules[case.attrib.get('classname','')]+=1
    e2e={}
    for scope,expected in [('existing',6),('online',2)]:
        data=json.loads((OUTPUT/f'e2e-{scope}-results.json').read_text())
        record=json.loads((OUTPUT/f'e2e-{scope}-run.json').read_text())
        stats=data['stats']
        assert stats['expected']==expected and stats['unexpected']==stats['flaky']==stats['skipped']==0
        assert record['exit_code']==0 and record['earlier_screenshots_restored'] and record['temporary_config_removed']
        e2e[scope]=stats
    links=[]
    for name in ['README.md','QA_REPORT.md','docs/DEPLOYMENT_CHECKLIST.md']:
        path=ROOT/name
        if not path.exists():continue
        for link in re.findall(r'\]\(([^)]+)\)',path.read_text()):
            if link.startswith(('https:','http:','#','mailto:')):continue
            target=re.sub(r':\d+$','',link.split('#')[0]).strip('<>')
            destination=path.parent/target
            if destination==OUTPUT/'acceptance-audit.json':continue  # written by this audit
            if target and not destination.exists():links.append(dict(document=name,target=link))
    result=dict(audited_utc=datetime.now(timezone.utc).isoformat(),branch=branch,
        baseline_files=len(before),authorized_existing_changes=changed,unexpected_changes=unexpected,
        earlier_evidence_files_unchanged=len(immutable_evidence),
        model_source_and_original_data_hashes_valid=True,
        historical_document_hash_drift=historical_doc_drift,
        historical_manifests_modified=False,simulation_checkpoints_verified=len(grouped),
        independent_ci_rows_verified=len(summary),backend=backend,backend_modules=dict(modules),e2e=e2e,
        publication_files_scanned=len(files),forbidden_publication_paths=forbidden,
        sensitive_pattern_findings=findings,secret_scan_limit='Targeted regex publication scan, not exhaustive secret detection or penetration testing',
        merge_conflict_markers=conflicts,large_files=large,missing_ignore_rules=missing_ignores,
        git_diff_check_exit_code=diff.returncode,broken_document_links=links,
        staged_files=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=ROOT,text=True).splitlines(),
        production_requests=0,push_deploy_migration_performed=False)
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT/'acceptance-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({key:result[key] for key in ['branch','baseline_files','authorized_existing_changes',
        'earlier_evidence_files_unchanged','independent_ci_rows_verified','backend','forbidden_publication_paths',
        'sensitive_pattern_findings','missing_ignore_rules','broken_document_links']},ensure_ascii=False,indent=2))
    assert branch=='fix/full-project-qa-20261220'
    assert len(testcases)==151 and not failed and not skipped
    assert not (forbidden or findings or conflicts or missing_ignores or links or diff.returncode)


if __name__=='__main__':audit()
