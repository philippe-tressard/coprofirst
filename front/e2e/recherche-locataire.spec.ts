/*
 *  **La recherche d'un locataire part pendant la frappe** (26/12/2026, « je préfère le
 *  direct »). Ce qui se vérifie : rien avant 3 lettres, personne n'est retenu sous le
 *  doigt, Entrée garde le choix direct — et une recherche effacée ne détache pas le
 *  compte que le bail portait déjà.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL, ouvrirLaPersonne } from './bail-donnees';
import { lot } from './lot-donnees';

const TROUVE = {
	id: 77,
	nom: 'Martin',
	prenom: 'Jeanne',
	nom_affiche: 'Jeanne MARTIN',
	email_masque: 'j•••@exemple.test',
	actif: true,
};

const AUTRE = {
	...BAIL,
	id: 8,
	lot_id: 2,
	locataire_id: 56,
	locataire_prenom: 'Sophie',
	locataire_nom: 'Perrin',
	locataire_nom_affiche: 'Sophie PERRIN',
	locataire_cle: 'compte:56',
	locataire_email: 'sophie@exemple.test',
};

async function corrigerLeBail(page: Page, baux = [BAIL]) {
	const demandes: string[] = [];
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous')
			return [lot({ id: 1, numero: '901' }), lot({ id: 2, numero: '902' })];
		if (chemin === '/api/bailleur/baux-du-conseil') return baux;
		if (chemin === '/api/bailleur/arrivants/7') return BAIL;
		if (chemin === '/api/bailleur/search-locataire') return [TROUVE];
	});
	page.on('request', (r) => {
		const url = new URL(r.url());
		if (url.pathname === '/api/bailleur/search-locataire')
			demandes.push(url.searchParams.get('q')!);
	});
	await page.clock.install();
	await page.goto('/espace-cs/baux');
	await attendreHydratation(page);
	await ouvrirLaPersonne(page.locator('.carte-locataire').first());
	await page.getByRole('button', { name: 'Modifier', exact: true }).click();
	const bloc = page.locator('.search-locataire-box');
	const champ = bloc.getByLabel('Recherche', { exact: true });
	const proposition = bloc.getByRole('button', { name: /Jeanne MARTIN/ });
	/** Taper « mar » et attendre qui répond : le début commun des cas. */
	const proposer = async () => {
		await champ.fill('mar');
		await page.clock.runFor(1000);
		await expect(proposition).toBeVisible();
	};
	return { demandes, bloc, champ, proposition, proposer };
}

async function envoye(page: Page) {
	const envoi = page.waitForRequest((r) => r.method() === 'PATCH');
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	return (await envoi).postDataJSON().locataire_id;
}

test('dès 3 lettres, sans bouton, et sans retenir personne', async ({ page }) => {
	const { demandes, bloc, champ, proposition, proposer } = await corrigerLeBail(page);
	await expect(bloc.getByRole('button', { name: 'Chercher' })).toHaveCount(0);

	await champ.fill('ma');
	await page.clock.runFor(1000);
	expect(demandes).toEqual([]);

	await proposer();
	await expect(bloc.locator('.compte-retenu')).toHaveCount(0);
	expect(demandes).toEqual(['mar']);

	await proposition.click();
	await expect(bloc.locator('.compte-retenu')).toContainText('Jeanne MARTIN');
	expect(await envoye(page)).toBe(77);
});

test('Entrée cherche même deux lettres et retient le seul résultat', async ({ page }) => {
	const { demandes, bloc, champ } = await corrigerLeBail(page);
	await champ.fill('ma');
	await champ.press('Enter');
	await page.clock.runFor(1000);
	await expect(bloc.locator('.compte-retenu')).toContainText('Jeanne MARTIN');
	expect(demandes).toEqual(['ma']);
});

test('la limite de recherches se dit, et la saisie à la main reste possible', async ({ page }) => {
	const { bloc, champ } = await corrigerLeBail(page);
	await page.route('**/api/bailleur/search-locataire*', (route) =>
		route.fulfill({
			status: 429,
			contentType: 'application/json',
			body: JSON.stringify({ error: 'Rate limit exceeded: 20 per 1 minute' }),
		}),
	);
	await champ.fill('mar');
	await page.clock.runFor(1000);
	await expect(bloc.getByRole('status')).toContainText('Trop de recherches');
	await expect(bloc.getByRole('status')).toContainText('renseignez manuellement');
	//  La limite atteinte, Entrée part toujours : c'est le serveur qui décide.
	const nouvelleDemande = page.waitForRequest((r) => r.url().includes('/search-locataire'));
	await champ.press('Enter');
	await page.clock.runFor(1000);
	await nouvelleDemande;
	expect(await envoye(page)).toBe(BAIL.locataire_id);
});

test('passer à un autre bail ne lui fait pas perdre son compte', async ({ page }) => {
	const { champ, proposer } = await corrigerLeBail(page, [BAIL, AUTRE]);
	await proposer();
	const autre = await ouvrirLaPersonne(page.locator('.carte-locataire').nth(1));
	await autre.getByRole('button', { name: 'Modifier', exact: true }).click();
	await expect(page.getByLabel('Prénom')).toHaveValue(AUTRE.locataire_prenom);
	await expect(champ).toHaveValue('');
	expect(await envoye(page)).toBe(AUTRE.locataire_id);
});

test('l’ancienne liste s’efface, et une réponse en retard n’écrase rien', async ({ page }) => {
	const { bloc, champ, proposition, proposer } = await corrigerLeBail(page);
	let liberer = () => {};
	const retenue = new Promise<void>((r) => (liberer = r));
	const nomme = (nom: string) => [{ ...TROUVE, nom_affiche: nom }];
	await page.route('**/api/bailleur/search-locataire*', async (route) => {
		const q = new URL(route.request().url()).searchParams.get('q');
		if (q === 'mart') await retenue;
		const rs =
			q === 'mart' ? nomme('Paul LEROY') : q === 'marti' ? nomme('Sylvie MOREL') : [TROUVE];
		await route.fulfill({ json: rs });
	});
	await proposer();

	await champ.fill('mart');
	await page.clock.runFor(1000);
	await expect(proposition).toHaveCount(0);
	await expect(bloc.getByRole('status')).toHaveText('Recherche…');

	await champ.fill('marti');
	await page.clock.runFor(1000);
	await expect(bloc.getByRole('button', { name: /Sylvie MOREL/ })).toBeVisible();
	const tardive = page.waitForResponse((r) => new URL(r.url()).searchParams.get('q') === 'mart');
	liberer();
	await (await tardive).finished();
	await page.clock.runFor(1000);
	await expect(bloc.getByRole('button', { name: /Sylvie MOREL/ })).toBeVisible();
	await expect(bloc.getByRole('button', { name: /Paul LEROY/ })).toHaveCount(0);
});

test('une recherche effacée garde le compte que le bail portait', async ({ page }) => {
	const { champ, proposition, proposer } = await corrigerLeBail(page);
	await proposer();
	await champ.fill('');
	await expect(proposition).toHaveCount(0);
	expect(await envoye(page)).toBe(BAIL.locataire_id);
});

test('une identité réécrite après la recherche lâche le compte', async ({ page }) => {
	const { proposer } = await corrigerLeBail(page);
	await proposer();
	await page.getByLabel('Prénom').fill('Nouvelle');
	expect(await envoye(page)).toBeNull();
});

test('une recherche laissée sans choix garde le compte', async ({ page }) => {
	const { proposer } = await corrigerLeBail(page);
	await proposer();
	expect(await envoye(page)).toBe(BAIL.locataire_id);
});
