/**
 * La connexion de l'app par le navigateur, côté page (#3905).
 *
 * L'app ouvre `/auth/connexion-app#defi=…&state=…` ; la page y présente une passkey, puis
 * rend la main à l'app avec un code. Tout passe par le FRAGMENT, à l'aller comme au retour :
 * il ne part ni au serveur, ni dans un journal, ni dans un `Referer`. La spécification est
 * `specs/architecture/connexion-app-par-navigateur.md`.
 */
import type { CodeRemis } from '#lib/api/connexion-app.ts';

/**  Ce que l'app demande. */
export interface DemandeDeLApp {
	/**  Le condensé de son secret (PKCE, RFC 7636). */
	condense: string;
	/**  Rendu tel quel : l'app y reconnaît SA demande. */
	etat: string;
	/**  Le retour attend un toucher : dans un Custom Tab, un lien suivi sans geste se
	 *   chargerait dans le navigateur au lieu d'ouvrir l'app. */
	parLien: boolean;
}

/**  Le temps que vaut un code (`auth/remise_app.DUREE`) : au-delà, le bouton ne mène à rien. */
export const DUREE_DU_CODE_MS = 60_000;

//  32 octets en base64url, sans bourrage : le condensé S256 comme le `state`.
const FORME = /^[A-Za-z0-9_-]{43}$/;

/**
 * La demande de l'app, ou `null` si la page n'a pas été ouverte par elle. Le fragment quitte
 * aussitôt la barre d'adresse et l'historique.
 */
export function lireDemande(): DemandeDeLApp | null {
	const recu = new URLSearchParams(window.location.hash.slice(1));
	//  L'appel du navigateur, comme `identites.ts` : `replaceState` de SvelteKit refuse avant
	//  que son routeur soit prêt, et le fragment doit partir avant tout.
	window.history.replaceState(window.history.state, '', window.location.pathname);
	const condense = recu.get('defi') ?? '';
	const etat = recu.get('state') ?? '';
	if (!FORME.test(condense) || !FORME.test(etat)) return null;
	return { condense, etat, parLien: recu.get('voie') === 'lien' };
}

/**  L'adresse que le système livre à l'app : le code, sa demande, et qui l'a émis. */
export const adresseDeRetour = (remis: CodeRemis, etat: string): string =>
	`${remis.retour}#${new URLSearchParams({ code: remis.code, state: etat, iss: remis.emetteur })}`;
