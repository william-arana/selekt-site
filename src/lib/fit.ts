// How wide the longest word of a name sets, in em, in our heavy headline font (Inter Tight 800-900, tight spacing).
// CSS uses it to shrink a name just enough to keep that word on one line: min(normal size, width / this).
const em = (c: string) => /[MWmw@]/.test(c) ? 0.9 : /[A-Z0-9&]/.test(c) ? 0.68 : /[iljI.,'’!|]/.test(c) ? 0.3 : /[frt()-]/.test(c) ? 0.42 : 0.57;
export const wordEm = (name: string) => Math.max(1, ...name.split(/\s+/).map((w) => [...w].reduce((n, c) => n + em(c), 0))).toFixed(2);
