import { expect, test } from '@playwright/test';

// Requests that leave the preview origin, compared as parsed origins (scheme, host and port);
// an unparseable URL counts as outside. data: URLs never hit the network.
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

test('home page: one h1, lang attribute, placeholder headline', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('h1')).toHaveCount(1);
  await expect(page.locator('h1')).toHaveText('Camden Stroh, mechanical engineering');
  const lang = await page.locator('html').getAttribute('lang');
  expect(lang).toBeTruthy();
});

test('home page: no form, no cookies, no mailto or tel links', async ({ page, context }) => {
  await page.goto('/');
  await expect(page.locator('h1')).toHaveCount(1);
  await expect(page.locator('form')).toHaveCount(0);
  expect(await context.cookies()).toHaveLength(0);
  await expect(page.locator('a[href^="mailto:"], a[href^="tel:"]')).toHaveCount(0);
});

test('home page: every request goes to the preview origin', async ({ page, baseURL }) => {
  const origin = new URL(baseURL as string).origin;
  const urls: string[] = [];
  page.on('request', (req) => urls.push(req.url()));
  await page.goto('/');
  await expect(page.locator('h1')).toHaveCount(1);
  expect(urls.length).toBeGreaterThan(0);
  expect(outsideOrigin(urls, origin)).toEqual([]);
});
