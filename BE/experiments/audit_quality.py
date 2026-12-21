"""Post-run provenance/metadata audit. Does not alter scores or selection."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path

from linucb_quality import ROOT, fingerprint, dump_json, dump_csv
import run_quality


def audit(folder):
    folder=Path(folder)
    run_quality.check(folder)
    protected=json.loads((folder/'protected-files-before.json').read_text())
    changed=[name for name,value in protected.items() if fingerprint(ROOT/name)!=value]
    if changed:raise RuntimeError('Existing protected files changed: '+str(changed))
    keys={}
    for name in ['train','test']:
        with (ROOT/'BE/data'/f'ratings_{name}.csv').open(encoding='utf-8-sig') as stream:
            keys[name]={(row['user_id'],row['dish_id']) for row in csv.DictReader(stream)}
    intersections=[]
    for current in ['train','validation','test']:
        rows=run_quality.load_split(folder/f'{current}.csv')
        for old,pairs in keys.items():
            intersections.append(dict(original_role=old,new_temporal_role=current,
                rows=sum((row['user_id'],row['dish_id']) in pairs for row in rows)))
    dump_csv(folder/'legacy-split-overlap.csv',intersections)
    # Correct a metadata label, not any metric. The new split pools ratings_all;
    # old holdout rows can legitimately become earlier FIT/validation records.
    path=folder/'data-diagnostics.json'
    before=fingerprint(path)
    diagnostics=json.loads(path.read_text())
    old=diagnostics.pop('original_test_used_for_tuning',None)
    diagnostics.update(new_temporal_test_used_for_tuning=False,
        original_split_roles_reassigned=True,
        original_holdout_rows_in_new_fit=sum(row['rows'] for row in intersections
            if row['original_role']=='test' and row['new_temporal_role'] in ['train','validation']))
    dump_json(path,diagnostics)
    protected_artifacts=['protocol.json','selection.json','test-summary.json','test-metrics.csv',
                         'validation-search.csv','user-metrics.csv','rankings.csv']
    report=dict(audited_utc=datetime.now(timezone.utc).isoformat(),
        protected_existing_files=len(protected),changed_protected_files=changed,
        original_split_overlap=intersections,
        metadata_correction=dict(file='data-diagnostics.json',
            removed_key='original_test_used_for_tuning',old_value=old,
            replacement='new_temporal_test_used_for_tuning=False; original_split_roles_reassigned=True',
            reason='The earlier key was ambiguous: old split rows were pooled and reassigned chronologically. Only the NEW temporal test was excluded from tuning.',
            before_sha256=before,after_sha256=fingerprint(path),
            model_scores_selection_and_test_metrics_unchanged=True),
        frozen_result_hashes={name:fingerprint(folder/name) for name in protected_artifacts})
    dump_json(folder/'scope-and-provenance-audit.json',report)
    print(json.dumps(dict(protected_files=len(protected),changed=changed,legacy_overlap=intersections),indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT/'qa/evidence/linucb-quality')
    audit(parser.parse_args().output)
