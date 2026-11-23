import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: 'http://127.0.0.1:17922',
    video: { mode: 'on', size: { width: 1280, height: 720 } },
    viewport: { width: 1280, height: 720 },
    launchOptions: { slowMo: 500 },
  },
  webServer: {
    command: '.venv/bin/python -m yoraito_reporting.cli serve --host 127.0.0.1 --port 17922',
    url: 'http://127.0.0.1:17922/api/health',
    reuseExistingServer: true,
    timeout: 30000,
    cwd: '..',
    env: { PYTHONPATH: 'src' },
  },
});