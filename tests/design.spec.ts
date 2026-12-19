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
    const pageUrl = new URL(route, 'https://portfolio.test');
    for (const link of links) {
      const target = new URL(link.attributes.href, pageUrl);
      if (target.hash) {
        expect(pages.has(target.pathname), target.href).toBe(true);
        expect(querySelectorAll(pages.get(target.pathname), target.hash), target.href).toHaveLength(1);
      }
    }
  }
});

// sha256 prefix of each page's whitespace-normalized body text, including the shared menu.
const textHashes: Record<string, string> = {
  '/': 'c2d99968a3ff1db7',
  '/projects/quant-ml-bot/': '2eab6499c61e4483',
  '/projects/aquaponics/': '37a144a07c8da25e',
  '/projects/combat-beetle-bot/': 'b362795c8bac525f',
  '/projects/iron-man-gauntlet/': '838d1ac8a9b6013d',
  '/projects/neopixel-lightsaber/': '5c0b357e5a0b0b54',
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

test('hero has a viewport fallback and clips its photo layers', () => {
  const source = readFileSync('src/pages/index.astro', 'utf8');
  const hero = source.match(/\.hero\s*\{([^}]+)\}/)![1];
  expect.soft(hero).toMatch(/min-height:[^;]*100vh[^;]*;[\s\S]*min-height:[^;]*100svh/);
  expect(hero).toMatch(/overflow:\s*(hidden|clip);/);
});

