/*
 *  **`/consignes`, l'adresse envoyée au groupe de la résidence** (#3969).
 *
 *  La fiche est servie par l'API, qui répond un refus en JSON sans session : la page ne la
 *  demande que pour un compte connecté, et le lecteur sans session passe par la connexion,
 *  qui garde l'adresse.
 */
import type { Page } from '@playwright/test';
import { expect, simulerApi, test } from './aides';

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

test('sans session, elle mène à la connexion, qui y revient, sans demander la fiche', async ({
	page,
}) => {
	await simulerApi(page);
	const demandes = await suivreLaFiche(page);
	await page.route(
		(url) => url.pathname.startsWith('/api/auth/'),
		(route) => route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
	);
	await page.goto('/consignes');
	await expect(page).toHaveURL(/\/auth\/connexion\?next=%2Fconsignes$/);
	expect(demandes).toEqual([]);
});
