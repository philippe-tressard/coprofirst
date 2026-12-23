/*
 *  **`/consignes`, l'adresse envoyée au groupe de la résidence** (#3969).
 *
 *  La fiche est servie par l'API, qui répond un refus en JSON sans session : la page ne la
 *  demande que pour un compte connecté, et le lecteur sans session passe par la connexion,
 *  qui garde l'adresse.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';

const FICHE = '/api/admin/fiche-arrivant';

/** Les demandes de la fiche, servie en page simple : un PDF ne se lit pas dans le test. */
async function suivreLaFiche(page: Page): Promise<string[]> {
	const demandes: string[] = [];
	await page.route(
		(url) => url.pathname === FICHE,
		(route) => {
			const { pathname, search } = new URL(route.request().url());
			demandes.push(pathname + search);
			return route.fulfill({ contentType: 'text/html', body: '<h1>La fiche</h1>' });
		},
	);
	return demandes;
}

test('connecté, l’adresse des consignes ouvre la fiche', async ({ page }) => {
	await simulerApi(page);
	const demandes = await suivreLaFiche(page);
	await page.goto('/consignes?src=whatsapp');
	await expect(page.getByRole('heading', { name: 'La fiche' })).toBeVisible();
	expect(demandes).toEqual([`${FICHE}?format=pdf&langue=fr`]);
});

test('sans session, le lecteur se connecte puis arrive sur la fiche ; refusé, il n’en voit rien', async ({
	page,
}) => {
	let session = false;
	await simulerApi(page);
	const demandes = await suivreLaFiche(page);
	const refuse = { status: 401, contentType: 'application/json', body: '{}' };
	await page.route(
		(url) => url.pathname.startsWith('/api/auth/') && !session,
		(route) => route.fulfill(refuse),
	);

	await page.goto('/consignes');
	await expect(page).toHaveURL(/\/auth\/connexion\?next=%2Fconsignes$/);
	await attendreHydratation(page);

	//  Un visiteur sans compte : la connexion est refusée, il reste là.
	const entrer = page.getByRole('button', { name: 'Se connecter', exact: true });
	await page.locator('#email').fill('visiteur@exemple.test');
	await page.locator('input[type="password"]').fill('Un-Secret-2026');
	const reponse = page.waitForResponse((r) => new URL(r.url()).pathname === '/api/auth/login');
	await entrer.click();
	await reponse;
	await expect(entrer).toBeEnabled();
	await expect(page).toHaveURL(/\/auth\/connexion\?next=%2Fconsignes$/);
	expect(demandes).toEqual([]);

	//  Un résident : sa connexion acceptée le ramène à la fiche.
	session = true;
	await page.route(
		(url) => url.pathname === '/api/auth/login',
		(route) => route.fulfill({ json: MEMBRE_CS }),
	);
	await entrer.click();
	await expect(page.getByRole('heading', { name: 'La fiche' })).toBeVisible();
	expect(demandes).toEqual([`${FICHE}?format=pdf&langue=fr`]);
});
