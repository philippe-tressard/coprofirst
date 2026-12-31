/*
 *  **Le lien d'une fiche de l'annuaire à un inscrit** (#4386, arbitrage n° 137).
 *
 *  La fiche montre la photo du compte lié à tous les résidents. Elle nomme donc cet
 *  inscrit, « Délier » se dit au serveur (qui sinon refait le lien), et une fiche liée
 *  devenue celle d'un autre se confirme avant de partir — même si le serveur n'a pas
 *  répondu à la frappe. Le rapprochement lui-même : `annuaire-espace-cs.spec.ts`.
 */
import type { Page } from '@playwright/test';
import { expect, retenirApi, test } from './aides';
import { sectionAnnuaire } from './sections';
import { nomServi } from './noms-servis';
import {
	CS,
	RIEN,
	SYNDIC,
	rapproche,
	enregistrer,
	ouvrir,
	ficheOuverte,
	nouveauMembre,
	type Envoi,
} from './annuaire-simule';

/** « Jean Bernard » saisi dans une fiche : l'inscrit 42, que le serveur trouve. */
async function saisirJeanBernard({ prenom, nom, lie }: ReturnType<typeof ficheOuverte>) {
	await nom.fill('Bernard');
	await prenom.fill('Jean');
	await expect(lie).toHaveText(/Inscrit lié : Jean BERNARD/);
}

/** Le conseil, dont la seule fiche est liée au compte de la personne qu'elle nomme. */
const LIEE = {
	...CS,
	membres: [
		{
			...CS.membres[0],
			user_id: 7,
			inscrit_nom_affiche: nomServi({ prenom: 'Anne', nom: 'Durand' }),
		},
	],
};

/** Ouvre en modification la fiche liée à « Anne DURAND ». */
async function modifierLaFicheLiee(page: Page) {
	const envois = await ouvrir(page, SYNDIC, LIEE);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: 'Modifier' }).last().click();
	return { envois, conseil, boite: page.getByRole('dialog'), ...ficheOuverte(conseil) };
}

test('« Délier » se dit au serveur, et la frappe suivante cherche de nouveau', async ({ page }) => {
	const envois = await ouvrir(page);
	const fiche = await nouveauMembre(page);
	await saisirJeanBernard(fiche);
	await fiche.delier.click();
	await expect(fiche.lie).toHaveCount(0);
	//  Un inscrit porte ce nom : dire qu'il en manque un serait faux.
	await expect(fiche.personne).toHaveText('Aucun inscrit lié');
	//  Le nom retapé désigne de nouveau quelqu'un, et l'écran le montre.
	await fiche.prenom.fill('Jeanne');
	await saisirJeanBernard(fiche);
	await fiche.delier.click();
	await enregistrer(fiche.conseil, envois);
	expect(envois[0].corps.membres[1]).toMatchObject({
		nom: 'Bernard',
		user_id: null,
		lien_retire: true,
		batiment_id: 4,
	});
});

test('« Délier » part aussi du côté du syndic', async ({ page }) => {
	const envois = await ouvrir(page);
	const syndic = sectionAnnuaire(page, 'Syndic');
	await syndic.getByRole('button', { name: /Nouveau membre Syndic/ }).click();
	const fiche = ficheOuverte(syndic);
	await saisirJeanBernard(fiche);
	await syndic.getByPlaceholder('ex. 01 23 45 67 89').fill('0612345678');
	await fiche.delier.click();
	await enregistrer(syndic, envois);
	expect(envois[0].corps.membres[1]).toMatchObject({
		nom: 'Bernard',
		user_id: null,
		lien_retire: true,
	});
});

test('la fiche nomme l’inscrit lié, en lecture comme en modification', async ({ page }) => {
	await ouvrir(page, SYNDIC, LIEE);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: /DURAND/ }).click();
	const lien = conseil.locator('.user-linked');
	await expect(lien).toHaveText(/Inscrit lié : Anne DURAND/);
	await conseil.getByRole('button', { name: 'Modifier' }).last().click();
	await expect(lien).toHaveText(/Inscrit lié : Anne DURAND/);
});

