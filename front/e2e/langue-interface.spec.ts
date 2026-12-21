/**
 *  La LANGUE de l'interface (#3299, chantier bilingue #3291).
 *
 *  La langue suit le compte, sinon l'appareil (#3301) : tous les autres specs jouent un
 *  appareil français (`locale: 'fr-FR'`). Ce spec juge ce que le chantier ajoute : un
 *  appareil en anglais sans choix du compte, et un compte qui a choisi l'anglais, voient
 *  l'habillage et les écrans sans session en anglais, `<html lang>` compris ; un compte qui
 *  a choisi le français le garde ; le réglage du Profil (« Automatique », « Français »,
 *  « English ») enregistre le choix puis recharge la page.
 *
 *  Le serveur de développement n'a pas d'API (`PUBLIC_API_URL` absent) : la page part en
 *  français, et le navigateur relit `GET /langue` au montage — le repli du rendu serveur
 *  sans réponse (`+layout.svelte`). La lecture serveur se juge au HTML servi.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';

//  Sans réponse simulée, `GET /langue` rend une liste vide (`simulerApi`) : une réponse
//  qui n'en est pas une, que `langueAAppliquer` lit comme le français. Les autres specs
//  passent par là ; ce spec simule la réponse d'un compte qui a choisi l'anglais.
const LANGUE_ANGLAISE = { langue: 'en', choix: 'en', langues: ['fr', 'en'], par_defaut: 'fr' };

/** Le réglage de la langue au Profil : le thème y a aussi sa pastille « Automatique ». */
const reglage = (page: Page) => page.locator('section.carte-langue');

/** L'API simulée, pour un compte qui a choisi l'anglais. */
async function simulerAnglais(page: Page) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/langue') return LANGUE_ANGLAISE;
		if (chemin === '/api/auth/me') return { ...MEMBRE_CS, langue: 'en' };
		return undefined;
	});
}

test.describe('Le HTML servi', () => {
	test('porte la langue de la page, jamais son repère', async ({ page }) => {
		const html = await (await page.request.get('/auth/connexion')).text();
		expect(html).toContain('<html lang="fr" ');
		expect(html, 'aucun repère laissé en clair').not.toContain('%langue%');
	});
});

test.describe('Sans choix, tout reste en français', () => {
	test('la connexion', async ({ page }) => {
		await simulerApi(page);
		await page.goto('/auth/connexion');
		await attendreHydratation(page);
		await expect(page.getByRole('button', { name: 'Se connecter', exact: true })).toBeVisible();
		await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
	});

	test('le Profil montre « Automatique » retenu, et la langue qu’il suit', async ({ page }) => {
		await simulerApi(page);
		await page.goto('/profil');
		await attendreHydratation(page);
		await expect(page.getByRole('heading', { name: 'Langue', exact: true })).toBeVisible();
		await expect(reglage(page).getByRole('radio', { name: 'Automatique' })).toBeChecked();
		await expect(page.getByText('(actuellement : Français)')).toBeVisible();
	});
});

//  L'option A est levée (#3301) : tous les écrans sont traduits, et un appareil en anglais,
//  sans choix du compte, reçoit l'anglais que le serveur lui sert d'après `Accept-Language`.
test.describe('Un appareil en anglais, sans choix du compte', () => {
	test.use({ locale: 'en-GB' });

	async function simulerAppareilAnglais(page: Page) {
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/langue') return { ...LANGUE_ANGLAISE, choix: null };
			if (chemin === '/api/auth/me') return { ...MEMBRE_CS, langue: null };
			return undefined;
		});
	}

	test('voit la connexion en anglais', async ({ page }) => {
		await simulerAppareilAnglais(page);
		await page.goto('/auth/connexion');
		await attendreHydratation(page);
		await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible();
		await expect(page.locator('html')).toHaveAttribute('lang', 'en');
	});

	test('voit le Profil en anglais, « Automatic » retenu', async ({ page }) => {
		await simulerAppareilAnglais(page);
		await page.goto('/profil');
		await attendreHydratation(page);
		await expect(page.locator('html')).toHaveAttribute('lang', 'en');
		await expect(page.getByRole('heading', { name: 'Language', exact: true })).toBeVisible();
		await expect(reglage(page).getByRole('radio', { name: 'Automatic' })).toBeChecked();
		await expect(page.getByText('(currently: English)')).toBeVisible();
	});

	test('un compte qui a choisi le français le garde', async ({ page }) => {
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/langue') return { ...LANGUE_ANGLAISE, langue: 'fr', choix: 'fr' };
			if (chemin === '/api/auth/me') return { ...MEMBRE_CS, langue: 'fr' };
			return undefined;
		});
		await page.goto('/profil');
		await attendreHydratation(page);
		await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
		await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
	});
});

