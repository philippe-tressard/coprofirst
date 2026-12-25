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
import { attendreHydratation, expect, retenirApi, simulerApi, test } from './aides';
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

const LOCATAIRE = {
	...BAILLEUR,
	id: 55,
	statut: 'locataire',
	role: 'résident',
	roles: ['résident'],
};

/** Le bail tel que son locataire le reçoit. */
const LOCATION = {
	...BAIL,
	lot_numero: '12',
	lot_nom: 'Logement 321 (lot\u00a012)',
	lot_batiment_nom: 'Bât. 2',
	lot_batiment_situation: 'Bât. 2',
	lot_type: 'appartement',
	bailleur_cle: 'compte:7',
	objets: [],
	acces: [],
};

/** `baux` : ce que devient la lecture des baux — servie, sinon ce que la fonction pose. */
async function ouvrir<T>(page: Page, moi: object = BAILLEUR, baux?: () => Promise<T>) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return moi;
		if (chemin === '/api/lots/mes-lots') return moi === LOCATAIRE ? [] : LOTS;
		if (chemin === '/api/bailleur/mes-baux') return [BAIL];
		if (chemin === '/api/bailleur/mes-locations') return [LOCATION];
		if (chemin === '/api/lots/ma-location/propositions')
			return { proprietaire: null, appartement: [], cave: [], parking: [] };
	});
	const pose = await baux?.();
	const lots = page.waitForResponse('**/api/lots/mes-lots');
	await page.goto('/mon-lot');
	await attendreHydratation(page);
	await lots;
	return pose;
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

//  « Vacant » et « Aucun bail actif » se disent parce qu'on a LU les baux, et les locataires
//  sans bail (#4067) : tant qu'ils ne sont pas là, ou s'ils n'ont pas pu être lus, l'écran
//  ne l'affirme pas. `pendant` : ce qu'il montre en attendant.
const VACANCE = (p: Page) => [
	p.locator('.lot-vacant'),
	p.getByText('Vacant', { exact: true }),
	p.getByText(/Lots vacants/),
];
const VUES = [
	{
		qui: 'bailleur',
		moi: BAILLEUR,
		lecture: '/api/bailleur/mes-baux',
		servi: [BAIL],
		lu: (p: Page) => p.locator('.lot-possede-card.lot-occupe'),
		pendant: '.etat-chargement',
		affirme: (p: Page) => [...VACANCE(p), p.getByRole('button', { name: '+ Créer un bail' })],
	},
	{
		qui: 'bailleur, locataires sans bail',
		moi: BAILLEUR,
		lecture: '/api/bailleur/locataires-sans-bail',
		servi: [],
		lu: (p: Page) => p.locator('.lot-possede-card.lot-vacant'),
		pendant: '.lot-possede-card.lot-occupe',
		affirme: VACANCE,
	},
	{
		qui: 'locataire',
		moi: LOCATAIRE,
		lecture: '/api/bailleur/mes-locations',
		servi: [LOCATION],
		lu: (p: Page) => p.getByText('🏠 Lot loué'),
		pendant: '.etat-chargement',
		affirme: (p: Page) => [p.getByText('Aucun bail actif')],
	},
];

for (const vue of VUES) {
	test(`${vue.qui} : tant que la réponse n’est pas arrivée, rien n’en est dit`, async ({
		page,
	}) => {
		const relacher = await ouvrir(page, vue.moi, () =>
			retenirApi(
				page,
				(c) => c === vue.lecture,
				() => vue.servi,
			),
		);
		await expect(page.locator(vue.pendant)).toBeVisible();
		for (const affirmation of vue.affirme(page)) await expect(affirmation).toHaveCount(0);

		relacher?.();
		await expect(vue.lu(page)).toHaveCount(1);
	});

	test(`${vue.qui} : une lecture en échec se dit, et rien d’autre n’en est dit`, async ({
		page,
	}) => {
		await ouvrir(page, vue.moi, () =>
			page.route(`**${vue.lecture}`, (r) =>
				r.fulfill({ status: 403, json: { detail: 'Lecture témoin refusée' } }),
			),
		);
		await expect(page.locator('.chargement-partiel')).toContainText('Lecture témoin refusée');
		for (const affirmation of vue.affirme(page)) await expect(affirmation).toHaveCount(0);
		await expect(page.locator('.lot-possede-card')).toHaveCount(vue.moi === BAILLEUR ? 2 : 0);
	});
}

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
	await ouvrir(page, LOCATAIRE);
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
