import { AxeBuilder } from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';

const fixture = readFileSync('tests/fixtures/bad-image-no-alt.html', 'utf8');

test('axe: the planted image with no alt text is clean', async ({ page }) => {
  await page.setContent(fixture);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map((v) => v.id)).toEqual([]);
});
