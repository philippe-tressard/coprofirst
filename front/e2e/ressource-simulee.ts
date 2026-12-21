/*
 *  Une ressource de l'API simulée, dont le test lit ce qui PART (#3775).
 *
 *  Les écrans du Profil qui tiennent une liste — les TV, les passkeys — s'éprouvent de
 *  la même façon : les lectures rendent la liste du moment, chaque écriture est notée
 *  (méthode, chemin, corps) et reçoit la réponse que le test choisit. Écrit une fois,
 *  pour que deux tests ne divergent pas sur ce qu'ils appellent « une écriture ».
 */
import type { Page, Route } from '@playwright/test';
import { simulerApi } from './aides';

export interface Ecriture {
	methode: string;
	chemin: string;
	corps: unknown;
}

/**
 * Simule l'API (`simulerApi`), puis les routes sous `prefixe` : un `GET` rend `liste()`,
 * toute autre requête est notée puis confiée à `repondre`. Rend les écritures notées.
 */
export async function simulerRessource(
	page: Page,
	prefixe: string,
	liste: () => unknown[],
	repondre: (ecriture: Ecriture, route: Route) => Promise<void>,
): Promise<Ecriture[]> {
	const ecritures: Ecriture[] = [];
	await simulerApi(page);
	await page.route(
		(url) => url.pathname.startsWith(prefixe),
		async (route) => {
			const requete = route.request();
			if (requete.method() === 'GET') return route.fulfill({ status: 200, json: liste() });
			const ecriture = {
				methode: requete.method(),
				chemin: new URL(requete.url()).pathname,
				corps: requete.postDataJSON(),
			};
			ecritures.push(ecriture);
			return repondre(ecriture, route);
		},
	);
	return ecritures;
}
