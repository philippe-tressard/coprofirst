/*
 *  **Le locataire d'un bail en main d'un badge** — Espace CS › Badges & TC (#3958).
 *
 *  « En main » ne proposait que des comptes : le locataire saisi dans « Baux » sans compte
 *  n'y figurait pas. Il y est par son bail ; un locataire inscrit y est une seule fois ; un
 *  lot choisi ne propose que le sien, et un bail terminé n'y est plus. Le serveur garde les
 *  mêmes règles (`test_acces_passation.py`) ; ceci tient l'écran et ce qui part.
 *
 *  Personnes, comptes et lots fictifs.
 */
import type { Page, Request } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { enregistrerUneFois, nouvelAccesAvecPorteur, PORTEUR } from './parc-acces';

const bail = (id: number, lot_id: number, nom: string, plus = {}) => ({
	id,
	lot_id,
	statut: 'actif',
	locataire_id: null,
	locataire_nom_affiche: nom,
	...plus,
});
const BAUX = [
	bail(31, 7, 'Odile MERCIER'),
	bail(32, 8, PORTEUR.nom_affiche, { locataire_id: PORTEUR.id }),
	bail(33, 7, 'Paul ANCIEN', { statut: 'termine' }),
];
const LOTS = [
	{ id: 7, libelle: 'Appartement 12', type: 'appartement', coproprietaire: 'FAURE Luc' },
	{ id: 8, libelle: 'Appartement 14', type: 'appartement', coproprietaire: 'FAURE Luc' },
];
const donnees = (chemin: string) => {
	if (chemin === '/api/acces/admin/imports-lots') return LOTS;
	if (chemin === '/api/bailleur/baux-du-conseil') return BAUX;
};
const enMain = (page: Page) => page.getByRole('combobox').filter({ hasText: 'personne de connu' });

test('un locataire sans compte se choisit par son bail, qui part au serveur', async ({ page }) => {
	const ecritures = await nouvelAccesAvecPorteur(page, 'V-0091', donnees, 'bail:32');
	//  Inscrit et locataire : proposé une fois, par son bail.
	await expect(enMain(page).locator('option', { hasText: PORTEUR.nom_affiche })).toHaveCount(1);
	await expect(enMain(page).locator('option', { hasText: 'ANCIEN' })).toHaveCount(0);

	//  L'autre lot : le locataire du premier n'y est plus, ni proposé, ni retenu.
	await page.getByRole('combobox').filter({ hasText: 'aucun lot' }).selectOption('7');
	await expect(enMain(page)).toHaveValue('');
	await enMain(page).selectOption({ label: 'Odile MERCIER — Appartement 12' });

	expect(await enregistrerUneFois(page, ecritures)).toMatchObject({
		lot_id: 7,
		bail_id: 31,
		porteur_id: null,
	});
});

test('en correction, le locataire se relit ; « personne » le lui reprend', async ({ page }) => {
	const corrections: Request[] = [];
	page.on('request', (r) => {
		if (r.url().includes('/api/acces/admin/vigik/') && r.method() === 'PATCH') corrections.push(r);
	});
	await simulerApi(page, (chemin) =>
		chemin === '/api/acces/admin/vigiks'
			? [
					{
						id: 5,
						code: 'V-0005',
						statut: 'actif',
						chez_locataire: true,
						bail_id: 31,
						locataire_nom: 'Odile MERCIER',
						lot_id: 7,
						lot_libelle: 'Appartement 12',
						perimetre_cible: [],
						perimetre_libelle: '',
						porteur_nom: 'Luc FAURE',
						porteur_id: null,
						porteur_rang: 0,
						porteur_cle: 'compte:1',
						porteur_sans_compte: true,
						prestataire_id: null,
						exception_cs: false,
						cree_le: '2026-11-02T08:00:00',
					},
				]
			: donnees(chemin),
	);
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	await expect(page.getByText(/Chez le locataire\s—\sOdile MERCIER/)).toBeVisible();
	await page.getByRole('button', { name: 'Corriger cet accès' }).click();
	await expect(enMain(page)).toHaveValue('bail:31');
	await enMain(page).selectOption('');
	expect(await enregistrerUneFois(page, corrections)).toMatchObject({ bail_id: 0, porteur_id: 0 });
});
