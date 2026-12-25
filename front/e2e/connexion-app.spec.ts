/*
 *  **Se connecter à l'app par le navigateur** (#3905) — ce que la page montre, ce qu'elle
 *  envoie, et ce qu'elle rend à l'app.
 *
 *  L'appareil et le serveur sont simulés, et l'adresse de retour aussi : `coprofirst.fr` ne
 *  reçoit aucune requête d'un test. Ce que le serveur VÉRIFIE est éprouvé par
 *  `api/tests/test_connexion_app.py`. Ici :
 *  - ouvrir la page n'appelle aucune des trois routes, et le fragment quitte l'adresse ;
 *  - le retour porte le code, la demande et l'émetteur, sans `Referer` ;
 *  - dans un Custom Tab, rien ne part avant le toucher ;
 *  - une session ouverte dans le navigateur n'y change rien, ni son absence ;
 *  - un refus se dit sur place : ni renouvellement de session, ni départ.
 *  Le retour se joue aussi sous WebKit (`@moteur`) : c'est lui qui rend la main sur iPhone.
 */
import type { Page, Request } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { DEFI, poserAppareil, REPONSE } from './appareil-passkey';

const CONDENSE = 'C'.repeat(43);
const ETAT = 'E'.repeat(43);
const RETOUR = 'https://retour.exemple.test/app/retour';
const REMIS = { code: 'code-de-l-app', emetteur: 'https://residence.example', retour: RETOUR };
const FRAGMENT = `defi=${CONDENSE}&state=${ETAT}`;
const ATTENDU = `${RETOUR}#${new URLSearchParams({
	code: REMIS.code,
	state: ETAT,
	iss: REMIS.emetteur,
})}`;

interface Traces {
	/**  Les appels à l'API d'authentification, dans l'ordre. */
	appels: { chemin: string; corps: unknown }[];
	/**  Les chargements de l'adresse de retour. */
	departs: Request[];
}

interface Ouverture {
	fragment?: string;
	refus?: boolean;
	/**  Le navigateur a-t-il une session ouverte sur le site ? */
	session?: boolean;
}

async function ouvrir(
	page: Page,
	{ fragment = FRAGMENT, refus = false, session = true }: Ouverture = {},
): Promise<Traces> {
	const traces: Traces = { appels: [], departs: [] };
	await simulerApi(page);
	if (!session)
		await page.route('**/api/auth/me', (route) =>
			route.fulfill({ status: 401, json: { detail: 'Non authentifié' } }),
		);
	await page.route(/\/api\/auth\/(app\/|refresh)/, (route) => {
		const requete = route.request();
		const chemin = new URL(requete.url()).pathname;
		traces.appels.push({ chemin, corps: requete.postDataJSON() });
		if (chemin.endsWith('/defi')) return route.fulfill({ json: DEFI });
		return refus
			? route.fulfill({ status: 401, json: { detail: 'Passkey non reconnue.' } })
			: route.fulfill({ json: REMIS });
	});
	await page.route(`${RETOUR}*`, (route) => {
		traces.departs.push(route.request());
		return route.fulfill({ contentType: 'text/html', body: '<p>retour</p>' });
	});
	await page.goto(`/auth/connexion-app#${fragment}`);
	await attendreHydratation(page);
	return traces;
}

const continuer = (page: Page) => page.getByRole('button', { name: 'Continuer avec ma passkey' });
const revenir = (page: Page) => page.getByRole('link', { name: 'Revenir dans l’app' });

test('ouvrir la page n’appelle rien, et le fragment quitte l’adresse', async ({ page }) => {
	await poserAppareil(page, 'present');
	const { appels, departs } = await ouvrir(page);
	await expect(continuer(page)).toBeVisible();
	await expect(page.getByText('Ne continuez que si vous venez de le demander')).toBeVisible();
	await expect(page).toHaveURL(/\/auth\/connexion-app$/);
	await expect(page.locator('input[type="password"]')).toHaveCount(0);
	expect(appels).toEqual([]);
	expect(departs).toEqual([]);
});

