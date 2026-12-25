/*
 *  **La vue bailleur de « Mes lots »** (#779, 30/09/2026).
 *
 *  Extraite de `mon-lot/+page.svelte` en `LotsBailleur`. Ce test tient ce que
 *  l'extraction devait conserver : les lots possédés (occupé · vacant), la carte
 *  du locataire avec ses baux, les lots vacants, et le libellé du type d'un lot.
 *  Depuis #2507 ce libellé est SERVI par l'API (`libelle_type_complet`, règle et cas
 *  du type inconnu éprouvés par `api/tests/test_libelles_lot_servis.py`) : l'écran
 *  le lit tel quel, il ne le recompose plus.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL, BAILLEUR } from './bail-donnees';
import { attendreLisible, forcerTheme } from './contraste-ecran';

const LOTS = [
	{
		id: 1,
		numero: '12',
		batiment_nom: 'Bât. 2',
		batiment_situation: 'Bât. 2',
		type: 'appartement',
		type_appartement: 'T3',
		etage: 2,
		//  L'étage en clair est SERVI (#2633) : l'écran le lit tel quel.
		etage_libelle_complet: '2ème étage',
		libelle_type_complet: 'Appartement – T3',
		libelle_nature: 'Logement',
		nom_du_lot: 'Logement 321 (lot\u00a012)',
	},
	{
		id: 2,
		numero: '40',
		batiment_nom: 'Bât. 2',
		batiment_situation: 'Bât. 2',
		type: 'local_commercial',
		etage: 0,
		etage_libelle_complet: 'RDC',
		libelle_type_complet: 'Local commercial',
		libelle_nature: 'Local commercial',
		nom_du_lot: 'Local commercial (lot\u00a040)',
	},
];

async function ouvrir(page: Page) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return BAILLEUR;
		if (chemin === '/api/lots/mes-lots') return LOTS;
		if (chemin === '/api/bailleur/mes-baux') return [BAIL];
	});
	await page.goto('/mon-lot');
	await attendreHydratation(page);
}

test('lots possédés, locataire et lots vacants', async ({ page }) => {
	await ouvrir(page);
	await expect(page.getByText('🏢 Lots possédés (2)')).toBeVisible();
	await expect(page.locator('.lot-possede-card.lot-occupe')).toHaveCount(1);
	await expect(page.locator('.lot-possede-card.lot-occupe')).toContainText('2ème étage');
	await expect(page.locator('.lot-possede-card.lot-vacant')).toHaveCount(1);
	await expect(page.getByRole('button', { name: '+ Créer un bail' })).toHaveCount(1);
	await expect(page.locator('.locataire-card')).toContainText('Paul DURAND');
	await expect(page.getByRole('button', { name: /Accès/ })).toBeVisible();
	await expect(page.getByText('🔓 Lots vacants (1)')).toBeVisible();
});

test('le type d’un lot : l’écran lit le libellé que l’API sert', async ({ page }) => {
	await ouvrir(page);
	const cartes = page.locator('.lot-possede-card');
	await expect(cartes.filter({ hasText: '12' })).toContainText('Bât. 2 / Logement 321 (lot 12)');
	//  `local_commercial` : le code n'est jamais montré, le libellé servi l'est.
	//  Porte inconnue : elle ne se dit pas, et le numéro de lot reste (#3975).
	await expect(cartes.filter({ hasText: '40' })).toContainText(
		'Bât. 2 / Local commercial (lot 40)',
	);
	await expect(cartes.filter({ hasText: '40' })).not.toContainText('local_commercial');
});

test('chargement direct : un locataire voit son bail (le rôle est attendu)', async ({ page }) => {
	//  Avant #779, ce qui dépend du rôle se chargeait dans `onMount`, AVANT que le
	//  layout ait chargé l'utilisateur : sur un chargement direct, rien ne venait.
	const LOCATAIRE = {
		...BAILLEUR,
		id: 55,
		statut: 'locataire',
		role: 'résident',
		roles: ['résident'],
	};
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return LOCATAIRE;
		if (chemin === '/api/lots/mes-lots') return [];
		if (chemin === '/api/bailleur/mes-locations')
			return [
				{
					...BAIL,
					lot_numero: '12',
					lot_nom: 'Logement 321 (lot\u00a012)',
					lot_batiment_nom: 'Bât. 2',
					lot_batiment_situation: 'Bât. 2',
					lot_type: 'appartement',
					bailleur_cle: 'compte:7',
					objets: [],
					acces: [],
				},
			];
	});
	await page.goto('/mon-lot');
	await attendreHydratation(page);
	await expect(page.getByText('🏠 Lot loué')).toBeVisible();
	await expect(page.getByText('Bât. 2 / Logement 321 (lot 12)')).toBeVisible();
});

//  Le lot vacant s'atténuait par l'opacité : son badge y perdait l'AA dans les DEUX
//  thèmes (3,41 au clair, 3,99 au sombre, #4036). Il se retire par son fond et ses
//  tirets — et se distingue donc toujours d'un lot loué.
for (const theme of ['clair', 'sombre'] as const) {
	test(`@${theme} — la vue bailleur se lit au thème ${theme}, et un lot vacant s'y distingue`, async ({
		page,
	}) => {
		await ouvrir(page);
		const vacant = page.locator('.lot-possede-card.lot-vacant');
		await expect(vacant).toContainText('Vacant');
		await forcerTheme(page, theme);
		await attendreLisible(page, '#contenu');
		await expect(vacant).toHaveCSS('border-top-style', 'dashed');
		const loue = page.locator('.lot-possede-card.lot-occupe');
		await expect(loue).toHaveCSS('border-top-style', 'solid');
		const fondLoue = await loue.evaluate((e) => getComputedStyle(e).backgroundColor);
		await expect(vacant).not.toHaveCSS('background-color', fondLoue);
	});
}
