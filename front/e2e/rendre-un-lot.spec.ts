/*
 *  **Un lot non remis se rend, et le bailleur le retire** (#4055, arbitrage n° 115).
 *
 *  Le locataire rend un lot loué avec ou sans bail, un motif à l'appui ; ce qu'il peut
 *  rendre est dit par l'API. Le bailleur voit un locataire rattaché sans bail, et le retire.
 *  Chacun laisse un commentaire daté. La règle elle-même : `api/tests/test_retour_lot.py`.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { BAIL, BAILLEUR } from './bail-donnees';
import { attendreSansDefilementHorizontal } from './defilement';
import { lot } from './lot-donnees';
import type {
	GesteBail,
	LocataireSansBail,
	LotARendre,
	LotSansBail,
} from '../src/lib/api/bailleur';

const LOCATAIRE = {
	...BAILLEUR,
	id: 55,
	statut: 'locataire',
	role: 'résident',
	roles: ['résident'],
};
const LOGEMENT = lot({ id: 1, numero: '12', type_lien: 'locataire' });
const PARKING = lot({
	id: 2,
	numero: '490',
	type: 'parking',
	type_lien: 'locataire',
	nom_du_lot: 'Parking 50 (lot\u00a0490)',
});
const LOCATION = {
	...BAIL,
	id: 1,
	lot_id: 1,
	lot_nom: 'Logement 321 (lot\u00a012)',
	lot_batiment_situation: 'Bât. 2',
	bailleur_cle: 'compte:7',
	bailleur_nom_affiche: 'Jean BAILLEUR',
	objets: [],
	acces: [],
};
const RENDU: GesteBail = {
	texte: 'Lot rendu par le locataire',
	commentaire: 'Aucune télécommande reçue',
	precisions: ['Motif : lot jamais remis au locataire'],
	auteur: 'Paul DURAND',
	le: '2026-12-20T10:00:00',
};
const HISTORIQUE: LotSansBail = {
	cle: '2:55',
	lot_id: 2,
	lot_nom: 'Parking 50 (lot\u00a0490)',
	locataire: 'Paul DURAND',
	le: RENDU.le,
	historique: [RENDU],
};
const SEUL_LOGEMENT = 'C’est votre seul logement';
const REATTRIBUE = 'Ce lot vous a été réattribué après que vous l’avez rendu';

const ecriture = (page: Page, fin: string) =>
	page.waitForRequest((r) => r.method() === 'POST' && r.url().endsWith(fin));

async function ouvrirLocataire(page: Page, aRendre: LotARendre[]) {
	let rendu = false;
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return LOCATAIRE;
		if (chemin === '/api/lots/mes-lots') return rendu ? [LOGEMENT] : [LOGEMENT, PARKING];
		if (chemin === '/api/bailleur/mes-locations') return [LOCATION];
		if (chemin === '/api/bailleur/mes-lots-a-rendre') return rendu ? [] : aRendre;
		if (chemin === '/api/bailleur/mes-lots-rendus') return rendu ? [HISTORIQUE] : [];
		if (chemin === '/api/bailleur/mes-lots-loues/2/rendre') {
			rendu = true;
			return {};
		}
	});
	await page.goto('/mon-lot');
	await attendreHydratation(page);
}

test('le parking loué sans bail se lit à côté du bail, et se rend avec un motif', async ({
	page,
}) => {
	await ouvrirLocataire(page, [
		{ lot_id: 1, bail_id: 1, peut_rendre: false, refus: SEUL_LOGEMENT },
		{ lot_id: 2, bail_id: null, peut_rendre: true, refus: null },
	]);
	//  Le seul logement ne se rend pas, et l'écran dit pourquoi.
	const logement = page.locator('.bloc-bail');
	await expect(logement).toContainText(SEUL_LOGEMENT);
	await expect(logement.getByRole('button', { name: 'Rendre ce lot' })).toHaveCount(0);
	const carte = page.locator('.carte-lot').filter({ hasText: 'Parking 50' });
	await carte.getByRole('button', { name: 'Rendre ce lot' }).click();
	const geste = carte.locator('.geste');
	await expect(geste).toContainText('Il ne se modifie pas');

	//  Sans motif, rien ne part.
	await geste.getByRole('button', { name: 'Rendre ce lot' }).click();
	await expect(page.getByText('Choisissez un motif')).toBeVisible();

	await geste.getByText('Ce lot ne m’a pas été remis').click();
	await geste.getByRole('textbox').fill(' Aucune télécommande reçue ');
	const envoi = ecriture(page, '/api/bailleur/mes-lots-loues/2/rendre');
	await geste.getByRole('button', { name: 'Rendre ce lot' }).click();
	expect((await envoi).postDataJSON()).toEqual({
		motif: 'jamais_remis',
		commentaire: 'Aucune télécommande reçue',
	});
	await expect(carte).toHaveCount(0);
	await page.getByRole('button', { name: /Lots rendus ou retirés/ }).click();
	await expect(page.locator('.historique-range')).toContainText('Aucune télécommande reçue');
});

test('un lot réattribué ne se rend plus : l’écran dit pourquoi', async ({ page }) => {
	await ouvrirLocataire(page, [
		{ lot_id: 1, bail_id: 1, peut_rendre: false, refus: SEUL_LOGEMENT },
		{ lot_id: 2, bail_id: null, peut_rendre: false, refus: REATTRIBUE },
	]);
	const carte = page.locator('.carte-lot').filter({ hasText: 'Parking 50' });
	await expect(carte).toContainText(REATTRIBUE);
	await expect(carte.getByRole('button', { name: 'Rendre ce lot' })).toHaveCount(0);
});

test('un lot sous bail se rend depuis sa carte de bail', async ({ page }) => {
	await ouvrirLocataire(page, [
		{ lot_id: 1, bail_id: 1, peut_rendre: true, refus: null },
		{ lot_id: 2, bail_id: null, peut_rendre: true, refus: null },
	]);
	const bloc = page.locator('.bloc-bail');
	await bloc.getByRole('button', { name: 'Rendre ce lot' }).click();
	await expect(bloc.locator('.geste')).toContainText('il en est averti');
});

test('un seul lot loué : ni geste, ni explication', async ({ page }) => {
	const refus = 'C’est votre seul lot';
	await ouvrirLocataire(page, [{ lot_id: 1, bail_id: 1, peut_rendre: false, refus }]);
	await expect(page.locator('.bloc-bail')).toHaveCount(1);
	await expect(page.getByRole('button', { name: 'Rendre ce lot' })).toHaveCount(0);
	await expect(page.getByText(refus)).toHaveCount(0);
});

test('un commentaire part, et l’historique s’ouvre dessus', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return LOCATAIRE;
		if (chemin === '/api/lots/mes-lots') return [LOGEMENT];
		if (chemin === '/api/bailleur/mes-locations') return [LOCATION];
		if (chemin === '/api/bailleur/mes-locations/1/historique') return [RENDU];
	});
	await page.goto('/mon-lot');
	await attendreHydratation(page);
	const bloc = page.locator('.bloc-bail');
	await bloc.getByRole('button', { name: 'Ajouter un commentaire' }).click();
	await bloc.getByRole('button', { name: 'Ajouter le commentaire' }).click();
	await expect(page.getByText('Écrivez un commentaire')).toBeVisible();
	await bloc.getByRole('textbox').fill('Clé reçue le 3');
	const envoi = ecriture(page, '/api/bailleur/mes-locations/1/commentaires');
	await bloc.getByRole('button', { name: 'Ajouter le commentaire' }).click();
	expect((await envoi).postDataJSON()).toEqual({ commentaire: 'Clé reçue le 3' });
	await expect(bloc.locator('.commentaire')).toHaveText('Aucune télécommande reçue');
});

test('le bailleur voit le locataire sans bail, et le retire', async ({ page }) => {
	let retire = false;
	const rattache: LocataireSansBail = {
		lot_id: 2,
		lot_nom: PARKING.nom_du_lot,
		locataire_id: 55,
		locataire_nom_affiche: 'Paul DURAND',
	};
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return BAILLEUR;
		if (chemin === '/api/lots/mes-lots')
			return [LOGEMENT, PARKING].map((l) => ({ ...l, type_lien: 'propriétaire' }));
		if (chemin === '/api/bailleur/mes-baux') return [BAIL];
		if (chemin === '/api/bailleur/locataires-sans-bail') return retire ? [] : [rattache];
		if (chemin === '/api/bailleur/lots/2/locataires/55/retirer') {
			retire = true;
			return {};
		}
	});
	await page.goto('/mon-lot');
	await attendreHydratation(page);
	const carte = page.locator('.lot-possede-card').filter({ hasText: 'Parking 50' });
	await expect(carte).toContainText('Occupé');
	await expect(carte).toContainText('Paul DURAND (sans bail)');
	await carte.getByRole('button', { name: 'Retirer' }).click();
	const envoi = ecriture(page, '/api/bailleur/lots/2/locataires/55/retirer');
	await carte.locator('.geste').getByRole('button', { name: 'Retirer' }).click();
	expect((await envoi).postDataJSON()).toEqual({ commentaire: null });
	await expect(carte).toContainText('Vacant');
});

test('ce que le conseil décide sur un lot sans bail se lit de ses trois lecteurs @mise-en-page', async ({
	page,
}) => {
	const texte = 'Second locataire reconnu comme membre du même foyer';
	const geste: GesteBail = { ...RENDU, texte, commentaire: null, precisions: [] };
	const decide = { ...HISTORIQUE, historique: [{ ...geste, auteur: 'Anne CONSEIL' }] };
	const lecteurs: [string, string, boolean, object][] = [
		['/mon-lot/location/archives', 'lots-sans-bail', true, BAILLEUR],
		['/espace-cs/baux/archives', 'lots-sans-bail-du-conseil', true, MEMBRE_CS],
		['/mon-lot', 'mes-lots-sans-bail', false, LOCATAIRE],
	];
	for (const [adresse, route, nomme, moi] of lecteurs) {
		await page.unrouteAll({ behavior: 'wait' });
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/auth/me') return moi;
			if (chemin === '/api/lots/mes-lots') return [PARKING];
			if (chemin === `/api/bailleur/${route}`)
				return [{ ...decide, locataire: nomme ? decide.locataire : null }];
		});
		await page.goto(adresse);
		await attendreHydratation(page);
		await page.getByRole('button', { name: /sans bail : décisions du conseil/ }).click();
		const range = page.locator('.historique-range');
		await expect(range).toContainText(texte);
		await expect(range).toContainText('Anne CONSEIL');
		await expect(range).toContainText('20 déc. 2026');
		await expect(range.getByText('Paul DURAND')).toHaveCount(nomme ? 1 : 0);
		//  Décidé n'est pas rendu : la section voisine n'en dit rien.
		await expect(page.getByRole('button', { name: /Lots rendus ou retirés/ })).toHaveCount(0);
		await attendreSansDefilementHorizontal(page, adresse);
	}
});

test('aux Archives, le bailleur et le conseil lisent le motif', async ({ page }) => {
	for (const [adresse, route] of [
		['/mon-lot/location/archives', '/api/bailleur/lots-rendus'],
		['/espace-cs/baux/archives', '/api/bailleur/lots-rendus-du-conseil'],
	]) {
		await page.unrouteAll({ behavior: 'wait' });
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/auth/me' && adresse.startsWith('/mon-lot')) return BAILLEUR;
			if (chemin === route) return [HISTORIQUE];
		});
		await page.goto(adresse);
		await attendreHydratation(page);
		await page.getByRole('button', { name: /Lots rendus ou retirés/ }).click();
		const range = page.locator('.historique-range');
		await expect(range).toContainText('Paul DURAND');
		await expect(range).toContainText('Motif : lot jamais remis au locataire');
	}
});
