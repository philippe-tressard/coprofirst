/**
 * La LANGUE de l'interface (#3296, #3299) — `routers/langue.py`.
 *
 * `GET /langue` dit la langue qui s'applique à la requête : le choix du compte s'il y en
 * a un, sinon `Accept-Language`, sinon le français. Le rendu serveur la lit
 * (`#lib/server/langue`) ; le navigateur seulement quand le serveur n'a pas pu.
 * Le choix s'écrit par `PATCH /auth/me {"langue": "fr" | "en" | ""}` (`auth.updateMe`),
 * `""` rendant la main à l'appareil.
 */

import { api } from './client';

export interface LangueServie {
	langue: string;
	/** Le choix du compte ; `null` : suivre l'appareil, ou visiteur. */
	choix: string | null;
	langues: string[];
	par_defaut: string;
}

export const langue = {
	lire: () => api.get<LangueServie>('/langue'),
};
