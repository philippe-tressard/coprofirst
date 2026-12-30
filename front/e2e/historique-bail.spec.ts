/*
 *  **Un bail a la même carte pour le bailleur, le conseil et le locataire, et son
 *  historique** (#3974, arbitrage n° 105).
 *
 *  Chacun lit par SA route : le bailleur ses baux, le conseil tous, le locataire le sien.
 *  Le bailleur gère les accès bail par bail, comme le conseil ; supprimer reste au conseil ;
 *  le locataire n'en a aucun de gestion : il commente et rend (`rendre-un-lot`). Les droits eux-mêmes : `api/tests/test_historique_bail.py`.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL, BAILLEUR, ouvrirLeLot } from './bail-donnees';
import { lot } from './lot-donnees';

const APPARTEMENT = lot({ id: 1, numero: '12' });
const PARKING = lot({ id: 2, numero: '50', type: 'parking' });
const BAUX = [BAIL, { ...BAIL, id: 8, lot_id: 2 }];
const GESTES = [
	{
		texte: 'Bail corrigé',
		precisions: ['Date d’entrée : 01/12/2026 → 15/12/2026'],
		auteur: 'Marie Conseil',
		le: '2026-12-20T10:00:00',
	},
	{ texte: 'Fin du bail', precisions: [], auteur: null, le: '2026-12-21T10:00:00' },
];
const SUPPRIME = {
	bail_id: 99,
	lot_nom: 'Cave 3',
	supprime_le: '2026-12-19T10:00:00',
	historique: [{ ...GESTES[0], texte: 'Bail supprimé', precisions: [] }],
};
const LOCATAIRE = {
	...BAILLEUR,
	id: 55,
	statut: 'locataire',
	role: 'résident',
	roles: ['résident'],
};
const location = (champs: object) => ({
	...BAIL,
	lot_nom: 'Logement 321 (lot\u00a012)',
	lot_batiment_nom: 'Bât. 2',
	lot_batiment_situation: 'Bât. 2',
	lot_type: 'appartement',
	bailleur_cle: 'compte:7',
	bailleur_nom_affiche: 'Jean BAILLEUR',
	objets: [],
	acces: [],
	...champs,
});

const historique = (page: Page, rang = 0) =>
	page
		.locator('.bloc-bail')
		.nth(rang)
		.getByRole('button', { name: /Historique du bail/ });

async function ouvrir(page: Page, adresse: string, repondre: (chemin: string) => unknown) {
	await simulerApi(page, repondre);
	await page.goto(adresse);
	await attendreHydratation(page);
}

async function litLesGestes(page: Page) {
	await historique(page).click();
	await expect(page.getByText('Bail corrigé')).toBeVisible();
	await expect(page.getByText('Date d’entrée : 01/12/2026 → 15/12/2026')).toBeVisible();
	await expect(page.getByText(/par Marie Conseil/)).toBeVisible();
	//  Un geste sans auteur (la fin automatique) ne s'invente personne.
	await expect(page.locator('.ligne-geste').nth(1)).not.toContainText('par ');
}

test('le bailleur : ses accès bail par bail, son historique, jamais « Supprimer »', async ({
	page,
}) => {
	await ouvrir(page, '/mon-lot/location', (chemin) => {
		if (chemin === '/api/auth/me') return BAILLEUR;
		if (chemin === '/api/lots/mes-lots') return [APPARTEMENT, PARKING];
		if (chemin === '/api/bailleur/mes-baux') return BAUX;
		if (chemin === `/api/bailleur/baux/${BAIL.id}/historique`) return GESTES;
		if (chemin === '/api/bailleur/baux-supprimes') return [SUPPRIME];
	});
	const lots = page.locator('.bloc-bail');
	await expect(lots).toHaveCount(2);
	for (const rang of [1, 0]) {
		const ouvert = await ouvrirLeLot(lots.nth(rang));
		await expect(ouvert.getByRole('button', { name: /Accès$/ })).toBeVisible();
		await expect(ouvert.getByRole('button', { name: /Supprimer/ })).toHaveCount(0);
	}
	await litLesGestes(page);
	await page.getByText(/Archives \(0\)/).click();
	await page.getByRole('button', { name: /Baux supprimés/ }).click();
	await expect(page.locator('.historique-range')).toContainText('Cave 3');
	await expect(page.locator('.historique-range')).toContainText('Bail supprimé');
});

test('le conseil lit l’historique par sa route', async ({ page }) => {
	await ouvrir(page, '/espace-cs/baux', (chemin) => {
		if (chemin === '/api/lots/admin/tous') return [APPARTEMENT, PARKING];
		if (chemin === '/api/bailleur/baux-du-conseil') return BAUX;
		if (chemin === `/api/bailleur/arrivants/${BAIL.id}/historique`) return GESTES;
	});
	const premier = await ouvrirLeLot(page.locator('.bloc-bail').first());
	await litLesGestes(page);
	await expect(premier).toContainText('Supprimer');
});

test('le locataire : tous ses baux, groupés par propriétaire, sans aucun geste de gestion', async ({
	page,
}) => {
	await ouvrir(page, '/mon-lot', (chemin) => {
		if (chemin === '/api/auth/me') return LOCATAIRE;
		if (chemin === '/api/lots/mes-lots') return [];
		if (chemin === '/api/bailleur/mes-locations')
			return [
				location({ id: 1 }),
				location({ id: 2, lot_nom: 'Parking 50 (lot\u00a0490)', lot_type: 'parking' }),
				location({
					id: 3,
					lot_nom: 'Cave (lot\u00a07)',
					statut: 'termine',
					bailleur_nom_affiche: 'Ancien BAILLEUR',
				}),
			];
		if (chemin === '/api/bailleur/mes-locations/1/historique') return GESTES;
	});
	await expect(page.getByText('🏠 Lots loués')).toBeVisible();
	await expect(page.locator('.carte-bail')).toHaveCount(1);
	await expect(page.locator('.carte-bail')).toContainText('Jean BAILLEUR');
	await expect(page.locator('.bloc-bail')).toHaveCount(2);
	await expect(page.locator('.bloc-bail').nth(1)).toContainText('Bât. 2 / Parking 50 (lot 490)');
	await expect(
		page
			.locator('.bloc-bail')
			.getByRole('button', { name: /Accès|Terminer|Supprimer|Ajouter un objet/ }),
	).toHaveCount(0);
	await litLesGestes(page);
	await page.getByRole('button', { name: /Archives/ }).click();
	await expect(page.locator('.carte-bail')).toHaveCount(2);
	await expect(page.getByText('Ancien BAILLEUR')).toBeVisible();
});

test('un historique illisible se dit, il ne passe pas pour vide', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return BAILLEUR;
		if (chemin === '/api/lots/mes-lots') return [APPARTEMENT];
		if (chemin === '/api/bailleur/mes-baux') return [BAIL];
	});
	await page.route('**/historique', (r) =>
		r.fulfill({ status: 500, json: { detail: 'Erreur interne' } }),
	);
	await page.goto('/mon-lot/location');
	await attendreHydratation(page);
	await historique(page).click();
	await expect(page.getByText(/Aucun geste enregistré/)).toHaveCount(0);
	await expect(page.locator('.bloc-bail')).toContainText('Impossible d’afficher cette liste');
});
