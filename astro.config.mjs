import { defineConfig } from 'astro/config';

// Live on the custom domain via GitHub Pages (public/CNAME).
export default defineConfig({
  site: 'https://selektcollection.com',
  base: '/',
  redirects: {
    '/weeks/': '/newsletters/',
    // Weeks are Monday to Sunday now; the old mid-week issues point to their week.
    '/weeks/2026-12-04/': '/weeks/2026-11-30/',
    '/weeks/2026-12-08/': '/weeks/2026-12-07/',
    '/labels/beau-2/': '/labels/beau/',
    '/artists/keinemusik-2/': '/artists/keinemusik/',
    '/artists/le-yora-2/': '/artists/le-yora/',
    '/artists/teletech-2/': '/artists/teletech/',
    '/artists/dimo-bg-2/': '/artists/dimo-bg/',
    '/artists/sosa-uk-2/': '/artists/sosa-uk/',
    '/artists/sagan/': '/artists/bedouin/',
    '/artists/charles-d/': '/artists/charles-d-usa/',
    // Cam Stockman and Trainer Red added to this bill. Keeps the old show link working.
    '/shows/2026-12-18-tommy-phillips/': '/shows/2026-12-18-tommy-phillips-cam-stockman-trainer-red/',
    // Boston 168 dropped off this bill (visa), Sleepy Cat added. Keeps the old show link working.
    '/shows/2026-12-19-999999999-annika-wolfe-boston-168-live-kaiser/': '/shows/2026-12-19-999999999-annika-wolfe-kaiser-sleepy-cat-live/'
  },
  trailingSlash: 'ignore',
});
