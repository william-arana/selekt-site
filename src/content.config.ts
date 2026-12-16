import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const showcases = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/showcases' }),
  schema: z.object({
    title: z.string(),
    code: z.string().default(''),
    kind: z.enum(['label', 'promoter', 'artist']).default('label'),
    number: z.number(),
    date: z.string(),
    route: z.string().optional(),
    standfirst: z.string(),
    collage: z.array(z.string()).default([]),
    agency: z.array(z.string()).default([]),
    roster: z.array(z.string()).default([]),
    tracks: z.array(z.object({ title: z.string(), artist: z.string(), genre: z.string().default('') })).default([]),
    catalog: z.array(z.object({ no: z.string(), title: z.string(), artist: z.string(), date: z.string().default(''), cover: z.string().default(''), links: z.object({ apple: z.string().optional(), spotify: z.string().optional(), beatport: z.string().optional(), bandcamp: z.string().optional() }).default({}) })).default([]),
    todo: z.array(z.string()).default([]),  // notes to Will: never shown on the page, listed on the weekly review sheet
    photo: z.object({ src: z.string().default(''), credit: z.string().default('') }).default({ src: '', credit: '' }),
    take: z.string().default(''),
    sources: z.array(z.object({ label: z.string(), url: z.string() })).default([]),
  }),
});

const bios = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/bios' }),
  schema: z.object({
    name: z.string(),
    la: z.object({ county: z.number(), long_beach: z.number(), oc: z.number(), last: z.string().nullable(), last_text: z.string(), how_often: z.string().default(''), checked: z.string() }),
    tracks: z.array(z.object({ id: z.string(), title: z.string(), by: z.string() })).default([]),
    sources: z.array(z.object({ label: z.string(), url: z.string().default('') })).default([]),
    take: z.string().default(''),
  }),
});

// One file per artist, label, venue or promoter: src/content/profiles/<type>/<slug>.md
// Filled every Monday for each name in that week's shows (see PROFILES.md). Body = the About text.
const link = z.object({ label: z.string(), url: z.string() });
const profiles = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/profiles' }),
  schema: z.object({
    name: z.string(),
    type: z.enum(['artist', 'label', 'venue', 'promoter']),
    checked: z.string(),
    location: z.string().default(''),
    founded: z.string().default(''),
    run_by: z.string().default(''),
    address: z.string().default(''),
    neighborhood: z.string().default(''),
    capacity: z.string().default(''),
    links: z.array(link).default([]),
    sources: z.array(z.object({ label: z.string(), url: z.string().default('') })).default([]),
    missing: z.array(z.string()).default([]),  // facts we couldn't source; never shown on the page
  }),
});

// Spotlight: one per artist or label, made by the Monday run when they're in an LA show that week.
// src/content/spotlights/<type>/<slug>.md. `weeks` lists every week they were spotlighted (newest last).
const spotlights = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/spotlights' }),
  schema: z.object({
    name: z.string(),
    type: z.enum(['artist', 'label']),
    weeks: z.array(z.string()).min(1),
    standfirst: z.string(),
    sources: z.array(z.object({ label: z.string(), url: z.string().default('') })).default([]),
  }),
});

export const collections = { showcases, bios, profiles, spotlights };
