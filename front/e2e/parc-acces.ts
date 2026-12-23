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
import { attendreHydratation, expect, simulerApi } from './aides';

/** Le porteur choisi avant de changer de détenteur. */
export const PORTEUR = { id: 12, nom_affiche: 'Camille Exemple' };

/**  Ouvre Espace CS › Badges & TC, le formulaire de création, saisit `code` et choisit
 *   `PORTEUR` (`choix` : sa valeur dans « En main », par son bail s'il est locataire). Rend la liste, remplie au fil de l'eau, des `POST` d'un Vigik. */
export async function nouvelAccesAvecPorteur(
	page: Page,
	code: string,
	reponses: (chemin: string) => unknown,
	choix = String(PORTEUR.id),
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
	await page.getByRole('combobox').filter({ hasText: 'personne de connu' }).selectOption(choix);
	return ecritures;
}

/**  Enregistre la saisie et rend le corps de l'UNIQUE écriture partie — ce que les
 *   specs du parc comparent à ce qu'elles ont saisi. */
export async function enregistrerUneFois(page: Page, ecritures: Request[]): Promise<unknown> {
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => ecritures.length).toBe(1);
	return ecritures[0].postDataJSON();
}