test.describe('Un compte qui a choisi l’anglais', () => {
	test('voit la connexion en anglais', async ({ page }) => {
		await simulerAnglais(page);
		await page.goto('/auth/connexion');
		await attendreHydratation(page);
		await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible();
		await expect(page.getByRole('link', { name: 'Forgot your password?' })).toBeVisible();
		await expect(page.locator('html')).toHaveAttribute('lang', 'en');
	});

	//  Le sous-titre de la connexion (#3354) : le texte du produit, que le seed pose, se
	//  traduit ; celui que la copropriété a réécrit reste en français, et le dit. Le fait
	//  vient de l'API (`login_sous_titre_reecrit`), jamais d'une comparaison dans l'écran.
	for (const [reecrit, attendu, lang] of [
		['0', 'Your residence’s online space', null],
		['1', 'Résidence des Tilleuls', 'fr'],
	] as const) {
		test(`voit le sous-titre ${reecrit === '1' ? 'réécrit en français' : 'du produit en anglais'}`, async ({
			page,
		}) => {
			await simulerApi(page, (chemin) => {
				if (chemin === '/api/langue') return LANGUE_ANGLAISE;
				if (chemin === '/api/config')
					return {
						login_sous_titre:
							reecrit === '1' ? 'Résidence des Tilleuls' : 'Votre espace numérique de résidence',
						login_sous_titre_reecrit: reecrit,
					};
				return undefined;
			});
			await page.goto('/auth/connexion');
			await attendreHydratation(page);
			const sousTitre = page.locator('.auth-header p');
			await expect(sousTitre).toHaveText(attendu);
			if (lang) await expect(sousTitre).toHaveAttribute('lang', lang);
			else await expect(sousTitre).not.toHaveAttribute('lang');
		});
	}

	test('voit l’habillage et le réglage en anglais', async ({ page }) => {
		await simulerAnglais(page);
		await page.goto('/profil');
		await attendreHydratation(page);
		await expect(page.locator('html')).toHaveAttribute('lang', 'en');
		await expect(page.getByRole('heading', { name: 'Language', exact: true })).toBeVisible();
		await expect(page.getByRole('radio', { name: 'English' })).toBeChecked();
		await expect(page.getByRole('link', { name: 'Skip to content' })).toBeAttached();
		await expect(
			page.getByRole('contentinfo').getByRole('link', { name: 'Legal notice' }),
		).toBeVisible();
	});
});

test.describe('Le réglage du Profil', () => {
	test('enregistre le choix sur le compte, puis recharge la page', async ({ page }) => {
		await simulerApi(page);
		await page.goto('/profil');
		await attendreHydratation(page);
		await page.evaluate(() => ((window as unknown as { temoin: number }).temoin = 1));
		const envoi = page.waitForRequest(
			(r) => r.method() === 'PATCH' && r.url().endsWith('/api/auth/me'),
		);
		const rechargement = page.waitForEvent('framenavigated', (f) => f === page.mainFrame());
		const radio = page.getByRole('radio', { name: 'English' });
		await reglage(page).locator('label.pastille', { has: radio }).click();
		expect((await envoi).postDataJSON()).toEqual({ langue: 'en' });
		await rechargement;
		await page.waitForLoadState();
		//  Le rechargement a effacé le témoin posé dans la page.
		expect(
			await page.evaluate(() => (window as unknown as { temoin?: number }).temoin ?? null),
		).toBeNull();
	});

	test('« Automatique » rend le choix à l’appareil : la langue part vide', async ({ page }) => {
		await simulerApi(page, (chemin) =>
			chemin === '/api/auth/me' ? { ...MEMBRE_CS, langue: 'fr' } : undefined,
		);
		await page.goto('/profil');
		await attendreHydratation(page);
		await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
		const envoi = page.waitForRequest(
			(r) => r.method() === 'PATCH' && r.url().endsWith('/api/auth/me'),
		);
		const radio = page.getByRole('radio', { name: 'Automatique', exact: true });
		await reglage(page).locator('label.pastille', { has: radio }).click();
		expect((await envoi).postDataJSON()).toEqual({ langue: '' });
	});

	test('un refus remet la pastille, le dit, et ne recharge pas', async ({ page }) => {
		await simulerApi(page);
		await page.route(
			(url) => url.pathname === '/api/auth/me',
			(route) =>
				route.request().method() === 'PATCH'
					? route.fulfill({ status: 500, contentType: 'application/json', body: '{}' })
					: route.fallback(),
		);
		await page.goto('/profil');
		await attendreHydratation(page);
		await page.evaluate(() => ((window as unknown as { temoin: number }).temoin = 1));
		const radio = page.getByRole('radio', { name: 'English' });
		await reglage(page).locator('label.pastille', { has: radio }).click();
		await expect(reglage(page).getByRole('radio', { name: 'Automatique' })).toBeChecked();
		await expect(page.getByRole('alert')).toBeVisible();
		expect(await page.evaluate(() => (window as unknown as { temoin?: number }).temoin)).toBe(1);
	});
});
