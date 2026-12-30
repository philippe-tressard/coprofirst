/*
 *  **Le conseil confie les badges du LOT au locataire arrivant** (#3934).
 *
 *  « Par défaut c'est le conseil, mais le copropriétaire est seul maître » : tant que le
 *  lot n'a aucun copropriétaire inscrit (`acces_par_le_conseil`, servi), le conseil
 *  remet le Vigik de l'appartement ou la télécommande du parking, par ses routes
 *  (`/bailleur/arrivants/{id}/…`) ; ensuite il lit, sans case ni bouton. Chaque bail a
 *  son bouton « Accès » : ce sont les badges de SON lot. La règle serveur :
 *  `api/tests/test_acces_par_le_conseil.py`.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL, ouvrirLaPersonne } from './bail-donnees';
import { lot } from './lot-donnees';

//  L'appartement du bail qui a son copropriétaire, le parking de celui qui n'en a pas.
const APPARTEMENT = lot({ id: 1, numero: '901' });
const PARKING = lot({
	id: 2,
	numero: '902',
	type: 'parking',
	nature: 'parking',
	nom_du_lot: 'Parking 12 (lot\u00a0902)',
});
const SANS_COPROPRIETAIRE = {
	...BAIL,
	id: 8,
	lot_id: 2,
	locataire_id: null,
	bailleur_id: null,
	locataire_cle: 'nom:autre',
	acces_par_le_conseil: true,
};
const AVEC_COPROPRIETAIRE = { ...BAIL, acces_par_le_conseil: false };
const TC = {
	id: 5,
	code: 'TC-902',
	type: 'telecommande',
	lot_id: 2,
	lot_type: 'parking',
	lot_libelle_type: 'Parking',
	lot_label: 'Bât. A — Parking 12 (lot\u00a0902)',
	statut: 'actif',
	chez_locataire: false,
	bail_id: null,
	eligible_transfert: true,
	recommande: true,
	motif_non_eligible: null,
	cree_le: '2026-12-01T10:00:00',
};

async function ouvrirBaux(page: Page, parBail: () => unknown = () => []) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/bailleur/acces-des-baux-du-conseil') return parBail();
		if (chemin === '/api/lots/admin/tous') return [APPARTEMENT, PARKING];
		if (chemin === '/api/bailleur/baux-du-conseil')
			return [AVEC_COPROPRIETAIRE, SANS_COPROPRIETAIRE];
		if (/^\/api\/bailleur\/arrivants\/\d+\/acces$/.test(chemin)) return [TC];
		if (chemin === '/api/bailleur/arrivants/8/remettre-acces')
			return [{ ...TC, chez_locataire: true, bail_id: 8 }];
	});
	await page.goto('/espace-cs/baux');
	await attendreHydratation(page);
}

/** Le bail de ce lot, la section de son locataire dépliée — une seule à la fois. */
async function bail(page: Page, numero: '901' | '902') {
	const carte = page.locator('.carte-locataire').nth(numero === '901' ? 0 : 1);
	await ouvrirLaPersonne(carte);
	return carte.locator('.bloc-bail').filter({ hasText: `(lot ${numero})` });
}

test('chaque bail a ses accès ; « Auto » seulement là où le conseil décide', async ({ page }) => {
	await ouvrirBaux(page);
	await expect(page.locator('.carte-locataire')).toHaveCount(2);
	for (const [numero, auto] of [
		['902', 1],
		['901', 0],
	] as const) {
		const ouvert = await bail(page, numero);
		await expect(ouvert.getByRole('button', { name: /Accès/ })).toBeVisible();
		await expect(ouvert.getByRole('button', { name: /Auto/ })).toHaveCount(auto);
	}
});

test('sans copropriétaire inscrit, le conseil remet la télécommande du parking', async ({
	page,
}) => {
	await ouvrirBaux(page);
	await (await bail(page, '902')).getByRole('button', { name: /Accès/ }).click();
	await expect(page.getByText('TC-902')).toBeVisible();
	const envoi = page.waitForRequest(
		(r) =>
			r.method() === 'POST' &&
			new URL(r.url()).pathname === '/api/bailleur/arrivants/8/remettre-acces',
	);
	await page.getByRole('button', { name: /Transférer \(1\)/ }).click();
	expect((await envoi).postDataJSON()).toEqual({ vigik_ids: [], tc_ids: [5] });
});

