/*
 *  **Espace CS : deux locataires sur un même lot, et ceux qui s'y sont suivis (#4323).** Le conseil
 *  lit l'hypothèse, dit « même foyer » ou enregistre le départ de celui qui est parti ; ce qui part
 *  désigne les deux par leur référence, jamais par leur nom.
 */
import type { Page } from '@playwright/test';
import type { LocatairesDuLot, SecondLocataire } from '../src/lib/api/locataires';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';

const ANCIEN: SecondLocataire['ancien'] = {
	ref: 'compte:7',
	nom_affiche: 'Luc DURAND',
	arrive_le: null,
	inscrit_le: '2024-03-02',
	a_valider: false,
	lots: ['Appartement 12', 'Cave 40'],
};
const CAS: SecondLocataire = {
	ancien: ANCIEN,
	nouveau: {
		...ANCIEN,
		ref: 'compte:9',
		nom_affiche: 'Zoé MARTIN',
		arrive_le: '2026-12-01',
		inscrit_le: '2026-12-03',
		lots: ['Appartement 12'],
	},
	hypothese: 'remplacement',
	lots: ['Appartement 12'],
	proprietaire: 'Paul LEROY',
	rattache: true,
	rattache_a_la_validation: false,
	a_decider: true,
	decide_le: null,
	decide_par: null,
};
const A_VALIDER: SecondLocataire = {
	...CAS,
	nouveau: { ...CAS.nouveau, ref: 'compte:11', nom_affiche: 'Alice DUPONT', a_valider: true },
	hypothese: 'a_confirmer',
	rattache: false,
};
const FOYER: SecondLocataire = {
	...CAS,
	hypothese: 'meme_foyer',
	a_decider: false,
	decide_le: '2026-12-28T09:00:00',
	decide_par: 'Jean FAURE',
};

async function ouvrir(page: Page, envois: unknown[], cas: SecondLocataire[]) {
	await page.clock.setFixedTime(new Date('2026-12-29T10:00:00Z'));
	await simulerApi(page);
	await page.route(/\/api\/admin\/seconds-locataires/, (route) => {
		const requete = route.request();
		if (requete.method() === 'GET') return route.fulfill({ json: cas });
		const chemin = new URL(requete.url()).pathname;
		envois.push([chemin, requete.postDataJSON()]);
		return route.fulfill({ json: chemin.endsWith('/meme-foyer') ? [FOYER] : [] });
	});
	await page.goto('/espace-cs');
	await attendreHydratation(page);
}

const laSection = (page: Page) =>
	page.locator('section', {
		has: page.getByRole('heading', { name: 'Deux locataires sur un même lot' }),
	});

test('le conseil confirme un même foyer', async ({ page }) => {
	const envois: unknown[] = [];
	await ouvrir(page, envois, [CAS, A_VALIDER]);
	const section = laSection(page);
	const carte = section.locator('.carte-decision').first();
	await expect(carte).toContainText('Appartement 12 · Propriétaire : Paul LEROY');
	await expect(carte).toContainText('Luc DURAND · compte créé le 2 mars 2024');
	await expect(carte).toContainText('Zoé MARTIN · arrivée le 1 déc. 2026');
	await expect(carte).toContainText('Remplacement probable');
	//  Un compte que personne n'a encore validé : ce qu'il faut faire, et aucun geste.
	const enAttente = section.locator('.carte-decision', { hasText: 'Alice DUPONT' });
	await expect(enAttente).toContainText('Validez d’abord son compte');
	await expect(enAttente.getByRole('button')).toHaveCount(0);

	await carte.getByRole('button', { name: 'Même foyer' }).click();
	await expect(section).toContainText('Rien à confirmer.');
	expect(envois).toEqual([
		['/api/admin/seconds-locataires/meme-foyer', { ancien: 'compte:7', nouveau: 'compte:9' }],
	]);
	await section.getByRole('button', { name: /Mêmes foyers/ }).click();
	const foyer = section.locator('.carte-decision');
	await expect(foyer).toContainText('confirmé le 28 déc. 2026 par Jean FAURE');
	await expect(foyer.getByRole('button', { name: 'Enregistrer un départ' })).toBeVisible();
});

test('le conseil enregistre le départ de l’ancien locataire', async ({ page }) => {
	const envois: unknown[] = [];
	await ouvrir(page, envois, [CAS]);
	const carte = laSection(page).locator('.carte-decision');
	await carte.getByRole('button', { name: 'Enregistrer un départ' }).click();
	//  L'ancien est proposé, avec tout ce qu'il rend ; l'autre se choisit.
	await expect(carte.getByRole('radio', { name: 'Luc DURAND' })).toBeChecked();
	await expect(carte).toContainText('Lots rendus : Appartement 12, Cave 40.');
	await expect(carte.getByLabel('Date du départ')).toHaveValue('2026-12-29');
	await carte.getByLabel('Date du départ').fill('2026-11-30');
	await carte.getByRole('button', { name: 'Enregistrer le départ' }).click();
	await expect(laSection(page)).toHaveCount(0);
	expect(envois).toEqual([
		[
			'/api/admin/seconds-locataires/depart',
			{ ancien: 'compte:7', nouveau: 'compte:9', parti: 'compte:7', date_sortie: '2026-11-30' },
		],
	]);
});

