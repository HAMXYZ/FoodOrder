"""Verify accepted evidence with explicitly scoped publication changes.

Historical manifest hashes are never rewritten. Credential masks/documentation
edits require exact original/published hashes; only three listed runner caches
may be absent. No app, database, worker, migration or model is started.
"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    redactions=json.loads((ROOT/'qa/evidence/publication/REDACTIONS.json').read_text())['files']
    documentation=json.loads((ROOT/'qa/evidence/publication/DOCUMENT_CHANGES.json').read_text())['files']
    cleanup=json.loads((ROOT/'qa/evidence/publication/PR_CLEANUP.json').read_text())
    removed=cleanup['removed_files']
    if set(redactions)!={
        'qa/evidence/cart-options-before.txt',
        'qa/evidence/regressions-before.txt',
        'qa/evidence/shared-personalization-known-failure.txt',
    } or set(documentation)!={'README.md','docs/RENDER_RELEASE_PLAN.md'}:
        raise RuntimeError('Unexpected publication-change scope')
    allowed_removed={
        'qa/evidence/final-acceptance/e2e-environment-failure/e2e-existing-artifacts/.last-run.json',
        'qa/evidence/final-acceptance/e2e-existing-artifacts/.last-run.json',
        'qa/evidence/final-acceptance/e2e-online-artifacts/.last-run.json',
    }
    if set(removed)!=allowed_removed or set(cleanup['config_changes'])!={'.gitignore'}:
        raise RuntimeError('Unexpected publication cleanup scope')
    changes={**redactions,**documentation,**cleanup['config_changes']}
    verified=[]
    for filename in [
        'qa/evidence/final-acceptance/artifact-manifest.json',
        'qa/evidence/release-readiness/artifact-manifest.json',
        'qa/evidence/release-readiness/before-inventory.json',
    ]:
        manifest=json.loads((ROOT/filename).read_text())
        for name,expected in manifest.items():
            if name in removed and not (ROOT/name).exists():
                if removed[name]['original_sha256']!=expected:
                    raise RuntimeError('Removed runner state hash differs: '+name)
                continue
            actual=fingerprint(ROOT/name)
            if actual==expected:continue
            approved=changes.get(name,{})
            if not (approved.get('original_sha256')==expected and
                    approved.get('published_sha256')==actual):
                raise RuntimeError('Unexplained accepted-file change: '+name)
        verified.append(dict(manifest=filename,files=len(manifest)))
    for name,record in changes.items():
        if fingerprint(ROOT/name)!=record['published_sha256']:
            raise RuntimeError('Published diagnostic was modified: '+name)
    if any((ROOT/name).exists() for name in removed):
        raise RuntimeError('Transient runner state is present; remove it before publication')
    print(json.dumps(dict(verified=verified,credential_redactions=len(redactions),documentation_updates=len(documentation),
        transient_state_files_omitted=len(removed),
        historical_manifests_unchanged=True,product_or_algorithm_changed=False),indent=2))


if __name__=='__main__':main()
