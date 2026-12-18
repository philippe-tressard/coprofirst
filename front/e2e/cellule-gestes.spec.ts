/*
 *  **Le filet d'une ligne passe sous le crayon et la corbeille** — Espace CS ›
 *  Badges & TC (#3695).
 *
 *  La cellule des gestes portait `display: flex` : elle n'était plus une cellule,
 *  ne prenait plus la hauteur de sa ligne, et son filet se dessinait plus haut que
 *  celui des autres colonnes dès qu'une ligne tenait sur deux. La spec donne à la
 *  ligne un contenu qui passe à la ligne, puis compare le bas de la cellule des
 *  gestes à celui de sa ligne. `lint:cellules` refuse la forme ; ceci tient l'effet.
 *
 *  Codes, lots et porteur fictifs.
 */
import type { AccesAdmin } from '../src/lib/api/acces';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const BADGE: AccesAdmin = {
	id: 7,
	code: 'V-0007',
	statut: 'actif',
	chez_locataire: true,
	bail_id: null,
	lot_id: 31,
	perimetre_cible: ['bat:1', 'bat:2', 'bat:3'],
	perimetre_libelle: 'Parking résidence › Portail privé · AFUL › Portail public',
	lot_libelle: 'Appartement 931',
	cree_le: '2026-11-02T08:00:00',
	porteur_nom: 'Porteur fictif au libellé long',
	porteur_id: 12,
	porteur_rang: 0,
	porteur_sans_compte: false,
	modifie_le: '2026-12-17T09:30:00',
};

test('la cellule des gestes a la hauteur de sa ligne', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/vigiks') return [BADGE];
	});
	await page.setViewportSize({ width: 1100, height: 900 });
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);

	const gestes = page.locator('td.bc-gestes').first();
	await expect(gestes).toBeVisible();
	//  Le bas de la cellule et celui de sa ligne, au pixel près : le filet est continu.
	await expect
		.poll(() =>
			gestes.evaluate((td) => {
				const ligne = td.closest('tr')!.getBoundingClientRect();
				const cellule = td.getBoundingClientRect();
				return {
					haute: ligne.height > 60,
					ecart: Math.round(Math.abs(ligne.bottom - cellule.bottom)),
				};
			}),
		)
		.toEqual({ haute: true, ecart: 0 });
});
