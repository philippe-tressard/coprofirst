/*
 *  **Google et Apple** (#3775, lot 2) — entrer, s'inscrire sans mot de passe, lier, retirer.
 *
 *  Le fournisseur est simulé : l'adresse où l'écran s'en va ramène aussitôt à la page de
 *  retour, le code dans le fragment, comme le fait le relais de l'installation. Ce que le
 *  serveur VÉRIFIE — jeton signé, `state`, `nonce`, onglet — est éprouvé par
 *  `api/tests/test_oidc.py` et `test_identites_externes.py`. Ici, l'écran :
 *  - n'offre que ce que l'installation sert, et rien sans réglage ;
 *  - rend le secret du départ au retour, et sort le code de la barre d'adresse ;
 *  - sur une identité inconnue, laisse choisir — jamais un rapprochement sur l'adresse ;
 *  - inscrit sans mot de passe ; lie en redemandant le mot de passe.
 */
import type { Page } from '@playwright/test';
import type { EntreeIdentite, IdentiteLiee } from '../src/lib/api/identites';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import type { Ecriture } from './ressource-simulee';

const google = { code: 'google', nom: 'Google' };
const apple = { code: 'apple', nom: 'Apple' };
const RETOUR = { etat: 'copro.aleatoire', code: 'code-google', navigateur: 'secret-onglet' };
const LIEN: IdentiteLiee = {
	id: 7,
	fournisseur: 'google',
	nom: 'Google',
	cree_le: '2026-12-20T10:00:00',
	utilisee_le: null,
};
const INCONNUE = {
	fournisseur: 'google',
	utilisateur: null,
	inscription: 'jeton-inscription',
	email: 'nouvelle@exemple.test',
} satisfies EntreeIdentite;

interface Simulation {
	fournisseurs?: { code: string; nom: string }[];
	liens?: () => IdentiteLiee[];
	entree?: unknown;
	/**  Le fragment que le fournisseur fait revenir ; sans code, la personne a renoncé. */
	fragment?: string;
}

/**  L'API et le fournisseur, simulés. Rend les écritures reçues. */
async function simuler(
	page: Page,
	{
		fournisseurs = [google, apple],
		liens = () => [],
		entree = INCONNUE,
		fragment = `etat=${RETOUR.etat}&code=${RETOUR.code}`,
	}: Simulation = {},
): Promise<Ecriture[]> {
	const ecritures: Ecriture[] = [];
	await simulerApi(page);
	await page.route(
		(url) =>
			url.pathname.startsWith('/api/auth/identites') || url.pathname === '/api/auth/register',
		(route) => {
			const requete = route.request();
			const chemin = new URL(requete.url()).pathname;
			const methode = requete.method();
			if (methode === 'GET')
				return route.fulfill({
					json: chemin.endsWith('/fournisseurs') ? fournisseurs : liens(),
				});
			ecritures.push({ methode, chemin, corps: requete.postDataJSON() });
			if (methode === 'DELETE') return route.fulfill({ status: 204, body: '' });
			if (chemin.endsWith('/depart'))
				return route.fulfill({
					json: {
						adresse: `/auth/retour-identite#${fragment}`,
						navigateur: RETOUR.navigateur,
					},
				});
			if (chemin.endsWith('/connexion')) return route.fulfill({ json: entree });
			if (chemin.endsWith('/liaison')) return route.fulfill({ status: 201, json: LIEN });
			return route.fulfill({ status: 201, json: MEMBRE_CS });
		},
	);
	return ecritures;
}

const carte = (page: Page) =>
	page.locator('section', { has: page.getByRole('heading', { name: 'Google et Apple' }) });

async function continuerAvecGoogle(page: Page, depuis = '/auth/connexion') {
	await page.goto(depuis);
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Continuer avec Google' }).click();
}

test('sans réglage, ni la connexion, ni l’inscription, ni le Profil n’en parlent', async ({
	page,
}) => {
	await simuler(page, { fournisseurs: [] });
	for (const ecran of ['/auth/connexion', '/auth/inscription']) {
		const lus = page.waitForResponse('**/api/auth/identites/fournisseurs');
		await page.goto(ecran);
		await attendreHydratation(page);
		await lus;
		await expect(page.locator('#password')).toBeVisible();
		await expect(page.getByRole('button', { name: /Continuer avec/ })).toHaveCount(0);
	}
	await page.goto('/profil');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'Passkeys' })).toBeVisible();
	await expect(carte(page)).toHaveCount(0);
});

