/*
 *  **Le badge confié à une personne extérieure** — Espace CS › Badges & TC (#3777).
 *
 *  L'infirmière, le proche, l'artisan venu chez un résident : ni compte ni fiche du
 *  carnet. Le conseil choisit « Détenu par : Une personne extérieure », garde le LOT
 *  (le badge lui appartient) et saisit fonction et nom ; ce qui part au serveur porte le
 *  lot et la personne, sans porteur — même choisi avant de changer de détenteur
 *  (`corpsDeSaisie`). Le serveur refuserait deux mains à la fois
 *  (`test_acces_personne_exterieure.py`) ; ceci tient l'écran.
 *
 *  Le copropriétaire du lot fait le même geste depuis Mes lots & accès : « Confier »,
 *  offert seulement quand le serveur le dit permis (`peut_confier`).
 *
 *  Personne, compte et lot fictifs.
 */
import type { Request } from '@playwright/test';
import type { AccesPorteur } from '../src/lib/api/acces';
import { attendreHydratation, expect, simulerApi, test } from './aides';

test('Badges & TC : un badge confié à une personne extérieure part avec son lot, sans porteur', async ({
	page,
}) => {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().includes('/api/acces/admin/vigik') && r.method() === 'POST') ecritures.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/imports-lots')
			return [
				{ id: 7, libelle: 'Appartement 12', type: 'appartement', coproprietaire: 'FAURE Luc' },
			];
		if (chemin === '/api/admin/utilisateurs') return [{ id: 12, nom_affiche: 'Camille Exemple' }];
		return undefined;
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);

	await page.getByRole('button', { name: 'Enregistrer un accès' }).click();
	await page.locator('#acces-code').fill('V-0077');
	await page.getByRole('combobox').filter({ hasText: 'aucun lot' }).selectOption('7');
	//  Un porteur choisi d'abord, puis le détenteur changé : il ne part pas.
	await page.getByRole('combobox').filter({ hasText: 'personne de connu' }).selectOption('12');
	await page.getByRole('button', { name: 'Une personne extérieure' }).click();

	const enregistrer = page.getByRole('button', { name: 'Enregistrer', exact: true });
	await page.locator('#acces-personne-fonction').fill('Infirmière');
	//  Sans nom, la saisie est incomplète.
	await expect(enregistrer).toBeDisabled();
	await page.locator('#acces-personne-nom').fill('Odile MERCIER');
	await enregistrer.click();

	await expect.poll(() => ecritures.length).toBe(1);
	expect(ecritures[0].postDataJSON()).toMatchObject({
		code: 'V-0077',
		lot_id: 7,
		porteur_id: null,
		prestataire_id: null,
		personne_exterieure: { fonction: 'Infirmière', nom: 'Odile MERCIER' },
	});
});

const MON_BADGE: AccesPorteur = {
	id: 8,
	code: 'V-0008',
	statut: 'actif',
	chez_locataire: false,
	bail_id: null,
	lot_id: 31,
	perimetre_cible: [],
	perimetre_libelle: '',
	lot_libelle: 'Appartement 931',
	cree_le: '2026-11-02T08:00:00',
	personne_exterieure: null,
	peut_confier: true,
};

test('Mes lots & accès : le copropriétaire confie le badge du lot à une personne extérieure', async ({
	page,
}) => {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().includes('/personne-exterieure') && r.method() === 'PUT') ecritures.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks') return [MON_BADGE];
		if (chemin.endsWith('/personne-exterieure')) return {};
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);

	await page.getByRole('button', { name: 'Confier', exact: true }).click();
	await page.locator('#confier-vigik-8-fonction').fill('Aide à domicile');
	await page.locator('#confier-vigik-8-nom').fill('Luc FAURE');
	await page.locator('#confier-vigik-8-telephone').fill('01 23 45 67 89');
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();

	await expect.poll(() => ecritures.length).toBe(1);
	expect(new URL(ecritures[0].url()).pathname).toBe('/api/acces/vigik/8/personne-exterieure');
	expect(ecritures[0].postDataJSON()).toMatchObject({
		fonction: 'Aide à domicile',
		nom: 'Luc FAURE',
		telephone: '01 23 45 67 89',
	});
});

test('Mes lots & accès : sans le droit servi, « Confier » ne s’offre pas', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks') return [{ ...MON_BADGE, peut_confier: false }];
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);
	await expect(page.getByText('V-0008')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Confier', exact: true })).toHaveCount(0);
});
