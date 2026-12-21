import { defineConfig } from '@playwright/test';
import config from './playwright.config';

export default defineConfig({
  ...config,
  testDir: './tests/online',
  reporter: [['list'], ['json', { outputFile: '../qa/evidence/online-v2/e2e-online-results.json' }]],
  webServer: [
    { command: '../BE/.venv/bin/python ../qa/serve_test_backend.py',
      env: { FOODORDER_E2E_ONLINE: '1' },
      url: 'http://127.0.0.1:8001/api/health', reuseExistingServer: false, timeout: 60000 },
    { command: 'npm run start -- --hostname 127.0.0.1 --port 3001',
      url: 'http://127.0.0.1:3001', reuseExistingServer: false, timeout: 60000 },
  ],
});
