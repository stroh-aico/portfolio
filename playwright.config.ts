import { defineConfig } from '@playwright/test';

const port = 4321;
const origin = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: 'tests',
  reporter: 'list',
  use: { baseURL: origin },
  webServer: {
    command: `npx astro preview --host 127.0.0.1 --port ${port}`,
    url: origin,
    reuseExistingServer: false,
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
});
