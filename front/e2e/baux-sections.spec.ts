/*
 *  **La liste des baux se cherche et se plie** (#4364, arbitrage n° 133).
 *
 *  Une section par locataire, son bailleur à côté de son nom, un bloc par lot dedans — et un
 *  seul bloc ouvert à chaque étage. Ce qui se vérifie en plus : ce qu'on tapait survit au
 *  repli, la fin d'un bail ne reste pas armée hors de vue, corriger un nom ne referme pas la
 *  section qu'on corrige, et le bailleur ne reçoit ni recherche ni son propre nom. Le nom du
 *  bailleur est servi par l'API : `api/tests/test_bailleur_nomme_au_conseil.py`.
 */
import type { Page } from '@playwright/test';
import type { Bail } from '../src/lib/api/bailleur';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import {
	bandeau,
	BAIL,
	BAILLEUR,
	enregistrerLArrivant,
	ouvrirLaPersonne,
	ouvrirLeLot,
} from './bail-donnees';
import { lot } from './lot-donnees';

const LOTS = [
	lot({ id: 1, numero: '901' }),
	lot({ id: 2, numero: '902', type: 'cave', nom_du_lot: 'Cave 7 (lot\u00a0902)' }),
	lot({ id: 3, numero: '903', type: 'parking', nom_du_lot: 'Parking 12 (lot\u00a0903)' }),
	lot({ id: 4, numero: '904' }),
];
const bail = (id: number, lot_id: number, champs: Partial<Bail>) => ({
	...BAIL,
	id,
	lot_id,
	objets: [],
	...champs,
});
const ALICE = {
	locataire_id: null,
	locataire_nom_affiche: 'Alice MARTIN',
	locataire_cle: 'nom:alice martin',
	locataire_email: 'alice@exemple.test',
	locataire_telephone: '06 11 22 33 44',
};
const ZOE = {
	locataire_id: null,
	locataire_nom_affiche: 'Zoé MOREL',
	locataire_cle: 'nom:zoe morel',
	locataire_email: null,
	bailleur_nom_affiche: '',
};
//  Alice loue trois lots à deux bailleurs ; Zoé un seul, dont personne ne connaît le bailleur.
const BAUX = [
	bail(21, 1, { ...ALICE, bailleur_nom_affiche: 'Hélène DUPRE' }),
	bail(22, 2, { ...ALICE, bailleur_nom_affiche: 'Hélène DUPRE' }),
	bail(23, 3, { ...ALICE, bailleur_nom_affiche: 'Marc LEROY' }),
	bail(24, 4, ZOE),
];

async function ouvrir(page: Page, baux: object[] = BAUX, repondre?: (chemin: string) => unknown) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous') return LOTS;
		if (chemin === '/api/bailleur/baux-du-conseil') return baux;
		return repondre?.(chemin);
	});
	await page.goto('/espace-cs/baux');
	await attendreHydratation(page);
	const cartes = page.locator('.carte-locataire');
	return { cartes, alice: cartes.nth(0), zoe: cartes.nth(1) };
}
//  Par son identifiant : la boîte « Nouveau locataire » a aussi son champ « Recherche ».
const recherche = (page: Page) => page.locator('#baux-recherche');

test('repliée, la liste dit le locataire, son bailleur et ses lots', async ({ page }) => {
	const { cartes, alice, zoe } = await ouvrir(page);
	await expect(cartes).toHaveCount(2);
	await expect(page.locator('.bloc-bail')).toHaveCount(0);
	await expect(alice).toContainText('Alice MARTIN');
	await expect(alice).toContainText('Bailleurs : Hélène DUPRE, Marc LEROY');
	await expect(alice).toContainText('3 lots');
	await expect(zoe).toContainText('Bailleur non renseigné');

	//  Deux bailleurs : chaque lot dit le sien, plié compris.
	await ouvrirLaPersonne(alice);
	const parking = alice.locator('.bloc-bail').filter({ hasText: 'Parking 12' });
	await expect(parking).toContainText('Bailleur : Marc LEROY');
	await expect(alice.locator('.bloc-bail').first()).toContainText('Bailleur : Hélène DUPRE');
});

test('une seule section ouverte, un seul lot ouvert ; un lot unique l’est d’avance', async ({
	page,
}) => {
	const { alice, zoe } = await ouvrir(page);
	const entree = page.getByText('Entrée :');

	await ouvrirLaPersonne(zoe);
	await expect(entree.filter({ visible: true })).toHaveCount(1);

	await ouvrirLaPersonne(alice);
	await expect(bandeau(zoe)).toHaveAttribute('aria-expanded', 'false');
	const lots = alice.locator('.bloc-bail');
	await expect(lots).toHaveCount(3);
	await expect(entree.filter({ visible: true })).toHaveCount(0);

	await ouvrirLeLot(lots.nth(0));
	await ouvrirLeLot(lots.nth(2));
	await expect(lots.nth(0).locator('.plier')).toHaveAttribute('aria-expanded', 'false');
	await expect(entree.filter({ visible: true })).toHaveCount(1);

	//  Recliquer replie, et ne laisse rien d'ouvert.
	await bandeau(alice).click();
	await expect(entree.filter({ visible: true })).toHaveCount(0);
});

test('le commentaire en cours survit au repli ; la fin du bail, non', async ({ page }) => {
	const { alice, zoe } = await ouvrir(page);
	await ouvrirLaPersonne(zoe);
	await zoe.getByRole('button', { name: /Ajouter un commentaire/ }).click();
	const saisie = zoe.getByRole('textbox');
	await saisie.fill('Clés remises en main propre');
	await zoe.getByRole('button', { name: 'Terminer' }).click();
	await expect(zoe.getByLabel('Date de sortie réelle')).toBeVisible();

	await ouvrirLaPersonne(alice);
	await expect(saisie).toBeHidden();
	await ouvrirLaPersonne(zoe);
	await expect(saisie).toHaveValue('Clés remises en main propre');
	await expect(zoe.getByLabel('Date de sortie réelle')).toHaveCount(0);
});

