import { type Page, expect, test } from '@playwright/test';
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync } from 'node:fs';
import { parse, renderSync } from 'ultrahtml';
import { querySelectorAll } from 'ultrahtml/selector';

test('menu: every built page has four ordered links with working fragment targets', () => {
  const files = readdirSync('dist', { recursive: true, encoding: 'utf8' })
    .filter((file) => file.endsWith('.html'));
  expect(files).toContain('index.html');
  const pages = new Map(files.map((file) => [
    '/' + file.replaceAll('\\', '/').replace(/(^|\/)index\.html$/, '$1'),
    parse(readFileSync(`dist/${file}`, 'utf8')),
  ]));
  for (const [route, page] of pages) {
    const menus = querySelectorAll(page, 'nav');
    expect(menus, `one nav on ${route}`).toHaveLength(1);
    const links = querySelectorAll(menus[0], 'a');
    expect(links.map((a) => [a.children.map(renderSync).join('').trim(), a.attributes.href]), route)
      .toEqual([['Projects', '/#projects'], ['Software', '/#software'], ['Resume', '/resume.pdf'], ['Contact', '#contact']]);
    for (const link of links) {
      const target = new URL(link.attributes.href, new URL(route, 'https://portfolio.test'));
      if (target.hash) {
        expect(pages.has(target.pathname), target.href).toBe(true);
        expect(querySelectorAll(pages.get(target.pathname), target.hash), target.href).toHaveLength(1);
      }
    }
  }
});

// sha256 prefix of each page's whitespace-normalized body text, taken before the redesign (#13).
const textHashes: Record<string, string> = {
  '/': '29bf324f6e037cb9',
  '/projects/aquaponics/': 'a950fc12ab101b43',
  '/projects/combat-beetle-bot/': '772c8a189827f041',
  '/projects/iron-man-gauntlet/': 'da261d0eb2174ebb',
  '/projects/neopixel-lightsaber/': '0d79ac0e8c30c413',
};

type Rgb = [number, number, number];

function channels(color: string): Rgb {
  const m = color.match(/^rgba?\((\d+), (\d+), (\d+)\)$/);
  if (!m) throw new Error(`expected an opaque rgb() colour, got ${color}`);
  return [Number(m[1]), Number(m[2]), Number(m[3])];
}

function luminance([r, g, b]: Rgb): number {
  const [lr, lg, lb] = [r, g, b].map((c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * lr + 0.7152 * lg + 0.0722 * lb;
}

function contrast(a: Rgb, b: Rgb): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

test('contrast: the helper matches the WCAG reference ratios', () => {
  expect(contrast([0, 0, 0], [255, 255, 255])).toBeCloseTo(21, 5);
  expect(contrast([119, 119, 119], [255, 255, 255])).toBeCloseTo(4.48, 2);
});

async function colours(page: Page) {
  return page.evaluate(() => {
    const body = getComputedStyle(document.body);
    const link = getComputedStyle(document.querySelector('a')!);
    const muted = getComputedStyle(document.documentElement).getPropertyValue('--color-muted').trim();
    return { bg: getComputedStyle(document.documentElement).backgroundColor, text: body.color, link: link.color, muted };
  });
}

test('tokens: the theme defines colour, spacing and font custom properties', async ({ page }) => {
  await page.goto('/');
  const tokens = await page.evaluate(() => {
    const css = getComputedStyle(document.documentElement);
    return ['--color-bg', '--color-text', '--color-muted', '--color-link', '--color-accent',
      '--space-md', '--font-body', '--font-heading'].map((name) => css.getPropertyValue(name).trim());
  });
  expect(tokens.filter((value) => value === '')).toEqual([]);
});

test('typography: the headline is at least 2.5x body size and body text keeps a readable line height', async ({ page }) => {
  await page.goto('/');
  const sizes = await page.evaluate(() => ({
    h1: parseFloat(getComputedStyle(document.querySelector('h1')!).fontSize),
    body: parseFloat(getComputedStyle(document.body).fontSize),
    line: parseFloat(getComputedStyle(document.body).lineHeight),
  }));
  expect(sizes.h1).toBeGreaterThanOrEqual(sizes.body * 2.5);
  expect(sizes.line / sizes.body).toBeGreaterThanOrEqual(1.5);
});

for (const scheme of ['light', 'dark'] as const) {
  test(`${scheme} mode: text, links and muted text meet WCAG AA on the background`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.goto('/');
    const c = await colours(page);
    expect(contrast(channels(c.text), channels(c.bg))).toBeGreaterThanOrEqual(4.5);
    expect(contrast(channels(c.link), channels(c.bg))).toBeGreaterThanOrEqual(4.5);
    expect(c.muted).toMatch(/^#[0-9a-f]{6}$/i);
    const hex = c.muted.slice(1).match(/../g)!.map((h) => parseInt(h, 16)) as Rgb;
    expect(contrast(hex, channels(c.bg))).toBeGreaterThanOrEqual(4.5);
  });
}

test('stylesheet uses a single colour scheme', () => {
  const css = readFileSync('src/styles/global.css', 'utf8');
  expect(css).not.toContain('prefers-color-scheme');
});

test('both browser preferences use the same dark blue background', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/');
  const light = channels((await colours(page)).bg);
  await page.emulateMedia({ colorScheme: 'dark' });
  const dark = channels((await colours(page)).bg);
  expect(dark).toEqual(light);
  expect(dark[2]).toBeGreaterThan(Math.max(dark[0], dark[1]));
  expect(luminance(dark)).toBeLessThan(0.1);
});

test('wide screens use at least 1400px while project paragraphs fit within 80ch', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  for (const route of Object.keys(textHashes)) {
    await page.goto(route);
    const width = await page.locator('main').evaluate((main) => {
      const style = getComputedStyle(main);
      return main.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    });
    expect(width, route).toBeGreaterThanOrEqual(1400);
    if (route === '/') continue;
    const paragraphs = page.locator('main p');
    expect(await paragraphs.count()).toBeGreaterThan(0);
    for (const paragraph of await paragraphs.all()) {
      const fits = await paragraph.evaluate((p) => {
        const probe = document.createElement('span');
        probe.style.cssText = 'position:absolute;width:80ch';
        p.append(probe);
        const limit = probe.getBoundingClientRect().width;
        probe.remove();
        return p.getBoundingClientRect().width <= limit;
      });
      expect(fits, route).toBe(true);
    }
  }
});

test('layout: no horizontal scrolling at a phone width, and links stay visible', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  for (const route of Object.keys(textHashes)) {
    await page.goto(route);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, route).toBeLessThanOrEqual(0);
    await expect(page.locator('footer a').first()).toBeVisible();
  }
});

test('fonts: a missing web font falls back to a system stack with no third-party request', async ({ page }) => {
  await page.goto('/');
  const stack = await page.evaluate(() => getComputedStyle(document.body).fontFamily);
  expect(stack).toMatch(/system-ui|sans-serif|serif/);
  const sheets = await page.evaluate(() => [...document.styleSheets].flatMap((s) => [...s.cssRules]
    .filter((r) => r instanceof CSSFontFaceRule).map((r) => r.cssText)));
  for (const rule of sheets) expect(rule).not.toMatch(/https?:\/\//);
});

for (const [route, hash] of Object.entries(textHashes)) {
  test(`page text is unchanged: ${route}`, async ({ page }) => {
    await page.goto(route);
    const text = await page.evaluate(() => (document.body.textContent ?? '').replace(/\s+/g, ' ').trim());
    expect(createHash('sha256').update(text).digest('hex').slice(0, 16)).toBe(hash);
  });
}
