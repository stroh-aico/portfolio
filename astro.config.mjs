import { defineConfig } from 'astro/config';

// Static output only (D161): no adapter, no server code.
export default defineConfig({
  site: 'https://camdenstroh.com',
  output: 'static',
});
