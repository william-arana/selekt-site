import { defineConfig } from 'astro/config';

// GitHub Pages project site for now. When the domain is live:
// set site to the domain, base to '/', and add public/CNAME.
export default defineConfig({
  site: 'https://william-arana.github.io',
  base: '/selekt-site',
  trailingSlash: 'ignore',
});
