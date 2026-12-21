/*
 *  **Les barres des résultats sur la carte d'un sondage** (#3829, maquette A retenue le
 *  21/12/2026).
 *
 *  La liste sert `resultats` sous la règle de la fiche (`resultats_sondage_visibles`,
 *  #397) : présents, la carte trace une barre par réponse avec sa part, marquée
 *  provisoire tant que le sondage est ouvert ; absents (`null`), elle n'en trace aucune et
 *  ne dit rien — le message « visibles après la clôture » reste à la fiche.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const BASE = {
	description: null,
	cloture_le: '2027-04-30T10:00:00',
	cloture_forcee: false,
	resultats_publics: true,
	auteur_id: 1,
	cree_le: '2026-05-01T10:00:00',
	perimetre_cible: ['résidence'],
	public_cible: ['résidents'],
	nb_votants: 4,
	cloture: false,
	archivee: false,
	assiste_ia: false,
};

const RESULTATS = [
	{ id: 31, libelle: 'Favorable', ordre: 0, champ_libre: false, nb_votes: 2, part: 50 },
	{ id: 32, libelle: 'Défavorable', ordre: 1, champ_libre: false, nb_votes: 1, part: 25 },
	{ id: 33, libelle: 'Sans avis', ordre: 2, champ_libre: false, nb_votes: 1, part: 25 },
];

const OUVERT = { ...BASE, id: 7, question: 'Des bornes au parking ?', resultats: RESULTATS };
const MASQUE = {
	...BASE,
	id: 8,
	question: 'Repeindre le hall ?',
	resultats_publics: false,
	resultats: null,
};
const CLOS = {
	...BASE,
	id: 9,
	question: 'Changer le digicode ?',
	cloture: true,
	cloture_le: '2026-11-30T10:00:00',
	resultats: RESULTATS,
};

const carte = (page: Page, question: string) =>
	page.locator('.sondage-card').filter({ hasText: question });

test.beforeEach(async ({ page }) => {
	await simulerApi(page, (chemin) =>
		chemin === '/api/sondages' ? [OUVERT, MASQUE, CLOS] : undefined,
	);
	await page.goto('/sondages');
	await attendreHydratation(page);
});

test('un sondage ouvert trace ses barres, marquées provisoires', async ({ page }) => {
	const c = carte(page, OUVERT.question);
	await expect(c.getByText('Résultats provisoires', { exact: false })).toBeVisible();
	await expect(c.locator('.result-row')).toHaveCount(3);
	const premiere = c.locator('.result-row').first();
	await expect(premiere).toContainText('Favorable');
	await expect(premiere.locator('.result-pct')).toHaveText(/^50\s%$/);
	//  La largeur de la barre est la part SERVIE, jamais recalculée par l'écran (#3060).
	await expect(premiere.locator('.result-bar')).toHaveAttribute('style', /width:\s*50%/);
});

test('résultats retenus par la case décochée : aucune barre, aucun message', async ({
	page,
}) => {
	const c = carte(page, MASQUE.question);
	await expect(c).toBeVisible();
	await expect(c.locator('.result-row')).toHaveCount(0);
	await expect(c.locator('.resultats-masques')).toHaveCount(0);
});

test('un sondage clos trace ses barres sans la mention provisoire', async ({ page }) => {
	const c = carte(page, CLOS.question);
	await expect(c.locator('.result-row')).toHaveCount(3);
	await expect(c.getByText('Résultats provisoires', { exact: false })).toHaveCount(0);
});

test('un clic sur les barres ouvre la fiche (#3828)', async ({ page }) => {
	const boite = await carte(page, OUVERT.question).locator('.result-row').first().boundingBox();
	expect(boite).not.toBeNull();
	await page.mouse.click(boite!.x + boite!.width / 2, boite!.y + boite!.height / 2);
	await expect(page).toHaveURL(/\/sondages\/7$/);
});