test('une liste refusée laisse la connexion telle quelle, avec l’adresse où l’on allait', async ({
	page,
}) => {
	await simuler(page);
	await page.route('**/api/auth/identites/fournisseurs', (route) =>
		route.fulfill({ status: 401, json: {} }),
	);
	const refus = page.waitForResponse('**/api/auth/identites/fournisseurs');
	await page.goto('/auth/connexion?next=%2Fconsignes');
	await refus;
	await attendreHydratation(page);
	await expect(page.getByRole('button', { name: 'Se connecter', exact: true })).toBeVisible();
	await expect(page).toHaveURL(/\?next=%2Fconsignes$/);
});

test('un compte lié entre, et va où il allait', async ({ page }) => {
	const ecritures = await simuler(page, {
		entree: { ...INCONNUE, utilisateur: MEMBRE_CS, inscription: null },
	});
	await continuerAvecGoogle(page, '/auth/connexion?next=%2Fnotifications');

	await expect(page).toHaveURL(/\/notifications$/);
	expect(ecritures).toEqual([
		{
			methode: 'POST',
			chemin: '/api/auth/identites/connexion/depart',
			corps: { fournisseur: 'google' },
		},
		{ methode: 'POST', chemin: '/api/auth/identites/connexion', corps: RETOUR },
	]);
});

test('une identité inconnue laisse choisir, puis s’inscrit sans mot de passe', async ({ page }) => {
	const ecritures = await simuler(page);
	await continuerAvecGoogle(page);

	await expect(page.getByText(/n’est encore lié à aucun compte de ce site/)).toBeVisible();
	//  Le code ne reste ni dans l'adresse ni dans l'historique.
	expect(new URL(page.url()).hash).toBe('');
	await expect(page.getByRole('link', { name: 'J’ai déjà un compte' })).toHaveAttribute(
		'href',
		'/auth/connexion',
	);
	await page.getByRole('link', { name: 'Créer un compte avec Google' }).click();

	await expect(page.locator('#email')).toHaveValue(INCONNUE.email);
	await expect(page.getByText(/aucun mot de passe à choisir/)).toBeVisible();
	await expect(page.locator('#password')).toHaveCount(0);
	await page.locator('#prenom').fill('Camille');
	await page.locator('#nom').fill('EXEMPLE');
	await page.getByLabel(/Profil d'utilisateur/).selectOption('aidant');
	await page.locator('#prenom-aide').fill('Dominique');
	await page.locator('#nom-aide').fill('EXEMPLE');
	await page.locator('.rgpd-box input[type="checkbox"]').check();
	await page.getByRole('button', { name: 'Créer mon compte' }).click();

	await expect(page.locator('.alert-success')).toContainText('Demande envoyée');
	expect(ecritures.at(-1)).toMatchObject({
		chemin: '/api/auth/register',
		corps: {
			email: INCONNUE.email,
			password: null,
			identite_externe: { jeton: 'jeton-inscription', navigateur: RETOUR.navigateur },
		},
	});
});

test('à l’inscription, on peut revenir au mot de passe', async ({ page }) => {
	await simuler(page);
	await continuerAvecGoogle(page, '/auth/inscription');
	await page.getByRole('link', { name: 'Créer un compte avec Google' }).click();
	await page.getByRole('button', { name: 'Choisir plutôt un mot de passe' }).click();
	await expect(page.locator('#password')).toBeVisible();
	//  Et le choix tient après un rechargement.
	await page.reload();
	await attendreHydratation(page);
	await expect(page.locator('#password')).toBeVisible();
});

test('renoncer chez le fournisseur se dit, et n’envoie rien', async ({ page }) => {
	const ecritures = await simuler(page, { fragment: `etat=${RETOUR.etat}` });
	await continuerAvecGoogle(page);
	await expect(page.locator('.alert-error')).toContainText('La connexion a été interrompue');
	expect(ecritures.map((e) => e.chemin)).toEqual(['/api/auth/identites/connexion/depart']);
});

test('un retour qui n’est pas parti de cet onglet n’envoie rien', async ({ page }) => {
	const ecritures = await simuler(page);
	await page.goto(`/auth/retour-identite#etat=${RETOUR.etat}&code=${RETOUR.code}`);
	await attendreHydratation(page);
	await expect(page.locator('.alert-error')).toContainText('La connexion a été interrompue');
	expect(ecritures).toEqual([]);
});

test('sans mot de passe, le Profil envoie le lien pour en choisir un, et ne le redemande nulle part', async ({
	page,
}) => {
	await simuler(page);
	await page.route('**/api/auth/me', (route) =>
		route.fulfill({ json: { ...MEMBRE_CS, sans_mot_de_passe: true } }),
	);
	const demandes: unknown[] = [];
	await page.route('**/api/auth/mot-de-passe-oublie', (route) => {
		demandes.push(route.request().postDataJSON());
		return route.fulfill({ status: 204, body: '' });
	});
	await page.goto('/profil');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'Choisir un mot de passe' })).toBeVisible();
	await page.getByRole('button', { name: 'Ajouter une passkey' }).click();
	await page.getByRole('button', { name: 'Lier un compte' }).click();
	await expect(page.getByLabel(/mot de passe/i)).toHaveCount(0);
	await page.getByRole('button', { name: 'Recevoir le lien' }).first().click();
	await expect(page.getByText(/Un lien vient de partir/)).toBeVisible();
	expect(demandes).toEqual([{ email: MEMBRE_CS.email }]);
});

