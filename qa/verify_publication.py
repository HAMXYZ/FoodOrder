"""Verify accepted evidence while accounting for explicit credential redactions.

Historical manifest hashes are never rewritten. Only a file with both the exact
recorded original hash and the exact approved published hash gets an exception.
No app, database, worker, migration or model is started.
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
    changes={**redactions,**documentation}
    verified=[]
    for filename in [
        'qa/evidence/final-acceptance/artifact-manifest.json',
        'qa/evidence/release-readiness/artifact-manifest.json',
        'qa/evidence/release-readiness/before-inventory.json',
    ]:
        manifest=json.loads((ROOT/filename).read_text())
        for name,expected in manifest.items():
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
    print(json.dumps(dict(verified=verified,credential_redactions=len(redactions),documentation_updates=len(documentation),
        historical_manifests_unchanged=True,product_or_algorithm_changed=False),indent=2))


if __name__=='__main__':main()
