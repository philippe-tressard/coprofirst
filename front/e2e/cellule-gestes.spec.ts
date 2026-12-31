/*
 *  **Le filet d'une ligne passe sous le crayon et la corbeille** — Espace CS ›
 *  Badges & TC (#3695).
 *
 *  La cellule des gestes portait `display: flex` : elle n'était plus une cellule,
 *  ne prenait plus la hauteur de sa ligne, et son filet se dessinait plus haut que
 *  celui des autres colonnes dès qu'une ligne tenait sur deux. La spec donne à la
 *  ligne un contenu qui passe à la ligne, puis compare le bas de la cellule des
 *  gestes à celui de sa ligne. `lint:cellules` refuse la forme ; ceci tient l'effet.
 *  Mes lots & accès portait la même cellule (« Signaler perdu ») : même mesure.
 *
 *  Codes, lots et porteur fictifs.
 */
import type { Locator, Page } from '@playwright/test';
import type { AccesAdmin, AccesPorteur } from '../src/lib/api/acces';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const MON_BADGE: AccesPorteur = {
	id: 8,
	code: 'V-0008',
	statut: 'actif',
	chez_locataire: false,
	bail_id: null,
	lot_id: 31,
	perimetre_cible: ['bat:1', 'bat:2', 'bat:3'],
	perimetre_libelle: 'Parking résidence › Portail privé · AFUL › Portail public › Bâtiment 3',
	lot_libelle: 'Appartement 931',
	cree_le: '2026-11-02T08:00:00',
	personne_exterieure: null,
	peut_confier: false,
	note_occupant: null,
	modifie_le: null,
};

const BADGE: AccesAdmin = {
	id: 7,
	code: 'V-0007',
	statut: 'actif',
	chez_locataire: true,
	locataire_nom: null,
	bail_id: null,
	lot_id: 31,
	perimetre_cible: ['bat:1', 'bat:2', 'bat:3'],
	perimetre_libelle: 'Parking résidence › Portail privé · AFUL › Portail public',
	lot_libelle: 'Appartement 931',
	cree_le: '2026-11-02T08:00:00',
	personne_exterieure: null,
	peut_confier: false,
	porteur_nom: 'Jean-Baptiste MARTIN-LEROY',
	porteur_id: 12,
	porteur_rang: 0,
	porteur_cle: 'compte:1',
	porteur_sans_compte: false,
	prestataire_id: null,
	modifie_le: '2026-12-17T09:30:00',
	modifie_par_nom: 'Jean-Baptiste MARTIN-LEROY',
	exception_cs: false,
	commentaire: null,
	note_occupant: null,
};

/**  Le bas de la cellule et celui de sa ligne, au pixel près : le filet est continu.
 *   `haute` prouve que la ligne passe bien sur plusieurs hauteurs de texte. */
async function attendreFiletContinu(cellule: Locator) {
	await expect(cellule).toBeVisible();
	await expect
		.poll(() =>
			cellule.evaluate((td) => {
				const ligne = td.closest('tr')!.getBoundingClientRect();
				const bas = td.getBoundingClientRect().bottom;
				return { haute: ligne.height > 60, ecart: Math.round(Math.abs(ligne.bottom - bas)) };
			}),
		)
		.toEqual({ haute: true, ecart: 0 });
}

/**  Le parc « Badges & TC » du conseil, avec le badge de démonstration. */
async function ouvrirLeParc(page: Page) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/vigiks') return [BADGE];
	});
	await page.setViewportSize({ width: 1100, height: 900 });
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
}

test('Badges & TC : la cellule des gestes a la hauteur de sa ligne', async ({ page }) => {
	await ouvrirLeParc(page);
	await attendreFiletContinu(page.locator('td.bc-gestes').first());
});

test('Badges & TC : triées par lot, les places suivent leur numéro (#3975)', async ({ page }) => {
	const places = [
		'Parking 10 (lot\u00a0450)',
		'Parking 50 (lot\u00a0490)',
		'Parking 2 (lot\u00a0442)',
	];
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/vigiks')
			return places.map((lot_libelle, i) => ({
				...BADGE,
				id: 20 + i,
				code: `V-2${i}`,
				lot_libelle,
			}));
	});
	await page.setViewportSize({ width: 1100, height: 900 });
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	await page.getByRole('columnheader', { name: 'Lot' }).getByRole('button').click();
	await expect(page.locator('tbody tr').filter({ hasText: /\(lot\s\d+\)/ })).toContainText([
		'Parking 2 (lot 442)',
		'Parking 10 (lot 450)',
		'Parking 50 (lot 490)',
	]);
});

test('Badges & TC : la date « Modifié » dit qui, au toucher comme au clic (18/12/2026)', async ({
	page,
}) => {
	await ouvrirLeParc(page);
	const date = page.locator('td.bc-date').getByRole('button');
	await expect(date).toHaveAccessibleName(/Modifié le .* par Jean-Baptiste MARTIN-LEROY/);
	await date.click();
	await expect(page.locator('td.bc-date')).toContainText('par Jean-Baptiste MARTIN-LEROY');
});

//  La date dont l'auteur est connu vit dans le bouton d'`Infobulle` : sans taille
//  héritée, il gardait celle du navigateur (13,33 px), et deux dates de la même
//  colonne se lisaient en deux tailles (26/12/2026).
test('Badges & TC : la date « Modifié » a la même taille, auteur connu ou non @mise-en-page', async ({
	page,
}) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/vigiks')
			return [BADGE, { ...BADGE, id: 9, code: 'V-0009', modifie_par_nom: null }];
	});
	await page.setViewportSize({ width: 1100, height: 900 });
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);

	const dates = page.locator('td.bc-date time');
	await expect(dates).toHaveCount(2);
	await expect(page.locator('td.bc-date button time')).toHaveCount(1);
	await expect
		.poll(() =>
			dates.evaluateAll((liste) =>
				liste.map(
					(d) => getComputedStyle(d).fontSize === getComputedStyle(d.closest('td')!).fontSize,
				),
			),
		)
		.toEqual([true, true]);
});

test('Mes lots & accès : la cellule « Signaler perdu » a la hauteur de sa ligne', async ({
	page,
}) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks') return [MON_BADGE];
	});
	await page.setViewportSize({ width: 900, height: 900 });
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);
	await attendreFiletContinu(page.locator('td:has(> .mes-acces-actions)').first());
});