test('au Profil, lier redemande le mot de passe, puis revient au Profil', async ({ page }) => {
	let liens: IdentiteLiee[] = [];
	const ecritures = await simuler(page, { liens: () => liens });
	await page.goto('/profil');
	await attendreHydratation(page);
	await carte(page).getByRole('button', { name: 'Lier un compte' }).click();
	const enregistrer = carte(page).getByRole('button', { name: 'Enregistrer' });
	await carte(page).locator('#identite-mot-de-passe').fill('Mot-De-Passe-2026');
	await expect(enregistrer).toBeDisabled();
	await carte(page)
		.getByLabel(/Compte à lier/)
		.selectOption('google');
	liens = [LIEN];
	await enregistrer.click();

	await expect(page).toHaveURL(/\/profil$/);
	await expect(page.getByText('Google est lié à votre compte.')).toBeVisible();
	await expect(carte(page).getByText('Pas encore utilisé')).toBeVisible();
	expect(ecritures).toEqual([
		{
			methode: 'POST',
			chemin: '/api/auth/identites/liaison/depart',
			corps: { fournisseur: 'google', mot_de_passe: 'Mot-De-Passe-2026' },
		},
		{ methode: 'POST', chemin: '/api/auth/identites/liaison', corps: RETOUR },
	]);
});

test('une liaison refusée se dit au Profil, sans renouveler la session ni rejouer', async ({
	page,
}) => {
	const appels: string[] = [];
	await simuler(page);
	page.on('request', (r) => {
		if (r.method() === 'POST') appels.push(new URL(r.url()).pathname);
	});
	await page.route('**/api/auth/identites/liaison', (route) =>
		route.fulfill({ status: 400, json: { detail: 'Le lien n’a pas abouti.' } }),
	);
	await page.goto('/profil');
	await attendreHydratation(page);
	await carte(page).getByRole('button', { name: 'Lier un compte' }).click();
	await carte(page).locator('#identite-mot-de-passe').fill('Mot-De-Passe-2026');
	await carte(page)
		.getByLabel(/Compte à lier/)
		.selectOption('google');
	await carte(page).getByRole('button', { name: 'Enregistrer' }).click();
	await expect(page.getByText('Le lien n’a pas abouti.')).toBeVisible();
	await expect(page.getByRole('link', { name: 'Retour au profil' })).toBeVisible();
	expect(appels.filter((c) => c === '/api/auth/identites/liaison')).toHaveLength(1);
	expect(appels).not.toContain('/api/auth/refresh');
});

test('un lien se retire après confirmation', async ({ page }) => {
	let liens = [LIEN];
	const ecritures = await simuler(page, { liens: () => liens });
	await page.goto('/profil');
	await attendreHydratation(page);
	//  Google est déjà lié : l'ajout nomme celui qui reste.
	await expect(carte(page).getByRole('button', { name: 'Lier mon compte Apple' })).toBeVisible();
	liens = [];
	await carte(page).getByRole('button', { name: 'Retirer le lien avec Google' }).click();
	const boite = page.getByRole('dialog');
	await expect(boite.getByText(/Vos autres appareils seront déconnectés/)).toBeVisible();
	await boite.getByRole('button', { name: 'Retirer' }).click();
	await expect(carte(page).getByText('Aucun compte lié pour le moment.')).toBeVisible();
	expect(ecritures).toEqual([{ methode: 'DELETE', chemin: '/api/auth/identites/7', corps: null }]);
});
