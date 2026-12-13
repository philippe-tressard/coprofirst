/*
 *  **Une arborescence illisible ne s'annonce pas vide (#3455, récidive de #816).**
 *
 *  `rechargerPerimetres` avalait son échec : sur un `GET /perimetres` en panne,
 *  Admin › Périmètres annonçait « Aucun périmètre » et invitait à en créer —
 *  sur une copropriété qui en a, c'est inviter à recréer ce qui existe.
 *
 *  Et après une écriture RÉUSSIE dont la relecture échoue, l'écran ne dit pas
 *  « Déplacement impossible » (le déplacement a eu lieu) : il dit que la liste
 *  affichée n'est plus à jour. Sur bureau et sur téléphone.
 */
import type { Page } from '@playwright/test';
import { expect, MEMBRE_CS, simulerApi, test } from './aides';
import type { Perimetre } from '../src/lib/perimetres';
import { noeud } from './perimetres-temoins';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

const ARBRE: Perimetre[] = [
	noeud({ id: 1, code: 'jardin', libelle: 'Jardin', ordre: 1 }),
	noeud({ id: 2, code: 'local-velos', libelle: 'Local vélos', ordre: 2, deplacements: ['haut'] }),
];

async function panneDeLecture(page: Page) {
	await page.route(
		(url) => url.pathname === '/api/perimetres',
		(route) =>
			route.fulfill({
				status: 500,
				contentType: 'application/json',
				body: JSON.stringify({ detail: 'Panne simulée' }),
			}),
	);
}

test('une lecture en échec affiche l’erreur, jamais l’invitation à créer', async ({ page }) => {
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : undefined));
	await panneDeLecture(page);
	await page.goto('/admin?onglet=perimetres');
	await expect(page.getByText('Impossible d’afficher l’arborescence')).toBeVisible();
	await expect(page.getByText('Aucun périmètre', { exact: true })).toHaveCount(0);
	await expect(page.getByText(/Créez-en un/)).toHaveCount(0);
});

test('le témoin : une arborescence lue s’affiche', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin === '/api/perimetres') return ARBRE;
		return undefined;
	});
	await page.goto('/admin?onglet=perimetres');
	await expect(page.locator('.ref-tete', { hasText: 'Local vélos' })).toBeVisible();
	await expect(page.getByText('Impossible d’afficher l’arborescence')).toHaveCount(0);
});

test('une écriture réussie dont la relecture échoue le dit, sans se dire refusée', async ({
	page,
}) => {
	let deplace = false;
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin === '/api/perimetres') return ARBRE;
		if (chemin === '/api/perimetres/2/deplacer') {
			deplace = true;
			return ARBRE[1];
		}
		return undefined;
	});
	await page.goto('/admin?onglet=perimetres');
	await page.locator('.ref-tete', { hasText: 'Local vélos' }).click();
	const monter = page.getByRole('button', { name: 'Monter', exact: true });
	//  Cas zéro : sans la flèche, aucune absence de message ne prouverait rien.
	await expect(monter).toBeVisible();
	await panneDeLecture(page);
	await monter.click();
	await expect(page.getByText(/la liste affichée n’a pas pu être relue/)).toBeVisible();
	await expect(page.getByText('Déplacement impossible')).toHaveCount(0);
	expect(deplace).toBe(true);
});
