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
import type { AccesAdmin, AccesPorteur, PersonneExterieure } from '../src/lib/api/acces';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { nouvelAccesAvecPorteur } from './parc-acces';

test('Badges & TC : un badge confié à une personne extérieure part avec son lot, sans porteur', async ({
	page,
}) => {
	//  Un porteur choisi d'abord, puis le détenteur changé : il ne part pas.
	const ecritures = await nouvelAccesAvecPorteur(page, 'V-0077', (chemin) =>
		chemin === '/api/acces/admin/imports-lots'
			? [{ id: 7, libelle: 'Appartement 12', type: 'appartement', coproprietaire: 'FAURE Luc' }]
			: undefined,
	);
	await page.getByRole('combobox').filter({ hasText: 'aucun lot' }).selectOption('7');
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
	note_occupant: null,
	modifie_le: null,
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

const INFIRMIERE: PersonneExterieure = {
	id: 3,
	fonction: 'Infirmière',
	nom: 'Odile MERCIER',
	telephone: '01 23 45 67 89',
	courriel: null,
};

test('Mes lots & accès : la personne extérieure se lit, et « Reprendre » efface sa fiche', async ({
	page,
}) => {
	const reprises: Request[] = [];
	page.on('request', (r) => {
		if (r.url().endsWith('/api/acces/vigik/8/personne-exterieure') && r.method() === 'DELETE')
			reprises.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks')
			return [{ ...MON_BADGE, personne_exterieure: INFIRMIERE }];
		if (chemin.endsWith('/personne-exterieure')) return {};
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);

	await expect(page.getByText('Odile MERCIER')).toBeVisible();
	await expect(page.getByRole('link', { name: '01 23 45 67 89' })).toHaveAttribute('href', /^tel:/);
	await expect(page.getByRole('button', { name: 'Modifier la personne' })).toBeVisible();
	await page.getByRole('button', { name: 'Reprendre', exact: true }).click();
	await page.getByRole('dialog').getByRole('button', { name: 'Confirmer' }).click();
	await expect.poll(() => reprises.length).toBe(1);
});

test('Mes lots & accès : confié avant la vente, le badge se lit sans la personne et se confie à une autre', async ({
	page,
}) => {
	const nomTu = 'nom connu du conseil syndical';
	const neutre: PersonneExterieure = {
		id: 3,
		fonction: 'Confié avant la vente',
		nom: nomTu,
		telephone: null,
		courriel: null,
		masquee: true,
	};
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks') return [{ ...MON_BADGE, personne_exterieure: neutre }];
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);

	await expect(
		page.getByText('Confié avant la vente — nom connu du conseil syndical'),
	).toBeVisible();
	await expect(page.getByRole('button', { name: 'Reprendre', exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Modifier la personne' })).toHaveCount(0);
	//  Le libellé neutre n'entre pas dans la saisie.
	await page.getByRole('button', { name: 'Confier', exact: true }).click();
	await expect(page.locator('#confier-vigik-8-fonction')).toHaveValue('');
	await expect(page.locator('#confier-vigik-8-nom')).toHaveValue('');
});

const BADGE_CONFIE: AccesAdmin = {
	...MON_BADGE,
	personne_exterieure: INFIRMIERE,
	porteur_nom: '',
	porteur_id: null,
	porteur_rang: 0,
	porteur_cle: 'compte:1',
	porteur_sans_compte: false,
	locataire_nom: null,
	prestataire_id: null,
	modifie_le: '2026-12-20T09:30:00',
	modifie_par_nom: 'Camille Exemple',
	exception_cs: false,
	commentaire: null,
};

test('Badges & TC : la personne se lit dans la colonne Porteur, et rendre le badge au lot efface sa fiche', async ({
	page,
}) => {
	const corrections: Request[] = [];
	page.on('request', (r) => {
		if (r.url().endsWith('/api/acces/admin/vigik/8') && r.method() === 'PATCH') corrections.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/vigiks') return [BADGE_CONFIE];
		if (chemin === '/api/acces/admin/imports-lots')
			return [{ id: 31, libelle: 'Appartement 931', type: 'appartement', coproprietaire: null }];
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);

	await expect(page.locator('table').getByText('Odile MERCIER')).toBeVisible();
	await page.getByRole('button', { name: 'Corriger cet accès' }).click();
	await expect(page.locator('#acces-personne-nom')).toHaveValue('Odile MERCIER');
	await page.getByRole('button', { name: 'Un lot ou un résident', exact: true }).click();
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();

	await expect.poll(() => corrections.length).toBe(1);
	expect(corrections[0].postDataJSON()).toMatchObject({
		lot_id: 31,
		personne_exterieure: null,
		sans_personne_exterieure: true,
	});
});

test('Mes lots & accès : chaque geste sur un accès dit son effet au survol', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks')
			return [{ ...MON_BADGE, personne_exterieure: INFIRMIERE }];
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);

	for (const [nom, aide] of [
		['Signaler perdu', 'Passer cet accès au statut « Perdu »'],
		['Modifier la personne', 'Noter la personne extérieure (aidant, proche) qui a cet accès'],
		['Reprendre', 'La personne a rendu l’accès : sa fiche est effacée'],
	])
		await expect(page.getByRole('button', { name: nom, exact: true })).toHaveAttribute(
			'title',
			aide,
		);
});
