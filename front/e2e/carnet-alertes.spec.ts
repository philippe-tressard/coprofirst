/*
 *  **L'encart des visites en retard du carnet d'entretien** (#1716) — il NOMME
 *  les entrées qu'il annonce, au lieu d'un simple compte.
 *
 *  Ce que ce test tient, et qu'aucun contrôle de source ne verrait :
 *
 *  1. chaque entrée en alerte est listée dans l'encart, avec son équipement et
 *     son retard ; une entrée sans alerte n'y est pas ;
 *  2. le conseil reçoit un lien vers chacune ; un copropriétaire n'en reçoit pas
 *     pour un CONTRAT (les prestataires lui sont fermés), mais bien pour une
 *     intervention ;
 *  3. au bureau comme au téléphone, la page ne défile pas en largeur.
 */
import type { Page } from '@playwright/test';
import type { Carnet, EntreeCarnet } from '../src/lib/api/carnet';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';

const ENTREE: EntreeCarnet = {
	date: '2026-03-01',
	libelle: '',
	origine: 'intervention',
	detail: '',
	categorie: null,
	categorie_libelle: '',
	equipement: null,
	perimetre: [],
	perimetre_libelle: '',
	lien: '',
	alerte: null,
	extrait: '',
};

/**  Le carnet tel que le serveur le sert (#2505) : sans équipement, un seul groupe. */
function carnetDe(entrees: EntreeCarnet[]): Carnet {
	return {
		total: entrees.length,
		entrees,
		groupes: entrees.length
			? [{ equipement: null, equipement_libelle: 'Sans équipement rattaché', entrees }]
			: [],
		annees: [],
	};
}

const CARNET: Carnet = carnetDe([
	{
		...ENTREE,
		libelle: 'Contrat ascenseur Témoin',
		origine: 'contrat',
		lien: '/prestataires/contrats/7',
		alerte: 'visite attendue depuis 40 jours',
	},
	{
		...ENTREE,
		libelle: 'Ramonage des conduits',
		lien: '/interventions/12',
		alerte: 'visite attendue depuis 12 jours',
	},
	{
		...ENTREE,
		libelle: 'Peinture du hall',
		lien: '/interventions/13',
		extrait: '<p>Les murs du hall sont écaillés.</p>',
	},
]);

const PROPRIETAIRE = { ...MEMBRE_CS, role: 'propriétaire', roles: ['propriétaire'] };

async function ouvrir(page: Page, moi = MEMBRE_CS, carnet: Carnet = CARNET) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return moi;
		if (chemin === '/api/carnet-entretien') return carnet;
	});
	await page.goto('/residence/carnet');
	await attendreHydratation(page);
	return page.locator('ul.concernees');
}

test.beforeEach(async ({ page }, info) => {
	//  Le téléphone le plus étroit que le site s'engage à tenir.
	if (info.project.use.isMobile) await page.setViewportSize({ width: 375, height: 812 });
});

test('l’encart nomme chaque visite en retard, et elle seule @mise-en-page', async ({ page }) => {
	const liste = await ouvrir(page);
	await expect(page.getByText('2 visites attendues', { exact: true })).toBeVisible();
	await expect(liste.locator('li')).toHaveCount(2);
	await expect(liste).toContainText('Contrat ascenseur Témoin');
	await expect(liste).toContainText('visite attendue depuis 40 jours');
	await expect(liste).toContainText('Ramonage des conduits');
	await expect(liste).not.toContainText('Peinture du hall');
	await attendreSansDefilementHorizontal(page);
});

test('le conseil reçoit un lien vers chaque entrée, contrat compris', async ({ page }) => {
	const liste = await ouvrir(page);
	await expect(liste.getByRole('link', { name: 'Contrat ascenseur Témoin' })).toHaveAttribute(
		'href',
		'/prestataires/contrats/7',
	);
	await expect(liste.getByRole('link', { name: 'Ramonage des conduits' })).toHaveAttribute(
		'href',
		'/interventions/12',
	);
});

test('un copropriétaire lit le contrat sans lien, l’intervention avec', async ({ page }) => {
	const liste = await ouvrir(page, PROPRIETAIRE);
	//  Cas zéro : le contrat est bien nommé — seul le lien manque.
	await expect(liste).toContainText('Contrat ascenseur Témoin');
	await expect(liste.getByRole('link', { name: 'Contrat ascenseur Témoin' })).toHaveCount(0);
	await expect(liste.getByRole('link', { name: 'Ramonage des conduits' })).toHaveCount(1);
});

test('le n° d’affaire est dans le pied de la carte, pas sur une ligne à lui', async ({ page }) => {
	const affaire: EntreeCarnet = {
		...ENTREE,
		libelle: 'Portillon en panne',
		origine: 'affaire',
		categorie: 'panne',
		numero: 'TK-300601',
		lien: '/tickets/601',
		extrait: '<p>Le bras de rappel ne ferme plus.</p>',
	};
	await ouvrir(page, MEMBRE_CS, carnetDe([affaire]));
	const carte = page.locator('.carte-liste', { hasText: 'Portillon en panne' });
	//  Le pied commun des cartes d'affaire (`PiedCarte`) : l'emoji de catégorie
	//  puis « #TK-… » — comme au fil et sur la page Affaires.
	const pied = carte.locator('.ec-tags');
	await expect(pied).toContainText('#TK-300601');
	await expect(pied.locator('.pa-cat')).toHaveCount(1);
	//  Cas zéro : le n° n'est plus dans le détail, qui n'existe plus pour une affaire.
	await expect(carte.locator('p.detail')).toHaveCount(0);
});

test('la carte montre l’extrait sous le titre, et seulement s’il existe', async ({ page }) => {
	await ouvrir(page);
	//  « Ce qui s'est passé » ou la demande : le serveur a choisi, l'écran rend.
	const apercus = page.locator('.carte-preview');
	//  Cas zéro : les deux entrées sans extrait n'ont pas d'aperçu vide.
	await expect(apercus).toHaveCount(1);
	await expect(apercus).toHaveText('Les murs du hall sont écaillés.');
	await expect(apercus).toHaveClass(/clamp-3/);
});

test('un contrat qui n’a pas commencé dit « À venir » dans sa gouttière, et lui seul (#2811) @mise-en-page', async ({
	page,
}) => {
	const aVenir: EntreeCarnet = {
		...ENTREE,
		date: '2026-11-18',
		libelle: 'Contrat extincteurs Témoin',
		origine: 'contrat',
		lien: '/prestataires/contrats/9',
		a_venir: true,
	};
	const commence: EntreeCarnet = {
		...ENTREE,
		libelle: 'Contrat ascenseur Témoin',
		origine: 'contrat',
		lien: '/prestataires/contrats/7',
	};
	await ouvrir(page, MEMBRE_CS, carnetDe([aVenir, commence]));
	const gouttiere = (titre: string) =>
		page.locator('.carte-liste', { hasText: titre }).locator('.gouttiere');
	await expect(gouttiere('Contrat extincteurs Témoin')).toContainText('À venir');
	//  Cas zéro : un contrat commencé ne le dit pas.
	await expect(gouttiere('Contrat ascenseur Témoin')).not.toContainText('À venir');
	await attendreSansDefilementHorizontal(page);
});
