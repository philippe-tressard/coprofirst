/*
 *  **Le formulaire « Enregistrer un accès » du parc**, ouvert avec un code saisi et un
 *  porteur déjà choisi — partagé par les specs du détenteur d'un badge
 *  (`badge-prestataire`, `badge-personne-exterieure`), qui changent ensuite de détenteur
 *  et vérifient que le porteur ne part pas. Elles le recopiaient (plafond de clones de
 *  `front/e2e`, #3777).
 *
 *  Compte fictif.
 */
import type { Page, Request } from '@playwright/test';
import { attendreHydratation, simulerApi } from './aides';

/** Le porteur choisi avant de changer de détenteur. */
export const PORTEUR = { id: 12, nom_affiche: 'Camille Exemple' };

/**  Ouvre Espace CS › Badges & TC, le formulaire de création, saisit `code` et choisit
 *   `PORTEUR`. Rend la liste, remplie au fil de l'eau, des `POST` d'un Vigik. */
export async function nouvelAccesAvecPorteur(
	page: Page,
	code: string,
	reponses: (chemin: string) => unknown,
): Promise<Request[]> {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().includes('/api/acces/admin/vigik') && r.method() === 'POST') ecritures.push(r);
	});
	await simulerApi(page, (chemin) =>
		chemin === '/api/admin/utilisateurs' ? [PORTEUR] : reponses(chemin),
	);
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Enregistrer un accès' }).click();
	await page.locator('#acces-code').fill(code);
	await page
		.getByRole('combobox')
		.filter({ hasText: 'personne de connu' })
		.selectOption(String(PORTEUR.id));
	return ecritures;
}
