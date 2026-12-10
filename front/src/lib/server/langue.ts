import { lireApiServeur } from '#lib/server/config-site.ts';
import { langueAAppliquer, type Langue } from '#lib/i18n/index.ts';

/** Le cookie de session que l'API lit pour reconnaître le compte (`auth/deps`). */
const COOKIE_ACCES = 'access_token';

/**
 * La langue d'une page, lue CÔTÉ SERVEUR (#3299) — `GET /langue` pour la requête du
 * visiteur : son hôte (la copropriété), son jeton d'accès (son choix au Profil) et son
 * `Accept-Language` (son appareil). La règle reste celle du serveur (`utils/langue`) ;
 * `langueAAppliquer` n'y ajoute que l'interrupteur du chantier (`SUIVRE_L_APPAREIL`).
 *
 * Seul le jeton d'accès accompagne la requête, jamais les autres cookies : l'API n'a
 * besoin que de lui pour reconnaître le compte. Expiré, l'API répond comme à un visiteur ;
 * le squelette `(app)` rattrape le choix du compte dès qu'il le connaît.
 *
 * `null` : l'API n'a pas répondu — la page part en français et le navigateur relit.
 */
export async function lireLangueServeur(
	hote: string,
	jetonAcces: string | undefined,
	acceptLanguage: string | null,
): Promise<Langue | null> {
	const entetes: Record<string, string> = { host: hote };
	if (jetonAcces) entetes.cookie = `${COOKIE_ACCES}=${encodeURIComponent(jetonAcces)}`;
	if (acceptLanguage) entetes['accept-language'] = acceptLanguage;
	return langueAAppliquer(await lireApiServeur('/langue', entetes));
}

/** La langue d'une requête, d'après son `event` — l'entrée commune du hook et du layout. */
export function lireLangueDeLaRequete(event: {
	url: URL;
	cookies: { get(nom: string): string | undefined };
	request: Request;
}): Promise<Langue | null> {
	return lireLangueServeur(
		event.url.host,
		event.cookies.get(COOKIE_ACCES),
		event.request.headers.get('accept-language'),
	);
}
