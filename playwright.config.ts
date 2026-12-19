import { defineConfig } from '@playwright/test';

const port = 4321;
const origin = `http://127.0.0.1:${port}`;

const webkit = { name: 'webkit', use: { browserName: 'webkit' } } as const;

export default defineConfig({
  testDir: 'tests',
  reporter: 'list',
  use: { baseURL: origin },
  webServer: {
    command: `npx astro preview --host 127.0.0.1 --port ${port}`,
    url: origin,
  },
  projects: [
    { name: 'chromium', use: { browserName: 'chromium' } },
    ...(process.env.PLAYWRIGHT_WEBKIT === '1' ? [webkit] : []),
  ],
});