for (const session of [true, false]) {
	const cas = session ? 'une session ouverte' : 'aucune session';

	test(`${cas} : la passkey mène à l’app, avec le code, la demande et l’émetteur @moteur`, async ({
		page,
	}) => {
		await poserAppareil(page, 'present');
		const { appels, departs } = await ouvrir(page, { session });
		await continuer(page).click();
		await expect(page).toHaveURL(ATTENDU);
		expect(appels).toEqual([
			{ chemin: '/api/auth/app/defi', corps: { code_challenge: CONDENSE } },
			{ chemin: '/api/auth/app/code', corps: { reponse: REPONSE } },
		]);
		expect(departs).toHaveLength(1);
		expect(await departs[0].headerValue('referer')).toBeNull();
	});

	test(`${cas} : un refus se dit, sans renouveler de session ni partir`, async ({ page }) => {
		await poserAppareil(page, 'present');
		const { appels, departs } = await ouvrir(page, { refus: true, session });
		await continuer(page).click();
		await expect(page.getByRole('alert')).toContainText('Passkey non reconnue.');
		await expect(continuer(page)).toBeEnabled();
		await expect(page).toHaveURL(/\/auth\/connexion-app$/);
		expect(appels.map((a) => a.chemin)).toEqual(['/api/auth/app/defi', '/api/auth/app/code']);
		expect(departs).toEqual([]);
	});
}

//  Dans la session éphémère d'iOS, cette sonde répondait non alors que la passkey marchait
//  (essais du 25/12/2026) : s'y fier cacherait le geste à ceux pour qui la page existe.
test('un appareil qui se dit sans vérification de la personne garde le geste', async ({ page }) => {
	await poserAppareil(page, 'present');
	await page.addInitScript(() => {
		Object.assign(window.PublicKeyCredential, {
			isUserVerifyingPlatformAuthenticatorAvailable: () => Promise.resolve(false),
			isConditionalMediationAvailable: () => Promise.resolve(false),
		});
	});
	await ouvrir(page);
	await continuer(page).click();
	await expect(page).toHaveURL(ATTENDU);
});

test('dans un Custom Tab, rien ne part avant le toucher @moteur', async ({ page }) => {
	await poserAppareil(page, 'present');
	const { departs } = await ouvrir(page, { fragment: `${FRAGMENT}&voie=lien` });
	await continuer(page).click();
	await expect(revenir(page)).toHaveAttribute('href', ATTENDU);
	expect(departs).toEqual([]);
	await revenir(page).click();
	await expect(page).toHaveURL(ATTENDU);
	expect(await departs[0].headerValue('referer')).toBeNull();
});

test('passé une minute, la demande a expiré et le bouton disparaît', async ({ page }) => {
	await page.clock.install();
	await poserAppareil(page, 'present');
	const { departs } = await ouvrir(page, { fragment: `${FRAGMENT}&voie=lien` });
	await continuer(page).click();
	await expect(revenir(page)).toBeVisible();
	await page.clock.fastForward(61_000);
	await expect(page.getByRole('alert')).toContainText('La demande a expiré');
	await expect(revenir(page)).toHaveCount(0);
	expect(departs).toEqual([]);
});

test('un geste annulé sur l’appareil ne s’affiche pas comme une erreur', async ({ page }) => {
	await poserAppareil(page, 'annule');
	const { appels } = await ouvrir(page);
	await continuer(page).click();
	await expect.poll(() => appels.length).toBe(1);
	await expect(continuer(page)).toBeEnabled();
	await expect(page.getByRole('alert')).toHaveCount(0);
});

for (const [cas, fragment] of Object.entries({
	'sans fragment': '',
	'un condensé trop court': `defi=${'C'.repeat(42)}&state=${ETAT}`,
	'sans demande': `defi=${CONDENSE}`,
	'un caractère hors alphabet': `defi=${'C'.repeat(42)}%2B&state=${ETAT}`,
}))
	test(`${cas} : la page renvoie à l’app, sans rien offrir`, async ({ page }) => {
		await poserAppareil(page, 'present');
		const { appels } = await ouvrir(page, { fragment });
		await expect(page.getByRole('alert')).toContainText('Cette page s’ouvre depuis l’app.');
		await expect(continuer(page)).toHaveCount(0);
		expect(appels).toEqual([]);
	});

test('un navigateur sans passkeys le dit', async ({ page }) => {
	await poserAppareil(page, 'absent');
	await ouvrir(page);
	await expect(page.getByRole('alert')).toContainText('ne sait pas présenter une passkey');
	await expect(continuer(page)).toHaveCount(0);
});
