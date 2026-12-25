/*
 *  **La passkey de l'administrateur inscrit après le lot 1b** (#3775).
 *
 *  Un compte créé après la livraison qui porte le rôle Admin présente sa passkey à chaque
 *  connexion. Côté serveur, `api/tests/test_passkey_admin.py` éprouve la règle (session
 *  restreinte, mot de passe seul refusé, lien de secours). Ici, l'écran :
 *  - sans passkey, le compte est mené à l'enregistrement, la page demandée en mémoire ;
 *  - avec une, le mot de passe seul reçoit un refus qui offre le lien de secours ;
 *  - le lien de secours ne retire les passkeys que sur un geste, jamais à l'ouverture.
 *  Le compte et l'API sont simulés.
 */
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { DEFI, poserAppareil, REPONSE } from './appareil-passkey';

test('un administrateur sans passkey l’enregistre avant d’entrer, puis va où il allait', async ({
	page,
}) => {
	await poserAppareil(page, 'present');
	let marque = true;
	const ecritures: [string, unknown][] = [];
	await simulerApi(page, (chemin) =>
		chemin === '/api/auth/me'
			? { ...MEMBRE_CS, passkey_exigee: true, passkey_a_enregistrer: marque }
			: chemin === '/api/auth/passkeys'
				? []
				: undefined,
	);
	await page.route(
		(url) => url.pathname.startsWith('/api/auth/passkeys'),
		async (route) => {
			const { pathname } = new URL(route.request().url());
			if (route.request().method() === 'GET') return route.fulfill({ status: 200, json: [] });
			ecritures.push([pathname, route.request().postDataJSON()]);
			if (pathname.endsWith('/defi')) return route.fulfill({ status: 200, json: DEFI });
			marque = false;
			return route.fulfill({
				status: 201,
				json: { id: 1, nom: 'Mon téléphone', cree_le: '2026-12-21T09:00:00', utilisee_le: null },
			});
		},
	);

	await page.goto('/notifications');
	await expect(page).toHaveURL(/\/auth\/passkey-obligatoire\?next=%2Fnotifications$/);
	await attendreHydratation(page);
	await expect(page.locator('.auth-header p')).toHaveText('Enregistrer votre passkey');
	await expect(page.locator('nav')).toHaveCount(0);

	//  L'aide est repliée. Elle renvoie au lien de secours : pour ce compte, le mot de passe
	//  seul n'ouvre rien.
	const aide = page.locator('details');
	const secours = aide.getByText(/choisissez « J’ai perdu l’appareil de ma passkey »/);
	await expect(secours).toBeHidden();
	await aide.locator('summary').click();
	await expect(secours).toBeVisible();
	await expect(aide.getByText(/Connectez-vous avec votre mot de passe/)).toHaveCount(0);

	//  La boîte d'ajout est ouverte d'emblée.
	await page.getByLabel(/Nom de la passkey/).fill('Mon téléphone');
	await page.locator('#passkey-mot-de-passe').fill('Mot-De-Passe-2026');
	await page.getByRole('button', { name: 'Enregistrer' }).click();

	await expect(page).toHaveURL(/\/notifications$/);
	expect(ecritures).toEqual([
		['/api/auth/passkeys/defi', { mot_de_passe: 'Mot-De-Passe-2026' }],
		['/api/auth/passkeys', { nom: 'Mon téléphone', reponse: REPONSE }],
	]);
});

test('un compte qui n’a rien à enregistrer ne passe pas par cet écran', async ({ page }) => {
	await simulerApi(page);
	await page.goto('/auth/passkey-obligatoire');
	await expect(page).toHaveURL(/\/tableau-de-bord$/);
});

test('le mot de passe seul d’un administrateur à passkey offre le lien de secours', async ({
	page,
}) => {
	await page.route('**/api/auth/login', (route) =>
		route.fulfill({
			status: 403,
			json: {
				detail: 'Ce compte d’administrateur se connecte avec sa passkey.',
				code: 'passkey_exigee_a_la_connexion',
			},
		}),
	);
	let demande: unknown = null;
	await page.route('**/api/auth/passkeys/secours', async (route) => {
		demande = route.request().postDataJSON();
		await route.fulfill({ status: 204 });
	});
	await page.goto('/auth/connexion');
	await attendreHydratation(page);
	await page.locator('#email').fill('admin@exemple.test');
	await page.locator('#password').fill('Mot-De-Passe-2026');
	await page.locator('button[type="submit"]').click();

	await expect(page.locator('.alert-error')).toContainText('se connecte avec sa passkey');
	await page.getByRole('button', { name: 'J’ai perdu l’appareil de ma passkey' }).click();
	await expect(page.getByText(/Un lien vient de partir à votre adresse/)).toBeVisible();
	expect(demande).toEqual({ email: 'admin@exemple.test', mot_de_passe: 'Mot-De-Passe-2026' });
});

test('le lien de secours ne retire les passkeys que sur le geste', async ({ page }) => {
	await simulerApi(page);
	const servis: unknown[] = [];
	await page.route('**/api/auth/passkeys/secours/servir', async (route) => {
		servis.push(route.request().postDataJSON());
		await route.fulfill({ status: 204 });
	});
	await page.goto('/auth/passkeys-secours?jeton=jeton-temoin');
	await attendreHydratation(page);
	//  Une messagerie qui ouvre le lien pour l'analyser ne le consomme pas.
	expect(servis).toEqual([]);

	await page.getByRole('button', { name: 'Retirer mes passkeys' }).click();
	await expect(page.getByText(/Les passkeys de votre compte sont retirées/)).toBeVisible();
	expect(servis).toEqual([{ jeton: 'jeton-temoin' }]);
});
