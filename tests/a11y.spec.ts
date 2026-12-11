import { AxeBuilder } from '@axe-core/playwright';
import { type Page, expect, test } from '@playwright/test';
import { mkdtempSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { basename, join, relative } from 'node:path';

const fixture = readFileSync('tests/fixtures/bad-image-no-alt.html', 'utf8');

// URL path of a built HTML file: index.html is its folder, other files keep their name.
function routeOf(file: string): string {
  const normalized = file.replaceAll('\\', '/').replace(/(^|\/)index\.html$/, '$1');
  const segments = normalized.split('/');
  return '/' + segments.map((segment) => encodeURIComponent(segment)).join('/');
}

const pages = (readdirSync('dist', { recursive: true, encoding: 'utf8' }) as string[])
  .filter((file) => file.endsWith('.html'))
  .map((file) => ({ file, path: routeOf(file) }))
  .sort((a, b) => a.path.localeCompare(b.path));

async function gotoBuiltPage(page: Page, file: string, path: string) {
  // Astro preview's static server uses decodeURI, which leaves escaped delimiters such as %23.
  if (path.includes('%') && decodeURI(path) !== decodeURIComponent(path)) {
    await page.route((url) => url.pathname === path, (route) =>
      route.fulfill({ path: join('dist', file), contentType: 'text/html; charset=utf-8' }),
    );
  }
  await page.goto(path);
}

async function violationIds(page: Page): Promise<string[]> {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations.map((v) => v.id);
}

test('axe: the build has pages to check', () => {
  expect(pages.map(({ path }) => path)).toContain('/');
});

test('routeOf: only a whole index.html segment is the folder', () => {
  expect(['index.html', 'about/index.html', 'search-index.html', 'a\\index.html'].map(routeOf)).toEqual([
    '/',
    '/about/',
    '/search-index.html',
    '/a/',
  ]);
});

test('axe: a built filename containing a hash and percent reaches the intended page', async ({ page }) => {
  const dir = mkdtempSync(join('dist', 'axe-fixture-'));
  const file = join(dir, 'hash#percent%.html');
  const heading = 'Literal URL delimiter fixture';
  try {
    writeFileSync(file, `<!doctype html><html lang="en"><head><title>${heading}</title></head>
      <body><main><h1>${heading}</h1></main></body></html>`);
    const builtFile = relative('dist', file);
    await gotoBuiltPage(page, builtFile, routeOf(builtFile));
    expect(new URL(page.url()).pathname).toBe(`/${basename(dir)}/hash%23percent%25.html`);
    await expect(page.getByRole('heading', { name: heading })).toBeVisible();
    expect(await violationIds(page)).toEqual([]);
  } finally {
    unlinkSync(file);
    rmdirSync(dir);
  }
});

for (const { file, path } of pages) {
  test(`axe: ${path} has no violations`, async ({ page }) => {
    await gotoBuiltPage(page, file, path);
    expect(await violationIds(page)).toEqual([]);
  });
}

test('axe: the planted image with no alt text is caught', async ({ page }) => {
  await page.setContent(fixture);
  expect(await violationIds(page)).toEqual(['image-alt']);
});
