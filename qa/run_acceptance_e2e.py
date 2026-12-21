"""Run unchanged browser suites without overwriting earlier QA evidence.

Creates and removes one temporary Playwright config in FE. Application servers
are the original loopback-only, disposable-SQLite test servers. No deploy/API
requests to production are involved.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'qa/evidence/final-acceptance'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(scope, output=OUTPUT):
    output = Path(output).resolve()
    if not output.is_relative_to(ROOT/'qa/evidence'):
        raise ValueError('Use an output directory under qa/evidence')
    output.mkdir(parents=True, exist_ok=True)
    original = 'playwright.online.config' if scope == 'online' else 'playwright.config'
    result_file = output/f'e2e-{scope}-results.json'
    artifact_dir = output/f'e2e-{scope}-artifacts'
    if result_file.exists():
        raise RuntimeError('Evidence exists; archive the run before repeating this scope')
    images = [ROOT/'qa/evidence'/f'{device}{suffix}.png'
              for device in ['desktop','mobile'] for suffix in ['','-admin']]
    before = {str(path.relative_to(ROOT)):digest(path) for path in images if path.exists()}
    start = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix='foodorder-e2e-evidence-') as backup:
        for index,path in enumerate(images):
            if path.exists():shutil.copy2(path,Path(backup)/str(index))
        descriptor, name = tempfile.mkstemp(prefix='.acceptance-',suffix='.config.ts',dir=ROOT/'FE')
        config = Path(name)
        os.close(descriptor)
        config.write_text("import { defineConfig } from '@playwright/test';\n"
            f"import original from './{original}';\n"
            "export default defineConfig({ ...original,\n"
            f"  outputDir: {json.dumps(str(artifact_dir))},\n"
            "  reporter: [['list'], ['json', { outputFile: " + json.dumps(str(result_file)) + " }]],\n"
            "});\n")
        command = [str(ROOT/'FE/node_modules/.bin/playwright'),'test','--config',str(config)]
        # NEXT_PUBLIC_API_URL was explicitly set for the acceptance build too.
        environment = dict(os.environ, NEXT_PUBLIC_API_URL='http://127.0.0.1:8001')
        code = None
        try:
            code = subprocess.call(command,cwd=ROOT/'FE',env=environment)
        finally:
            screenshots = output/'screenshots';screenshots.mkdir(exist_ok=True)
            for index,path in enumerate(images):
                if path.exists() and (not str(path.relative_to(ROOT)) in before or
                                      digest(path) != before[str(path.relative_to(ROOT))]):
                    shutil.copy2(path,screenshots/f'{scope}-{path.name}')
                saved = Path(backup)/str(index)
                if saved.exists():shutil.copy2(saved,path)
                elif path.exists():path.unlink()
            config.unlink(missing_ok=True)
            restored = all(path.exists() and digest(path)==expected
                for name,expected in before.items() for path in [ROOT/name])
            record = dict(scope=scope,started_utc=start,
                finished_utc=datetime.now(timezone.utc).isoformat(),
                exit_code=code,temporary_config_removed=not config.exists(),
                earlier_screenshots_restored=restored,
                results=str(result_file.relative_to(ROOT)),
                production_requests=0,database='original disposable SQLite browser harness')
            (output/f'e2e-{scope}-run.json').write_text(json.dumps(record,indent=2)+'\n')
            if not restored:raise RuntimeError('Earlier screenshots were not restored')
    return code


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('scope',choices=['existing','online'])
    parser.add_argument('--output',type=Path,default=OUTPUT)
    args=parser.parse_args()
    raise SystemExit(run(args.scope,args.output))