for (const [quoi, mot] of [
	['le locataire, sans accent', 'zoe'],
	['le numéro du lot', '904'],
	['deux mots de deux champs', 'morel logement'],
] as const) {
	test(`la recherche trouve par ${quoi}, et ouvre la seule personne trouvée`, async ({ page }) => {
		const { cartes } = await ouvrir(page);
		await recherche(page).fill(mot);
		await expect(cartes).toHaveCount(1);
		await expect(bandeau(cartes)).toHaveAttribute('aria-expanded', 'true');
		await expect(cartes).toContainText('Zoé MOREL');
	});
}

for (const [quoi, mot] of [
	['le bailleur', 'dupre'],
	['le téléphone d’un seul tenant', '0611223344'],
	['l’adresse e-mail', 'alice@exemple'],
] as const) {
	test(`la recherche par ${quoi} garde tous les lots de la personne`, async ({ page }) => {
		const { cartes } = await ouvrir(page);
		await recherche(page).fill(mot);
		await expect(cartes).toHaveCount(1);
		await expect(cartes.locator('.bloc-bail')).toHaveCount(3);
	});
}

test('une recherche sans réponse le dit, et l’effacer rend la liste', async ({ page }) => {
	const { cartes } = await ouvrir(page);
	await recherche(page).fill('introuvable');
	await expect(page.getByText('Aucun bail ne correspond à cette recherche.')).toBeVisible();
	await expect(page.getByText('Aucun bail actif.')).toHaveCount(0);
	await page.getByRole('button', { name: 'Effacer la saisie' }).click();
	await expect(cartes).toHaveCount(2);
});

test('corriger le nom ne referme pas la section qu’on corrige', async ({ page }) => {
	const corrige = { ...BAUX[3], locataire_nom_affiche: 'Zoé MERCIER', locataire_cle: 'nom:zoe m' };
	const { zoe } = await ouvrir(page, BAUX, (chemin) =>
		chemin === '/api/bailleur/arrivants/24' ? corrige : undefined,
	);
	await ouvrirLaPersonne(zoe);
	await zoe.getByRole('button', { name: 'Modifier' }).click();
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect(zoe).toContainText('Zoé MERCIER');
	await expect(bandeau(zoe)).toHaveAttribute('aria-expanded', 'true');
});

test('l’arrivant enregistré s’ouvre, même si une recherche le cachait', async ({ page }) => {
	const neuf = bail(25, 4, {
		...ZOE,
		locataire_nom_affiche: 'Luc PERRIN',
		locataire_cle: 'nom:luc perrin',
	});
	const baux: object[] = [...BAUX];
	const { cartes } = await ouvrir(page, baux, (chemin) => {
		if (chemin !== '/api/bailleur/arrivants') return undefined;
		baux.push(neuf);
		return [neuf];
	});
	await recherche(page).fill('alice');
	await expect(cartes).toHaveCount(1);
	await page.getByRole('button', { name: /Nouveau locataire/ }).click();
	await page.getByRole('checkbox', { name: /904/ }).check();
	await page.getByLabel('Nom', { exact: true }).fill('Perrin');
	await enregistrerLArrivant(page);
	await expect(recherche(page)).toHaveValue('');
	const luc = cartes.filter({ hasText: 'Luc PERRIN' });
	await expect(bandeau(luc)).toHaveAttribute('aria-expanded', 'true');
	await expect(
		page.locator('.carte-locataire > .sr-section > .sr-niveau > .sr-entete[aria-expanded="true"]'),
	).toHaveCount(1);
});

test('le bailleur : les mêmes sections, sans recherche ni son propre nom', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return BAILLEUR;
		if (chemin === '/api/lots/mes-lots') return LOTS;
		if (chemin === '/api/bailleur/mes-baux') return BAUX;
	});
	await page.goto('/mon-lot/location');
	await attendreHydratation(page);
	const cartes = page.locator('.carte-locataire');
	await expect(cartes).toHaveCount(2);
	await expect(cartes.first()).toContainText('3 lots');
	await expect(page.getByText(/^Bailleur/)).toHaveCount(0);
	await expect(recherche(page)).toHaveCount(0);
});

test('le chevron du bandeau dit s’il est ouvert', async ({ page }) => {
	const { alice } = await ouvrir(page);
	const chevron = bandeau(alice).locator('.sr-chevron');
	await expect(chevron).toHaveCSS('transform', 'none');
	await ouvrirLaPersonne(alice);
	//  Le MÊME signe, retourné : un second glyphe annulerait le retournement.
	await expect(chevron).toHaveText('▼');
	await expect(chevron).toHaveCSS('transform', 'matrix(1, 0, 0, -1, 0, 0)');
});

test('ouvrir une section garde son bandeau à l’écran @mise-en-page', async ({ page }) => {
	//  Le défaut que l'accordéon crée : la section du dessus se replie, tout remonte, et le
	//  bandeau qu'on vient de toucher sort de la fenêtre.
	const plusieurs = Array.from({ length: 12 }, (_, i) =>
		bail(40 + i, 1 + (i % 4), {
			...ZOE,
			locataire_nom_affiche: `Locataire ${i + 1}`,
			locataire_cle: `nom:${i}`,
		}),
	);
	const { cartes } = await ouvrir(page, plusieurs);
	await ouvrirLaPersonne(cartes.nth(5));
	await ouvrirLaPersonne(cartes.nth(6));
	await expect(bandeau(cartes.nth(6))).toBeInViewport({ ratio: 1 });
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page);
});
