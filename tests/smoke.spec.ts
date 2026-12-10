import { expect, test } from '@playwright/test';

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
  const outside = urls.filter((u) => !u.startsWith(origin) && !u.startsWith('data:'));
  expect(outside).toEqual([]);
});
