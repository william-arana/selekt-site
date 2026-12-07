import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const showcases = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/showcases' }),
  schema: z.object({
    title: z.string(),
    code: z.string().default(''),
    number: z.number(),
    date: z.string(),
    route: z.string().optional(),
    standfirst: z.string(),
    collage: z.array(z.string()).default([]),
    agency: z.array(z.string()).default([]),
    roster: z.array(z.string()).default([]),
    tracks: z.array(z.object({ title: z.string(), artist: z.string(), genre: z.string().default('') })).default([]),
    catalog: z.array(z.object({ no: z.string(), title: z.string(), artist: z.string(), date: z.string().default(''), cover: z.string().default(''), links: z.object({ apple: z.string().optional(), spotify: z.string().optional(), beatport: z.string().optional(), bandcamp: z.string().optional() }).default({}) })).default([]),
    photo: z.object({ src: z.string().default(''), credit: z.string().default('') }).default({ src: '', credit: '' }),
    take: z.string().default(''),
    sources: z.array(z.object({ label: z.string(), url: z.string() })).default([]),
  }),
});

export const collections = { showcases };
