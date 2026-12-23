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
import { BAIL } from './bail-donnees';
import { lot } from './lot-donnees';

//  L'appartement du bail qui a son copropriétaire, le parking de celui qui n'en a pas.
const APPARTEMENT = lot({ id: 1, numero: '901' });
const PARKING = lot({ id: 2, numero: '902', type: 'parking' });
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
	lot_label: 'Bât. A — Lot 902',
	statut: 'actif',
	chez_locataire: false,
	bail_id: null,
	eligible_transfert: true,
	recommande: true,
	motif_non_eligible: null,
	cree_le: '2026-12-01T10:00:00',
};

async function ouvrirBaux(page: Page) {
	await simulerApi(page, (chemin) => {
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

/** Le bouton d'un geste dans la carte du bail de ce lot. */
const bail = (page: Page, numero: string) =>
	page.locator('.bloc-bail').filter({ hasText: `/ ${numero}` });

test('chaque bail a ses accès ; « Auto » seulement là où le conseil décide', async ({ page }) => {
	await ouvrirBaux(page);
	await expect(page.locator('.carte-locataire')).toHaveCount(2);
	await expect(page.getByRole('button', { name: /Accès/ })).toHaveCount(2);
	await expect(bail(page, '902').getByRole('button', { name: /Auto/ })).toBeVisible();
	await expect(bail(page, '901').getByRole('button', { name: /Auto/ })).toHaveCount(0);
});

test('sans copropriétaire inscrit, le conseil remet la télécommande du parking', async ({
	page,
}) => {
	await ouvrirBaux(page);
	await bail(page, '902').getByRole('button', { name: /Accès/ }).click();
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
	await bail(page, '901').getByRole('button', { name: /Accès/ }).click();
	await expect(page.getByText('TC-902')).toBeVisible();
	await expect(page.getByText(/il décide seul de ses badges/)).toBeVisible();
	await expect(page.getByRole('checkbox')).toHaveCount(0);
	await expect(page.getByRole('button', { name: /Transférer|Tout récupérer/ })).toHaveCount(0);
});
