import { AxeBuilder } from '@axe-core/playwright';
import { type Page, expect, test } from '@playwright/test';
import { readFileSync, readdirSync } from 'node:fs';

const fixture = readFileSync('tests/fixtures/bad-image-no-alt.html', 'utf8');

// URL path of a built HTML file: index.html is its folder, other files keep their name.
function routeOf(file: string): string {
  return '/' + file.replaceAll('\\', '/').replace(/(^|\/)index\.html$/, '$1');
}

const pages = (readdirSync('dist', { recursive: true, encoding: 'utf8' }) as string[])
  .filter((file) => file.endsWith('.html'))
  .map(routeOf)
  .sort();

async function violationIds(page: Page): Promise<string[]> {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations.map((v) => v.id);
}

test('axe: the build has pages to check', () => {
  expect(pages).toContain('/');
});

test('routeOf: only a whole index.html segment is the folder', () => {
  expect(['index.html', 'about/index.html', 'search-index.html', 'a\\index.html'].map(routeOf)).toEqual([
    '/',
    '/about/',
    '/search-index.html',
    '/a/',
  ]);
});

for (const path of pages) {
  test(`axe: ${path} has no violations`, async ({ page }) => {
    await page.goto(path);
    expect(await violationIds(page)).toEqual([]);
  });
}

test('axe: the planted image with no alt text is caught', async ({ page }) => {
  await page.setContent(fixture);
  expect(await violationIds(page)).toEqual(['image-alt']);
});
