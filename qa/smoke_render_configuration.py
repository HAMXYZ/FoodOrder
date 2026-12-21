"""Check the proposed BE root/entrypoint/PORT/CORS locally on a temporary DB."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'qa/evidence/final-acceptance'


def main():
    OUTPUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='foodorder-render-smoke-') as folder:
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
        origin='https://foodorder-frontend-q7hn.onrender.com'
        environment=dict(os.environ, DATABASE_URL='sqlite+aiosqlite:///'+str(Path(folder)/'smoke.db'),
            SEED_MENU='1', DEMO_RATINGS='0', FOODORDER_ONLINE_LEARNING='0',
            AI_PROVIDER='', AI_MODEL='', CORS_ORIGINS=origin, PORT=str(port))
        # The proposed Render start command, with loopback instead of an exposed bind.
        command=[sys.executable,'-m','uvicorn','foodorder.api.main:app','--app-dir','src',
                 '--host','127.0.0.1','--port',environment['PORT'],'--workers','1']
        base=f'http://127.0.0.1:{port}'
        with (OUTPUT/'render-start-local.txt').open('w') as log:
            process=subprocess.Popen(command,cwd=ROOT/'BE',env=environment,stdout=log,stderr=subprocess.STDOUT)
            try:
                last=None
                for _ in range(40):
                    if process.poll() is not None:raise RuntimeError('Backend exited before health')
                    try:
                        with urlopen(base+'/api/health',timeout=1) as response:
                            health=json.load(response)
                        break
                    except OSError as error:
                        last=error;time.sleep(.15)
                else:raise RuntimeError('Local health did not become ready') from last
                with urlopen(base+'/api/dishes',timeout=5) as response:dishes=json.load(response)
                assert health['status']=='ok' and len(dishes)==34
                headers={'Origin':origin,'Access-Control-Request-Method':'POST',
                         'Access-Control-Request-Headers':'authorization,content-type'}
                with urlopen(Request(base+'/api/cart/items',headers=headers,method='OPTIONS'),timeout=5) as response:
                    assert response.headers['Access-Control-Allow-Origin']==origin
                    cors_status=response.status
                (OUTPUT/'render-config-local-smoke.json').write_text(json.dumps(dict(
                    local_only=True,production_requests=0,root_directory='BE',
                    entrypoint='foodorder.api.main:app',app_dir='src',port_from_environment=True,
                    health=health,catalog_items=len(dishes),cors_preflight_status=cors_status,
                    cors_origin_matched=True,database='disposable SQLite, deleted after test',
                    deployed_render_settings_verified=False),indent=2)+'\n')
                print('Local BE root/start/PORT, health DB query, 34 catalog items and HTTPS-origin CORS: verified')
            finally:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()


if __name__=='__main__':main()
