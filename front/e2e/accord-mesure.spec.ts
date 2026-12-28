/*
 *  **La mesure d'audience se rattache au compte avec son accord** (#4226) : la question à
 *  l'ouverture, deux réponses de même poids. Après un « Non », les vues partent et le serveur les
 *  compte sans nom (#4287) ; seul un « Non » à l'ancien texte coupe l'envoi.
 */
import type { Page } from '@playwright/test';
import { expect, MEMBRE_CS, simulerApi, test } from './aides';
import { lotsEnvoyes, viderLaFile } from './mesure-audience';

const SANS_REPONSE = { ...MEMBRE_CS, opt_out_telemetrie: true, telemetrie_a_demander: true };
const A_REPONDRE = { ...SANS_REPONSE, telemetrie_question_a_poser: true };
const boite = (page: Page) => page.getByRole('dialog', { name: 'Mesure d’audience' });

/** Un compte dont la réponse s'enregistre ; rend les corps reçus par le serveur. */
async function ouvrir(page: Page, compte: object, chemin = '/tableau-de-bord') {
	const reponses: { opt_out_telemetrie: boolean; anonyme?: boolean }[] = [];
	let courant = { ...compte };
	await simulerApi(page, (c) => (c === '/api/auth/me' ? courant : undefined));
	await page.route(
		(url) => url.pathname === '/api/auth/me/opt-out-telemetrie',
		(route) => {
			const corps = JSON.parse(route.request().postData() ?? '{}');
			reponses.push(corps);
			courant = {
				...courant,
				...corps,
				telemetrie_a_demander: false,
				telemetrie_question_a_poser: false,
			};
			return route.fulfill({ status: 204 });
		},
	);
	await page.route(
		(url) => url.pathname === '/api/auth/question-mesure/fermer',
		(route) => {
			courant = { ...courant, telemetrie_question_a_poser: false };
			return route.fulfill({ status: 204 });
		},
	);
	await page.route(
		(url) => url.pathname === '/api/auth/question-mesure/plus-tard',
		(route) => {
			courant = { ...courant, telemetrie_question_a_poser: false };
			return route.fulfill({ status: 204 });
		},
	);
	const envois = await lotsEnvoyes(page);
	await page.goto(chemin);
	return { reponses, envois };
}

test('les deux réponses ont la même apparence, et aucune n’est choisie d’avance', async ({
	page,
}) => {
	await ouvrir(page, A_REPONDRE);
	const boutons = boite(page).getByRole('group').getByRole('button');
	await expect(boutons).toHaveCount(2);
	const styles = await boutons.evaluateAll((els) =>
		els.map((e) => {
			const s = getComputedStyle(e);
			return [s.backgroundColor, s.color, s.borderColor, s.fontWeight, s.fontSize].join('|');
		}),
	);
	expect(styles[0]).toBe(styles[1]);
	for (const b of await boutons.all()) await expect(b).toHaveAttribute('aria-pressed', 'false');
});

/*
 *  Un petit téléphone (#4255) : la boîte explique, dit les droits, et les deux réponses se
 *  voient pourtant à l'ouverture, sans défiler. Le texte des droits vient après elles.
 */
test('sur un petit téléphone, les deux réponses se voient à l’ouverture', async ({ page }) => {
	await page.setViewportSize({ width: 320, height: 568 });
	await ouvrir(page, A_REPONDRE);
	const boutons = boite(page).getByRole('group').getByRole('button');
	//  Attendus d'abord : `all()` n'attend pas, et une liste vide passait pour un vert.
	await expect(boutons).toHaveCount(2);
	for (const b of await boutons.all()) await expect(b).toBeInViewport({ ratio: 1 });
	//  « Plus tard » (#4287) aussi, hors du groupe des deux réponses.
	await expect(boite(page).getByRole('button', { name: 'Plus tard' })).toBeInViewport({
		ratio: 1,
	});
	const droits = boite(page).getByRole('heading', { name: 'Vos droits (RGPD)' });
	await droits.scrollIntoViewIfNeeded();
	await expect(droits).toBeInViewport();
	//  Le titre des droits n'est jamais sous les réponses collées : il les suit.
	await expect
		.poll(async () => {
			const [bas, haut] = [await boutons.last().boundingBox(), await droits.boundingBox()];
			return haut!.y - (bas!.y + bas!.height);
		})
		.toBeGreaterThan(0);
});

