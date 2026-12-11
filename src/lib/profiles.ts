import { getCollection } from 'astro:content';
// Profile for a name, if the Monday run (or Will) has written one. id looks like 'venue/reframe-studios'.
export const getProfile = async (type: string, slug: string) =>
  (await getCollection('profiles')).find((x) => x.id === `${type}/${slug}`);
