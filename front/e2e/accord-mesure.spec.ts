/*
 *  **La mesure d'audience se rattache au compte avec son accord** (#4226) : la question à
 *  l'ouverture, deux réponses de même poids, et rien d'envoyé après un « Non ».
 */
import type { Page } from '@playwright/test';
import { expect, MEMBRE_CS, simulerApi, test } from './aides';
import { lotsEnvoyes, viderLaFile } from './mesure-audience';

const A_REPONDRE = { ...MEMBRE_CS, opt_out_telemetrie: true, telemetrie_a_demander: true };
const boite = (page: Page) => page.getByRole('dialog', { name: 'Mesure d’audience' });

/** Un compte dont la réponse s'enregistre ; rend les corps reçus par le serveur. */
async function ouvrir(page: Page, compte: object, chemin = '/tableau-de-bord') {
	const reponses: { opt_out_telemetrie: boolean }[] = [];
	let courant = { ...compte };
	await simulerApi(page, (c) => (c === '/api/auth/me' ? courant : undefined));
	await page.route(
		(url) => url.pathname === '/api/auth/me/opt-out-telemetrie',
		(route) => {
			const corps = JSON.parse(route.request().postData() ?? '{}');
			reponses.push(corps);
			courant = { ...courant, ...corps, telemetrie_a_demander: false };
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
	await ouvrir(page, { ...A_REPONDRE, telemetrie_a_demander: false }, '/profil');
	await expect(page.getByRole('heading', { name: 'Vos droits (RGPD)' })).toHaveCount(1);
	await expect(page.getByText('Vous restez libre de votre réponse.')).toHaveCount(1);
});

test('« Non » s’enregistre, ferme la question et arrête tout envoi', async ({ page }) => {
	const { reponses, envois } = await ouvrir(page, A_REPONDRE);
	await boite(page).getByRole('button', { name: 'Non, je refuse' }).click();
	await expect(boite(page)).toHaveCount(0);
	expect(reponses).toEqual([{ opt_out_telemetrie: true }]);
	await viderLaFile(page);
	expect(envois).toEqual([]);
});

test('« Oui » n’emporte pas les pages vues avant la réponse', async ({ page }) => {
	const { reponses, envois } = await ouvrir(page, A_REPONDRE);
	await boite(page).getByRole('button', { name: 'Oui, j’accepte' }).click();
	await expect(boite(page)).toHaveCount(0);
	expect(reponses).toEqual([{ opt_out_telemetrie: false }]);
	await viderLaFile(page);
	expect(envois.filter((e) => e.action === 'view')).toEqual([]);
});

test('fermer n’est pas répondre : la question revient à l’ouverture suivante', async ({ page }) => {
	const { reponses } = await ouvrir(page, A_REPONDRE);
	await boite(page).getByRole('button', { name: 'Fermer' }).click();
	await expect(boite(page)).toHaveCount(0);
	expect(reponses).toEqual([]);
	await page.reload();
	await expect(boite(page)).toBeVisible();
});

test('qui a répondu n’est plus interrogé, et change d’avis au profil', async ({ page }) => {
	const { reponses } = await ouvrir(
		page,
		{ ...MEMBRE_CS, opt_out_telemetrie: false, telemetrie_a_demander: false },
		'/profil',
	);
	const non = page.getByRole('button', { name: 'Non, je refuse' });
	await expect(page.getByRole('button', { name: 'Oui, j’accepte' })).toHaveAttribute(
		'aria-pressed',
		'true',
	);
	await expect(boite(page)).toHaveCount(0);
	await non.click();
	await expect(non).toHaveAttribute('aria-pressed', 'true');
	expect(reponses).toEqual([{ opt_out_telemetrie: true }]);
});
