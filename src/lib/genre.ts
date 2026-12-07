// Folds the many tags (from your library tags and from 19hz) into a short list of families for filters.
export const FAMILIES = [
  'Raw Techno', 'Peak Time Techno', 'Hard Techno', 'Melodic', 'Afro House',
  'Tech House', 'House', 'Minimal / Deep', 'Trance', 'Other',
] as const;
export type Family = (typeof FAMILIES)[number];

const RULES: [RegExp, Family][] = [
  [/trance/i, 'Trance'],
  [/hard ?techno|hard dance|hardcore|neo rave|hardgroove|schranz|gabber/i, 'Hard Techno'],
  [/raw|hypnotic|industrial/i, 'Raw Techno'],
  [/melodic|organic|progressive|afro melodic|downtempo/i, 'Melodic'],
  [/afro|latin|amapiano|brazil/i, 'Afro House'],
  [/tech house|bass house|jackin|electro house/i, 'Tech House'],
  [/minimal|deep tech/i, 'Minimal / Deep'],
  [/techno|peak time|mainstage/i, 'Peak Time Techno'],
  [/house|disco|indie dance|garage/i, 'House'],
];

export function family(tag: string | undefined | null): Family | '' {
  if (!tag) return '';
  for (const [re, f] of RULES) if (re.test(tag)) return f;
  return 'Other';
}

export const slugify = (f: string) => f.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
