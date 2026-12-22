import type { PageLoad } from './$types';

export const load: PageLoad = ({ url }) => ({ jeton: url.searchParams.get('jeton') ?? '' });