test('un compte validé puis un départ relisent les blocs qui en dépendent', async ({ page }) => {
	let valide = false;
	let parti = false;
	const comptes = [
		{ id: 11, nom_affiche: 'Alice DUPONT', statut: 'locataire', cree_le: '2026-12-03T09:00:00' },
	];
	await page.clock.setFixedTime(new Date('2026-12-29T10:00:00Z'));
	await simulerApi(page);
	await page.route(/\/api\/admin\/comptes-en-attente/, (route) =>
		route.fulfill({ json: valide ? [] : comptes }),
	);
	await page.route(/\/api\/admin\/comptes\/11\/traiter/, (route) => {
		valide = true;
		return route.fulfill({ json: {} });
	});
	await page.route(/\/api\/admin\/seconds-locataires/, (route) => {
		if (route.request().method() === 'POST') parti = true;
		const nouveau = { ...A_VALIDER.nouveau, a_valider: !valide };
		return route.fulfill({ json: parti ? [] : [{ ...A_VALIDER, nouveau }] });
	});
	let lectures = 0;
	await page.route(/\/api\/admin\/departs/, (route) => {
		lectures += 1;
		return route.fulfill({ json: [] });
	});
	await page.goto('/espace-cs');
	await attendreHydratation(page);
	const carte = laSection(page).locator('.carte-decision');
	await expect(carte).toContainText('Validez d’abord son compte');
	//  Rejeter passe par le même retrait de la file que valider, sans formulaire.
	await page.getByRole('button', { name: '✗ Rejeter' }).click();
	await carte.getByRole('button', { name: 'Enregistrer un départ' }).click();
	await expect.poll(() => lectures).toBe(1);
	await carte.getByRole('button', { name: 'Enregistrer le départ' }).click();
	await expect.poll(() => lectures).toBe(2);
});

test('les locataires successifs d’un lot se lisent aux Archives des baux', async ({ page }) => {
	await simulerApi(page);
	const lot: LocatairesDuLot = {
		lot_id: 12,
		lot_nom: 'Appartement 12',
		locataires: [
			{ nom_affiche: 'Zoé MARTIN', depuis: '2026-12-01', jusqu_au: null, en_place: true },
			{ nom_affiche: 'Luc DURAND', depuis: null, jusqu_au: '2026-11-30', en_place: false },
		],
	};
	await page.route(/\/api\/admin\/locataires-successifs/, (route) =>
		route.fulfill({ json: [lot] }),
	);
	await page.goto('/espace-cs/baux/archives');
	await attendreHydratation(page);
	await page.getByRole('button', { name: /Locataires successifs, par lot/ }).click();
	const lignes = page.locator('.historique-range li');
	await expect(lignes).toHaveText([
		'Zoé MARTIN · depuis le 01/12/2026',
		'Luc DURAND · jusqu’au 30/11/2026',
	]);
});

for (const [cas, dit] of [
	['le conseil répond ensuite', 'répondez ensuite dans « Deux locataires sur un même lot »'],
	['la validation le lui donne', null],
	['un logement libre', undefined],
] as const) {
	test(`à la validation du compte, le conseil lit qui est déjà là : ${cas} @mise-en-page`, async ({
		page,
	}) => {
		//  L'hypothèse n'y change rien : la carte lit ce que le serveur dit de la validation.
		const second = { ...A_VALIDER, rattache_a_la_validation: dit === null };
		const compte = { ...MEMBRE_CS, id: 11, nom_affiche: 'Alice DUPONT', statut: 'locataire' };
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/admin/comptes-en-attente') return [compte];
			//  Le cas d'un autre compte ne se dit pas ici.
			if (chemin === '/api/admin/seconds-locataires')
				return dit === undefined ? [CAS] : [CAS, second];
		});
		await page.goto('/espace-cs');
		await attendreHydratation(page);
		await page
			.locator('.pending-row', { hasText: 'Alice DUPONT' })
			.getByRole('button', { name: /Approuver/ })
			.click();
		const carte = page.locator('.pending-form');
		await expect(carte.getByText('Nouvel Arrivant')).toBeVisible();
		if (dit === undefined) return expect(carte).not.toContainText('déjà loué');
		await expect(carte).toContainText('Logement déjà loué à Luc DURAND (Appartement 12).');
		if (dit) await expect(carte).toContainText(dit);
		else await expect(carte).not.toContainText('répondez ensuite');
		await attendreSansDefilementHorizontal(page);
	});
}
