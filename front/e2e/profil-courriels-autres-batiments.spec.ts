/*
 *  **Le profil ne propose que des cases qui ont un effet** (#4133).
 *
 *  La case courriel « Des autres bâtiments » ne change un envoi que pour le conseil : l'API
 *  le dit (`regle_autres_batiments_mail`), l'écran la montre alors, et seulement alors. Tue,
 *  sa valeur repart INTACTE à l'enregistrement. La cloche garde ses deux cases pour tous.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';

const REGLAGES = {
	mon_batiment_mail: true,
	autres_batiments_mail: true,
	mon_batiment_app: true,
	autres_batiments_app: true,
};

/** Ouvre le profil ; rend les charges que `PATCH /auth/me` a reçues. */
async function ouvrir(page: Page, regle: boolean) {
	const compte = {
		...MEMBRE_CS,
		preferences_notifications: JSON.stringify(REGLAGES),
		regle_autres_batiments_mail: regle,
	};
	const charges: { preferences_notifications: string }[] = [];
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? compte : undefined));
	await page.route(
		(url) => url.pathname === '/api/auth/me',
		async (route) => {
			if (route.request().method() !== 'PATCH') return route.fallback();
			charges.push(route.request().postDataJSON());
			return route.fulfill({ status: 200, json: compte });
		},
	);
	await page.goto('/profil');
	await attendreHydratation(page);
	return charges;
}

for (const { qui, regle, cases } of [
	{ qui: 'un résident', regle: false, cases: 1 },
	{ qui: 'un membre du conseil', regle: true, cases: 2 },
]) {
	test(`la case « Des autres bâtiments » montrée à ${qui}, sa valeur gardée @mise-en-page`, async ({
		page,
	}) => {
		const charges = await ouvrir(page, regle);
		const carte = page.locator('.carte-affichage');
		//  La cloche en porte toujours une ; le courriel, au seul compte où elle agit.
		await expect(carte.getByLabel('Des autres bâtiments')).toHaveCount(cases);
		await expect(
			carte.getByLabel('De mon ou mes bâtiments, et tous les documents publiés'),
		).toHaveCount(2);

		await carte.getByRole('button', { name: 'Enregistrer' }).click();
		await expect.poll(() => charges.length).toBe(1);
		expect(JSON.parse(charges[0].preferences_notifications)).toEqual(REGLAGES);
	});
}
