// Press photos by page (src/data/photos.json). Every photo shows its credit:
// "<show> at <venue>, <date> · Photo: <photographer>, courtesy of <promoter>".
import data from '../data/photos.json';
export interface Shot { src: string; w: number; h: number; alt: string }
export interface Hero { src: string; alt: string; pos: string; phone: string }  // pos / phone: the part to keep in view, on wide screens / phones
export interface PhotoSet { heading: string; credit: string; via?: string; note?: string; dir: string; items: Shot[]; hero?: Hero }
const base = import.meta.env.BASE_URL.replace(/\/$/, '');
export const photosFor = (page: string) => (data as Record<string, PhotoSet>)[page];
export const photoUrl = (set: PhotoSet, src: string, w: 800 | 1600) => `${base}/photos/${set.dir}/${src}-${w}.webp`;
export const creditOf = (set: PhotoSet, word = 'Photo') => `${word}: ${set.credit}${set.via ? `, courtesy of ${set.via}` : ''}`;
