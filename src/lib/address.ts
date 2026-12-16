// Street address for a show: its own "address" if the week's data has one, otherwise the venue profile's.
// Empty for TBA venues, so nothing shows until there's a real address.
import { getProfile } from './profiles';
import type { LaEv } from './la';
export const addressOf = async (e: LaEv): Promise<string> =>
  e.address || (e.venue_slug ? (await getProfile('venue', e.venue_slug))?.data.address || '' : '');
export const mapUrl = (address: string) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address)}`;
