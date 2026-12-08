import { defineConfig } from 'astro/config';

// Live on the custom domain via GitHub Pages (public/CNAME).
export default defineConfig({
  site: 'https://selektcollection.com',
  base: '/',
  redirects: {
    '/weeks/': '/newsletters/',
    '/labels/beau-2/': '/labels/beau/',
    '/artists/keinemusik-2/': '/artists/keinemusik/',
    '/artists/le-yora-2/': '/artists/le-yora/',
    '/artists/teletech-2/': '/artists/teletech/',
    '/artists/dimo-bg-2/': '/artists/dimo-bg/',
    '/artists/sosa-uk-2/': '/artists/sosa-uk/',
    '/artists/sagan/': '/artists/bedouin/'
  },
  trailingSlash: 'ignore',
});
