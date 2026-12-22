/*
 *  Relever ce qu'une page demande à l'API (#3820).
 */
import type { Page, Request } from '@playwright/test';

/** Un envoi relevé : la ligne « MÉTHODE /chemin » et son corps JSON. */
export type Envoi = { quoi: string; corps: unknown };

/**
 * **Relever les envois de la page vers l'API** — toute requête qui n'est pas un `GET`,
 * dont le chemin commence par `prefixe` (`/api/` par défaut).
 *
 * Le tableau rendu se remplit à mesure : on le lit par `expect.poll`. `forme` choisit ce
 * qu'on y range — `{ quoi, corps }` par défaut, ou la seule ligne `(quoi) => quoi`. Écrit
 * ici : une dizaine de specs recopiaient ce relevé, avec chacun sa variante (#3820).
 */
export function releverEnvois<T = Envoi>(
	page: Page,
	prefixe = '/api/',
	forme: (quoi: string, requete: Request) => T = (quoi, requete) =>
		({ quoi, corps: requete.postDataJSON() }) as T,
): T[] {
	const envois: T[] = [];
	page.on('request', (r) => {
		const { pathname } = new URL(r.url());
		if (pathname.startsWith(prefixe) && r.method() !== 'GET')
			envois.push(forme(`${r.method()} ${pathname}`, r));
	});
	return envois;
}

/**
 * **Relever les chemins que la page demande**, tous verbes, API et modules confondus —
 * pour prouver qu'un écran n'attend pas une donnée. Le tableau se remplit à mesure.
 */
export function releverDemandes(page: Page): string[] {
	const demandes: string[] = [];
	page.on('request', (r) => demandes.push(new URL(r.url()).pathname));
	return demandes;
}
