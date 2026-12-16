// Is a SoundCloud profile still there? Asked once per profile at build time (the site rebuilds every morning).
// Only a clear "not found" hides it; a timeout or any other hiccup leaves it up.
export const scClean = (url: string) => url.replace(/^http:/, 'https:').replace(/\/\/(www|m)\.soundcloud\.com/, '//soundcloud.com').replace(/\/$/, '');
const seen = new Map<string, Promise<boolean>>();
export function scLive(url: string): Promise<boolean> {
  const u = scClean(url);
  if (!seen.has(u)) seen.set(u, fetch(`https://soundcloud.com/oembed?format=json&url=${encodeURIComponent(u)}`, { signal: AbortSignal.timeout(6000) })
    .then((r) => r.status !== 404, () => true));
  return seen.get(u)!;
}
