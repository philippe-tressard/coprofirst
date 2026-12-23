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
import { cliquerAuCentre, ligneSondage } from './sondage-simule';

const RESULTATS = [
	{ id: 31, libelle: 'Favorable', ordre: 0, champ_libre: false, nb_votes: 2, part: 50 },
	{ id: 32, libelle: 'Défavorable', ordre: 1, champ_libre: false, nb_votes: 1, part: 25 },
	{ id: 33, libelle: 'Sans avis', ordre: 2, champ_libre: false, nb_votes: 1, part: 25 },
];

const OUVERT = ligneSondage({ question: 'Des bornes au parking ?', resultats: RESULTATS });
const MASQUE = ligneSondage({
	id: 8,
	question: 'Repeindre le hall ?',
	resultats_publics: false,
	resultats: null,
});
const CLOS = ligneSondage({
	id: 9,
	question: 'Changer le digicode ?',
	cloture: true,
	cloture_le: '2026-11-30T10:00:00',
	resultats: RESULTATS,
});

//  Un libellé plus long que les autres, suivi du ✏️ du champ de précision : il poussait
//  sa barre hors de l'alignement (#3902, constaté en production le 22/12/2026).
const LONG = ligneSondage({
	id: 10,
	question: 'Des bornes de recharge ?',
	resultats: [
		{ id: 41, libelle: 'Favorable', ordre: 0, champ_libre: false, nb_votes: 3, part: 75 },
		{
			id: 42,
			libelle: 'Favorable sous conditions',
			ordre: 1,
			champ_libre: true,
			nb_votes: 1,
			part: 25,
		},
		{ id: 43, libelle: 'Sans avis', ordre: 2, champ_libre: false, nb_votes: 0, part: 0 },
	],
});

const carte = (page: Page, question: string) =>
	page.locator('.sondage-card').filter({ hasText: question });

test.beforeEach(async ({ page }) => {
	await simulerApi(page, (chemin) =>
		chemin === '/api/sondages' ? [OUVERT, MASQUE, CLOS, LONG] : undefined,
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

test('résultats retenus par la case décochée : aucune barre, aucun message', async ({ page }) => {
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
	await cliquerAuCentre(page, carte(page, OUVERT.question).locator('.result-row').first());
	await expect(page).toHaveURL(/\/sondages\/7$/);
});

test('toutes les barres partent du même bord, quel que soit le libellé (#3902) @mise-en-page', async ({
	page,
}) => {
	const pistes = carte(page, LONG.question).locator('.result-bar-wrap');
	await expect(pistes).toHaveCount(3);
	//  Mesurée dans un `expect.poll` : le premier rendu peut encore bouger (#1830).
	await expect
		.poll(async () => {
			const bords = await pistes.evaluateAll((els) =>
				els.map((el) => Math.round(el.getBoundingClientRect().left)),
			);
			return bords.join(', ');
		})
		.toMatch(/^(\d+), \1, \1$/);
});