test('un copropriétaire inscrit : le conseil lit ses badges, sans case ni bouton', async ({
	page,
}) => {
	await ouvrirBaux(page);
	await (await bail(page, '901')).getByRole('button', { name: /Accès/ }).click();
	await expect(page.getByText('TC-902')).toBeVisible();
	await expect(page.getByText(/il décide seul de ses badges/)).toBeVisible();
	await expect(page.getByRole('checkbox')).toHaveCount(0);
	await expect(page.getByRole('button', { name: /Transférer|Tout récupérer/ })).toHaveCount(0);
});

/** Le badge du lot, tel que la lecture groupée le rend sous le bail 8. */
const sousLeBail = (autre: object = {}) => [
	{ bail_id: 7, acces: [{ ...TC, id: 4, code: 'TC-901', lot_id: 1 }] },
	{ bail_id: 8, acces: [{ ...TC, ...autre }] },
];

test('les badges se lisent sous leur bail ; le lot dit « Logement » ou « Parking »', async ({
	page,
}) => {
	await ouvrirBaux(page, () => sousLeBail());
	await expect(await bail(page, '902')).toContainText('TC-902');
	const inscrit = await bail(page, '901');
	await expect(inscrit).toContainText('TC-901');
	await expect(inscrit).toContainText('Bât. 1 / Logement');
	//  Un copropriétaire est inscrit sur le 901 : le conseil lit, sans bouton.
	await expect(inscrit.getByRole('button', { name: /^Re(mettre|ndre)/ })).toHaveCount(0);
});

test('sous le bail, le badge se remet au locataire puis se rend au bailleur', async ({ page }) => {
	let chezLui = false;
	await ouvrirBaux(page, () => sousLeBail(chezLui ? { chez_locataire: true, bail_id: 8 } : {}));
	const parking = await bail(page, '902');
	for (const [bouton, route, ensuite] of [
		['Remettre TC-902 au locataire', 'remettre-acces', 'Chez locataire'],
		['Rendre TC-902 au bailleur', 'rendre-acces', 'Chez bailleur'],
	] as const) {
		const geste = parking.getByRole('button', { name: bouton });
		await expect(geste).toBeVisible();
		const envoi = page.waitForRequest((r) => r.url().endsWith(`/arrivants/8/${route}`));
		chezLui = route === 'remettre-acces';
		await geste.click();
		expect((await envoi).postDataJSON()).toEqual({ vigik_ids: [], tc_ids: [5] });
		await expect(parking).toContainText(ensuite);
	}
});

test('« chez le locataire » sans bail : le badge se rend, et se remet à ce bail', async ({
	page,
}) => {
	await ouvrirBaux(page, () => sousLeBail({ chez_locataire: true, bail_id: null }));
	const parking = await bail(page, '902');
	await expect(parking.getByRole('button', { name: /^Rendre TC-902/ })).toBeEnabled();
	await expect(parking.getByRole('button', { name: /^Remettre TC-902/ })).toBeEnabled();
});

test('une lecture en échec se dit, elle ne passe pas pour « aucun badge »', async ({ page }) => {
	await ouvrirBaux(page);
	await page.route('**/api/bailleur/acces-des-baux-du-conseil', (r) => r.fulfill({ status: 500 }));
	await page.reload();
	await expect(await bail(page, '902')).toContainText('Impossible de lire les badges de ce lot.');
});

test('un lot sans badge le dit, au lieu de ne rien montrer', async ({ page }) => {
	await ouvrirBaux(page, () => [
		{ bail_id: 7, acces: [] },
		{ bail_id: 8, acces: [TC] },
	]);
	const AUCUN = 'Aucun Vigik ni télécommande rattaché à ce lot.';
	await expect(await bail(page, '901')).toContainText(AUCUN);
	const parking = await bail(page, '902');
	await expect(parking).toContainText('TC-902');
	await expect(parking).not.toContainText(AUCUN);
});
