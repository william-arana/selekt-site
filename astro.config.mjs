import { defineConfig } from 'astro/config';

// Live on the custom domain via GitHub Pages (public/CNAME).
export default defineConfig({
  site: 'https://selektcollection.com',
  base: '/',
  trailingSlash: 'ignore',
});
