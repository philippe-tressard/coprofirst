/*
 *  **Espace CS › Comptes & accès : les départs (#4132).** Le conseil voit quand chaque compte se
 *  ferme, le garde ouvert ou le ferme plus tôt avec un motif, et l'écran suit la liste que l'API
 *  rend. Un compte sans départ enregistré est montré, sans bouton pour le fermer.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const VIDE = {
	prevenu_le: null,
	ferme_prevu_le: null,
	ferme_le: null,
	motif: null,
	decide_par: null,
};
const PREVENU = {
	...VIDE,
	compte_id: 7,
	nom_affiche: 'Luc ANCIEN',
	etat: 'prevenu',
	depart_le: '2026-12-01',
	prevenu_le: '2026-12-20T07:20:00',
	ferme_prevu_le: '2027-01-19',
};
const SANS = {
	...VIDE,
	compte_id: 8,
	nom_affiche: 'Paul DURAND',
	etat: 'sans_depart',
	depart_le: null,
};
const DECIDE = { ...PREVENU, prevenu_le: null, ferme_prevu_le: null, decide_par: 'Zoé MARTIN' };

async function ouvrir(page: Page, envois: unknown[]) {
	await simulerApi(page);
	//  Posée après : elle répond avant l'API simulée, qui ne donne ni la méthode ni le corps.
	await page.route(/\/api\/admin\/departs/, (route) => {
		const requete = route.request();
		if (requete.method() === 'GET') return route.fulfill({ json: [PREVENU, SANS] });
		const chemin = new URL(requete.url()).pathname;
		const { motif } = requete.postDataJSON();
		envois.push([requete.method(), chemin, motif]);
		return route.fulfill({
			json: chemin.endsWith('/fermer')
				? [{ ...DECIDE, motif, etat: 'ferme', ferme_le: '2026-12-27T09:00:00' }, SANS]
				: [{ ...DECIDE, motif, etat: 'garde' }, SANS],
		});
	});
	await page.goto('/espace-cs');
	await attendreHydratation(page);
}

test('un compte se garde ouvert, puis se ferme, avec un motif', async ({ page }) => {
	const envois: unknown[] = [];
	await ouvrir(page, envois);
	const section = page.locator('section', {
		has: page.getByRole('heading', { name: 'Départs' }),
	});
	const carte = section.locator('.carte-decision');
	await expect(carte).toHaveCount(1);
	await expect(carte).toContainText('Luc ANCIEN');
	await expect(carte).toContainText('Se ferme le 19 janv. 2027');

	//  Sans motif, rien ne part.
	await carte.getByRole('button', { name: 'Garder ouvert' }).click();
	await carte.getByRole('button', { name: 'Garder ouvert' }).click();
	await expect(page.getByText('Écrivez un motif')).toBeVisible();
	expect(envois).toEqual([]);

	await carte.getByLabel('Motif').fill('Revient au printemps');
	await carte.getByRole('button', { name: 'Garder ouvert' }).click();
	await expect(carte).toContainText('Gardé ouvert');
	await expect(carte).toContainText('Motif : Revient au printemps · Zoé MARTIN');

	await carte.getByRole('button', { name: 'Fermer maintenant' }).click();
	await carte.getByLabel('Motif').fill('Demande de la personne');
	await carte.getByRole('button', { name: 'Fermer le compte' }).click();
	await expect(carte).toHaveCount(0);
	expect(envois).toEqual([
		['PUT', '/api/admin/departs/7/garde', 'Revient au printemps'],
		['POST', '/api/admin/departs/7/fermer', 'Demande de la personne'],
	]);
	await section.getByRole('button', { name: /Comptes fermés après un départ/ }).click();
	await expect(section).toContainText('Fermé le 27 déc. 2026');
});

test('un compte sans départ enregistré est montré, sans geste', async ({ page }) => {
	await ouvrir(page, []);
	const bandeau = page.getByRole('button', { name: /Sans lien ni départ enregistré/ });
	await bandeau.click();
	const ligne = page.locator('.noms li', { hasText: 'Paul DURAND' });
	await expect(ligne).toBeVisible();
	await expect(ligne.getByRole('button')).toHaveCount(0);
});
