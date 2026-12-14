import { expect, test } from '@playwright/test';
import { readdirSync } from 'node:fs';

const routes = readdirSync('dist', { recursive: true, encoding: 'utf8' })
  .filter((file) => file.endsWith('.html'))
  .map((file) => '/' + file.replaceAll('\\', '/').replace(/(^|\/)index\.html$/, '$1')
    .split('/').map(encodeURIComponent).join('/'))
  .sort();

const mailto = ['mailto:camdenstroh12@gmail.com', 'mailto:cstroh01@villanova.edu'];

// Requests (data: URLs aside) whose parsed origin is not the preview origin; unparseable ones count.
function outsideOrigin(urls: string[], origin: string): string[] {
  return urls.filter((u) => !u.startsWith('data:') && URL.parse(u)?.origin !== origin);
}

test('origin filter: another port or a lookalike host is outside the preview origin', () => {
  const origin = 'http://127.0.0.1:4321';
  const urls = [
    'http://127.0.0.1:4321/',
    'http://127.0.0.1:4321/_astro/index.css',
    'data:image/png;base64,AAAA',
    'http://127.0.0.1:43210/',
    'http://127.0.0.1:4321.evil.example/',
    'https://127.0.0.1:4321/',
  ];
  expect(outsideOrigin(urls, origin)).toEqual([
    'http://127.0.0.1:43210/',
    'http://127.0.0.1:4321.evil.example/',
    'https://127.0.0.1:4321/',
  ]);
});

test('the home page has one heading with the exact portfolio title', async ({ page }) => {
  await page.goto('/');
  const title = "Camden Stroh's Portfolio";
  await expect(page.locator('h1')).toHaveCount(1);
  await expect(page.locator('h1')).toHaveText(title);
  await expect(page).toHaveTitle(title);
  const lang = await page.locator('html').getAttribute('lang');
  expect(lang).toBeTruthy();
});

test('smoke: the build has pages to check', () => {
  expect(routes).toContain('/');
});

for (const route of routes) {
  test(`${route} has the approved footer links and no form, cookies, or phone links`, async ({ page, context }) => {
    expect((await page.goto(route))?.ok()).toBe(true);
    await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1);
    await expect(page.locator('form, a[href^="tel:" i]')).toHaveCount(0);
    expect(await context.cookies()).toHaveLength(0);
    const links = await page.locator('a[href^="mailto:" i]').evaluateAll(
      (anchors) => anchors.map((anchor) => anchor.getAttribute('href')).sort(),
    );
    expect(links).toEqual(mailto);
    for (const href of ['/resume.pdf', ...mailto, 'https://www.linkedin.com/in/camdenstroh', 'https://github.com/cstroh01']) {
      await expect(page.locator(`footer a[href="${href}"]`)).toBeVisible();
    }
  });

  test(`${route} only makes requests to the preview origin`, async ({ page, baseURL }) => {
    const origin = new URL(baseURL!).origin;
    const urls: string[] = [];
    page.on('request', (req) => urls.push(req.url()));
    expect((await page.goto(route))?.ok()).toBe(true);
    await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1);
    expect(urls.length).toBeGreaterThan(0);
    expect(outsideOrigin(urls, origin)).toEqual([]);
    const scripts = await page.locator('script[src]').evaluateAll(
      (elements) => elements.map((element) => (element as HTMLScriptElement).src),
    );
    expect(outsideOrigin(scripts, origin)).toEqual([]);
  });
}

test('missing URL: 404 status with the custom page and a link home', async ({ page }) => {
  const response = await page.goto('/__portfolio-missing-page__');
  expect(response?.status()).toBe(404);
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Page not found');
  await expect(page.locator('main a[href="/"]')).toBeVisible();
});