test('au profil, les droits et la question ne sont écrits qu’une fois', async ({ page }) => {
	await ouvrir(page, SANS_REPONSE, '/profil');
	await expect(page.getByRole('heading', { name: 'Vos droits (RGPD)' })).toHaveCount(1);
	await expect(page.getByText('Vous restez libre de votre réponse.')).toHaveCount(1);
});

test('« Non, anonyme » s’enregistre, ferme la question et n’emporte rien d’avant', async ({
	page,
}) => {
	const { reponses, envois } = await ouvrir(page, A_REPONDRE);
	await boite(page).getByRole('button', { name: 'Non, anonyme' }).click();
	await expect(boite(page)).toHaveCount(0);
	expect(reponses).toEqual([{ opt_out_telemetrie: true, anonyme: true }]);
	await viderLaFile(page);
	expect(envois.filter((e) => e.action === 'view')).toEqual([]);
});

test('un ancien « Non » est réinterrogé, en disant pourquoi, et n’envoie rien', async ({
	page,
}) => {
	const { envois } = await ouvrir(page, {
		...MEMBRE_CS,
		opt_out_telemetrie: true,
		telemetrie_muette: true,
		telemetrie_question_reposee: true,
	});
	await expect(boite(page).getByText('La mesure d’audience change')).toBeVisible();
	for (const b of await boite(page).getByRole('group').getByRole('button').all())
		await expect(b).toHaveAttribute('aria-pressed', 'false');
	await boite(page).getByRole('button', { name: 'Fermer' }).click();
	await viderLaFile(page);
	expect(envois).toEqual([]);
});

test('« Oui » n’emporte pas les pages vues avant la réponse', async ({ page }) => {
	const { reponses, envois } = await ouvrir(page, A_REPONDRE);
	await boite(page).getByRole('button', { name: 'Oui, avec mon nom' }).click();
	await expect(boite(page)).toHaveCount(0);
	expect(reponses).toEqual([{ opt_out_telemetrie: false, anonyme: true }]);
	await viderLaFile(page);
	expect(envois.filter((e) => e.action === 'view')).toEqual([]);
});

test('à la première connexion, rien n’est demandé', async ({ page }) => {
	await ouvrir(page, SANS_REPONSE);
	//  Le titre de l'écran, pas un lien du menu : sur un téléphone, le menu est replié.
	await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
	await page.waitForLoadState('networkidle');
	await expect(boite(page)).toHaveCount(0);
});

test('fermer n’est pas répondre : la question ne revient plus, le profil garde le choix', async ({
	page,
}) => {
	const { reponses } = await ouvrir(page, A_REPONDRE);
	const fermeture = page.waitForResponse('**/api/auth/question-mesure/fermer');
	await boite(page).getByRole('button', { name: 'Fermer' }).click();
	await expect(boite(page)).toHaveCount(0);
	await fermeture;
	await page.goto('/profil');
	//  Sans réponse, aucune des deux n'est montrée comme choisie.
	for (const nom of ['Oui, avec mon nom', 'Non, anonyme'])
		await expect(page.getByRole('button', { name: nom })).toHaveAttribute('aria-pressed', 'false');
	await expect(boite(page)).toHaveCount(0);
	expect(reponses).toEqual([]);
});

test('qui a répondu n’est plus interrogé, et change d’avis au profil', async ({ page }) => {
	const { reponses } = await ouvrir(
		page,
		{ ...MEMBRE_CS, opt_out_telemetrie: false, telemetrie_a_demander: false },
		'/profil',
	);
	const non = page.getByRole('button', { name: 'Non, anonyme' });
	await expect(page.getByRole('button', { name: 'Oui, avec mon nom' })).toHaveAttribute(
		'aria-pressed',
		'true',
	);
	await expect(boite(page)).toHaveCount(0);
	await non.click();
	await expect(non).toHaveAttribute('aria-pressed', 'true');
	expect(reponses).toEqual([{ opt_out_telemetrie: true, anonyme: true }]);
});

test('« Plus tard » ferme la boîte sans rien répondre', async ({ page }) => {
	const { reponses } = await ouvrir(page, A_REPONDRE);
	const report = page.waitForResponse('**/api/auth/question-mesure/plus-tard');
	await boite(page).getByRole('button', { name: 'Plus tard' }).click();
	await expect(boite(page)).toHaveCount(0);
	await report;
	expect(reponses).toEqual([]);
	await page.goto('/profil');
	await expect(page.getByRole('button', { name: 'Plus tard' })).toHaveCount(0);
});