for (const [width, height] of [[360, 740], [375, 667], [390, 844], [430, 932], [844, 390]]) {
  for (const scenario of ['loaded', 'pending images', 'wrapped nav']) {
    test(`phone hero: ${width}x${height} ${scenario}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      const delayed = scenario === 'pending images';
      const gate = Promise.withResolvers<void>();
      if (delayed) {
        await page.route('**/_astro/*.jpeg', async (route) => {
          await gate.promise;
          await route.continue();
        });
      }
      if (scenario === 'wrapped nav') {
        // Force two rows even in landscape, before the first layout.
        await page.route('/', async (route) => {
          const response = await route.fetch();
          const style = '<style>nav a { font-size: 200%; flex-basis: 40% }</style>';
          await route.fulfill({ response, body: (await response.text()).replace('</head>', style + '</head>') });
        });
      }
      try {
        await page.goto('/', { waitUntil: delayed ? 'domcontentloaded' : 'load' });
        const layout = await page.evaluate(() => {
          const hero = document.querySelector('.hero')!;
          const card = document.querySelector('.cards article')!;
          const bottom = hero.getBoundingClientRect().bottom;
          const top = card.getBoundingClientRect().top;
          const children = Array.from(hero.querySelectorAll('*'), el => el.getBoundingClientRect().bottom);
          const pending = Array.from(hero.querySelectorAll('img')).filter(img => !img.complete).length;
          const rows = new Set(Array.from(document.querySelectorAll('nav a'), a => a.getBoundingClientRect().top));
          card.scrollIntoView({ block: 'center', behavior: 'instant' });
          const box = card.getBoundingClientRect();
          const hit = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
          return { bottom, top, children, pending, rows: rows.size, tappable: card.contains(hit) };
        });
        expect(layout.pending).toBe(delayed ? 4 : 0);
        if (scenario === 'wrapped nav') expect(layout.rows).toBe(2);
        expect(layout.bottom).toBeGreaterThanOrEqual(height);
        expect(layout.top).toBeGreaterThanOrEqual(layout.bottom);
        expect(Math.max(...layout.children)).toBeLessThanOrEqual(layout.bottom);
        expect(layout.tappable).toBe(true);
      } finally {
        gate.resolve();
      }
    });
  }
}

test('hero fills the first screen with a two by two photo grid', async ({ page }) => {
  for (const viewport of [{ width: 1920, height: 1080 }, { width: 360, height: 740 }]) {
    const { width, height } = viewport;
    await test.step(`${width}x${height}`, async () => {
      await page.setViewportSize(viewport);
      await page.goto('/');

      const hero = page.locator('section[data-testid="hero"]');
      await expect(hero.locator('img')).toHaveCount(4);
      await expect(hero.locator('h1')).toBeVisible();
      await page.evaluate(() => window.scrollTo({ top: 0, left: 0, behavior: 'instant' }));

      const { heroBox, headingBox, photoBoxes, scrollY } = await hero.evaluate((section) => {
        const box = (element: Element) => {
          const { left, right, top, bottom, width, height } = element.getBoundingClientRect();
          return { left, right, top, bottom, width, height };
        };
        return {
          heroBox: box(section),
          headingBox: box(section.querySelector('h1')!),
          photoBoxes: Array.from(section.querySelectorAll('img'), box),
          scrollY: window.scrollY,
        };
      });
      expect(scrollY).toBe(0);
      expect(heroBox.bottom).toBeGreaterThanOrEqual(height);
      expect(headingBox.left).toBeGreaterThanOrEqual(heroBox.left);
      expect(headingBox.right).toBeLessThanOrEqual(heroBox.right);
      expect(headingBox.top).toBeGreaterThanOrEqual(heroBox.top);
      expect(headingBox.bottom).toBeLessThanOrEqual(heroBox.bottom);

      const tolerance = 1;
      const halfWidth = width / 2;
      photoBoxes.sort((a, b) => a.top - b.top);
      const topRow = photoBoxes.slice(0, 2);
      const bottomRow = photoBoxes.slice(2);
      expect(bottomRow[0].top - topRow[1].top).toBeGreaterThan(tolerance);
      for (const row of [topRow, bottomRow]) {
        const [left, right] = row.sort((a, b) => a.left - b.left);
        expect(Math.abs(left.top - right.top)).toBeLessThanOrEqual(tolerance);
        expect(Math.abs(left.left)).toBeLessThanOrEqual(tolerance);
        expect(Math.abs(right.left - halfWidth)).toBeLessThanOrEqual(tolerance);
        expect(Math.abs(right.right - width)).toBeLessThanOrEqual(tolerance);
        for (const photo of row) {
          expect(Math.abs(photo.width - halfWidth)).toBeLessThanOrEqual(tolerance);
          expect(photo.height).toBeGreaterThan(0);
        }
      }
    });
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

const cardCases = [
  ['combat-beetle-bot', 'A sub-3-pound combat robot my team of 3 built, which set the class speed-and-agility record.', 'assembled-wedge.jpg'],
  ['aquaponics', 'Basil growing above a fish tank, watched over by sensors, lights and a website I built.', 'system-day.jpg'],
  ['iron-man-gauntlet', 'A wearable red and gold gauntlet with lights that react to motion and darkness.', 'worn-lit.jpg'],
  ['neopixel-lightsaber', 'My first engineering project: a custom lightsaber with 288 LEDs that I designed, built and programmed solo.', 'night-blue.jpg'],
  ['quant-ml-bot', 'A trading research system built to catch backtest mistakes before they touch money.', ''],
];

function approvedField(slug: string, key: string) {
  const source = readFileSync('content/approved-content.md', 'utf8');
  const section = source.split(new RegExp('^#{2,3} ' + slug + '\\s*$', 'm'))[1].split(/^##? /m)[0];
  const match = section.match(new RegExp('^' + key + ': (.+)$', 'm'));
  if (!match) throw new Error('Missing approved ' + key + ' for ' + slug);
  return match[1].trim();
}

test('home project cards show approved summaries and engineering photos', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto('/');
  const cards = page.locator('main article');
  await expect(cards).toHaveCount(5);
  let bottom = 0;
  for (const [index, [slug, summary, photo]] of cardCases.entries()) {
    const card = cards.nth(index);
    const link = card.getByRole('link', { name: approvedField(slug, 'title'), exact: true });
    await expect(link).toHaveAttribute('href', '/projects/' + slug + '/');
    await expect(card.locator('p')).toHaveText(summary);
    const image = card.getByRole('img');
    await expect(card.locator('img')).toHaveCount(photo ? 1 : 0);
    if (photo) {
      await expect(image).toHaveAttribute('src', '/images/' + slug + '/' + photo);
      await expect(image).toHaveAccessibleName(/.+/);
    } else {
      await expect(page.locator('#software article')).toContainText(summary);
    }
    const box = await card.boundingBox();
    expect(box!.y).toBeGreaterThanOrEqual(bottom);
    bottom = box!.y + box!.height;
  }
});

test('Quant has an approved project page and no home page problem text', async ({ page }) => {
  const slug = 'quant-ml-bot';
  const response = await page.goto('/projects/' + slug + '/');
  expect(response?.status()).toBe(200);
  const main = page.getByRole('main');
  for (const field of ['problem', 'role', 'tools', 'result']) {
    await expect(main.getByText(approvedField(slug, field), { exact: true })).toBeVisible();
  }
  await expect(main.locator('a[href="https://github.com/cstroh01/Quant-ML-Bot"]')).toBeVisible();
  await expect(main.locator('img, video')).toHaveCount(0);
  await page.goto('/');
  await expect(main).not.toContainText(approvedField(slug, 'problem'));
});