test('une fiche liée devenue celle d’un autre se confirme avant de partir', async ({ page }) => {
	const { envois, conseil, boite, prenom, nom, lie, delier } = await modifierLaFicheLiee(page);
	await prenom.fill('Paul');
	await nom.fill('Martin');
	//  Le lien posé ne bouge pas, et il dit toujours à qui il mène.
	await expect(lie).toHaveText(/Inscrit lié : Anne DURAND/);
	const enregistre = conseil.getByRole('button', { name: 'Enregistrer', exact: true });
	await enregistre.click();
	await expect(boite).toContainText('Anne DURAND');
	await expect(boite).toContainText('Paul MARTIN');
	//  Revenir à la fiche n'envoie rien, et la laisse ouverte sur « Délier ».
	await boite.getByRole('button', { name: 'Revenir à la fiche' }).click();
	await expect(delier).toBeVisible();
	expect(envois).toHaveLength(0);
	await enregistre.click();
	await boite.getByRole('button', { name: 'Garder le lien' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0].corps.membres[0]).toMatchObject({ id: 31, nom: 'Martin', user_id: 7 });
});

test('enregistrer aussitôt le nom tapé attend de savoir s’il faut confirmer', async ({ page }) => {
	const { envois, conseil, boite, prenom, nom } = await modifierLaFicheLiee(page);
	const relacher = await retenirApi(
		page,
		(chemin) => chemin === '/api/admin/annuaire/rapprochement',
		() => ({ ...RIEN, lien_a_revoir: true }),
	);
	await nom.fill('Martin');
	await prenom.fill('Paul');
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	relacher();
	await expect(boite).toContainText('Anne DURAND');
	expect(envois).toHaveLength(0);
});

/** Le `PUT` du conseil, tel que le serveur le rend : un identifiant, et l'écart qu'il juge. */
async function conseilEnregistre(page: Page, ecart = false): Promise<void> {
	await page.route('**/api/admin/annuaire/cs', (route) => {
		if (route.request().method() !== 'PUT') return route.fallback();
		const { membres } = route.request().postDataJSON() as Envoi['corps'];
		const gardes = membres.map((m, i) => ({
			...LIEE.membres[0],
			...m,
			id: m.id ?? 90 + i,
			lien_a_revoir: ecart && m.user_id === 7,
		}));
		return route.fulfill({ json: { ok: true, ...CS, membres: gardes } });
	});
}

test('« Délier » attend la fin de l’envoi, et part ensuite', async ({ page }) => {
	//  Cliqué pendant l'envoi, il ne partait qu'au suivant : la fiche se repliait sans lien,
	//  « enregistrée », et le serveur l'avait gardé (#4408).
	const { envois, conseil, lie, delier } = await modifierLaFicheLiee(page);
	await conseilEnregistre(page);
	let repondre = () => {};
	const reponse = new Promise<void>((suite) => (repondre = suite));
	await page.route('**/api/admin/annuaire/cs', async (route) => {
		await reponse;
		await route.fallback();
	});
	await enregistrer(conseil, envois);
	await expect(delier).toBeDisabled();
	repondre();
	await expect(delier).toHaveCount(0);
	await conseil.getByRole('button', { name: 'Modifier' }).last().click();
	await expect(lie).toHaveText(/Inscrit lié : Anne DURAND/);
	await delier.click();
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois.length).toBe(2);
	expect(envois[1].corps.membres[0]).toMatchObject({ user_id: null, lien_retire: true });
});

test('sans réponse à la frappe, la confirmation suit l’enregistrement', async ({ page }) => {
	const { envois, conseil, boite, prenom, nom, delier } = await modifierLaFicheLiee(page);
	await conseilEnregistre(page, true);
	await page.route('**/api/admin/annuaire/rapprochement*', (route) =>
		route.fulfill({ status: 503, json: { detail: 'Indisponible' } }),
	);
	await prenom.fill('Paul');
	await nom.fill('Martin');
	await enregistrer(conseil, envois);
	await expect(boite).toContainText('Anne DURAND');
	await boite.getByRole('button', { name: 'Revenir à la fiche' }).click();
	await expect(delier).toBeVisible();
	//  L'enregistrement est fait, lien compris : quitter la page le garderait sans un mot (#4408).
	await expect(page.locator('.toast-warning')).toContainText('reste liée à Anne DURAND');
	//  Un lien gardé ne se redemande pas à chaque enregistrement.
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await boite.getByRole('button', { name: 'Garder le lien' }).click();
	await expect.poll(() => envois.length).toBe(2);
	await expect(boite).toHaveCount(0);
	await expect(delier).toHaveCount(0);
});

test('un lien gardé autrefois ne se redemande pas au chargement suivant', async ({ page }) => {
	const [membre] = LIEE.membres;
	const gardee = { ...membre, prenom: 'Paul', nom: 'Martin', lien_a_revoir: true };
	const envois = await ouvrir(page, SYNDIC, { ...CS, membres: [gardee] });
	await conseilEnregistre(page, true);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: 'Modifier' }).last().click();
	await enregistrer(conseil, envois);
	await expect(ficheOuverte(conseil).prenom).toHaveCount(0);
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('une frappe sur une autre fiche n’écarte pas la question en attente', async ({ page }) => {
	const [liee] = LIEE.membres;
	const jean = { prenom: 'Jean', nom: 'Bernard' };
	const seconde = { ...CS.membres[0], ...jean, id: 32, nom_affiche: nomServi(jean) };
	const envois = await ouvrir(page, SYNDIC, { ...CS, membres: [liee, seconde] });
	const lents: (() => void)[] = [];
	await page.route('**/api/admin/annuaire/rapprochement*', async (route) => {
		const p = new URL(route.request().url()).searchParams;
		if (p.get('user_id') === '7') await new Promise<void>((suite) => lents.push(suite));
		await route.fulfill({ json: rapproche(p) });
	});
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	const modifier = (nomme: string) =>
		conseil
			.locator('.carte-membre')
			.filter({ hasText: nomme })
			.getByRole('button', { name: 'Modifier' })
			.first();
	const { prenom, nom } = ficheOuverte(conseil);
	await modifier('DURAND').click();
	await prenom.fill('Paul');
	await nom.fill('Martin');
	await expect.poll(() => lents.length).toBe(2);
	await modifier('BERNARD').click();
	await prenom.fill('Jeanne');
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	lents.forEach((suite) => suite());
	await expect(page.getByRole('dialog')).toContainText('Anne DURAND');
	expect(envois).toHaveLength(0);
});

test('un prénom corrigé sur une fiche liée ne demande rien', async ({ page }) => {
	const { envois, conseil, prenom } = await modifierLaFicheLiee(page);
	await prenom.fill('Annie');
	await enregistrer(conseil, envois);
	expect(envois[0].corps.membres[0]).toMatchObject({ user_id: 7, lien_retire: false });
});

test('un membre ajouté garde son identifiant à l’enregistrement suivant', async ({ page }) => {
	//  Sans lui, le serveur le recrée — et relie la fiche qu'on vient de délier (#4386).
	const envois = await ouvrir(page);
	await conseilEnregistre(page);
	const { conseil, ...fiche } = await nouveauMembre(page);
	await saisirJeanBernard(fiche);
	await enregistrer(conseil, envois);
	await conseil.locator('.header-summary').getByRole('button', { name: 'Modifier' }).click();
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois.length).toBe(2);
	expect(envois[1].corps.membres.map((m) => m.id)).toEqual([31, 91]);
});

test('un serveur qui ne répond plus à la frappe ne retient pas l’enregistrement', async ({
	page,
}) => {
	const { envois, conseil, boite, prenom, nom } = await modifierLaFicheLiee(page);
	await conseilEnregistre(page, true);
	//  Ni le rapprochement, ni le nom rendu pour l'annonce : aucune réponse, jamais.
	await retenirApi(page, (chemin) =>
		['/api/admin/annuaire/rapprochement', '/api/noms/affiche'].includes(chemin),
	);
	await prenom.fill('Paul');
	await nom.fill('Martin');
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois.length, { timeout: 12_000 }).toBe(1);
	//  La question reste posée, après l'enregistrement qui l'a révélée.
	await expect(boite).toContainText('Anne DURAND', { timeout: 12_000 });
});
