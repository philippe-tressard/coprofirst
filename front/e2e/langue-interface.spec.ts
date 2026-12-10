/**
 *  La LANGUE de l'interface (#3299, chantier bilingue #3291).
 *
 *  Le français reste la langue de qui n'a rien choisi : c'est l'application d'avant le
 *  chantier, et tous les autres specs la jouent (`locale: 'fr-FR'`).
 *  Ce spec juge ce que le chantier ajoute : un compte qui a choisi l'anglais voit
 *  l'habillage et les écrans sans session en anglais, `<html lang>` compris, et le
 *  réglage du Profil enregistre le choix puis recharge la page.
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
		await expect(page.getByRole('button', { name: 'Se connecter' })).toBeVisible();
		await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
	});

	test('le Profil montre « Français » retenu', async ({ page }) => {
		await simulerApi(page);
		await page.goto('/profil');
		await attendreHydratation(page);
		await expect(page.getByRole('heading', { name: 'Langue', exact: true })).toBeVisible();
		await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
	});
});

//  La GARDE de l'option A (#3299, arbitrée dans #3291) : un appareil en anglais, sans
//  choix du compte, garde le français jusqu'au lot 6 (#3301), qui allumera
//  `SUIVRE_L_APPAREIL` (`#lib/i18n`) et retournera ce test. Le serveur répond déjà
//  « en » d'après `Accept-Language` : c'est le front qui ne le suit pas encore.
test.describe('Un appareil en anglais, sans choix du compte', () => {
	test.use({ locale: 'en-GB' });

	async function simulerAppareilAnglais(page: Page) {
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/langue') return { ...LANGUE_ANGLAISE, choix: null };
			if (chemin === '/api/auth/me') return { ...MEMBRE_CS, langue: null };
			return undefined;
		});
	}

	test('la connexion reste en français', async ({ page }) => {
		await simulerAppareilAnglais(page);
		await page.goto('/auth/connexion');
		await attendreHydratation(page);
		await expect(page.getByRole('button', { name: 'Se connecter' })).toBeVisible();
		await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
	});

	test('le Profil reste en français, « Français » retenu', async ({ page }) => {
		await simulerAppareilAnglais(page);
		await page.goto('/profil');
		await attendreHydratation(page);
		await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
		await expect(page.getByRole('heading', { name: 'Langue', exact: true })).toBeVisible();
		await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
	});
});

test.describe('Un compte qui a choisi l’anglais', () => {
	test('voit la connexion en anglais', async ({ page }) => {
		await simulerAnglais(page);
		await page.goto('/auth/connexion');
		await attendreHydratation(page);
		await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
		await expect(page.getByRole('link', { name: 'Forgot your password?' })).toBeVisible();
		await expect(page.locator('html')).toHaveAttribute('lang', 'en');
	});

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
		await page.locator('label.pastille', { has: radio }).click();
		expect((await envoi).postDataJSON()).toEqual({ langue: 'en' });
		await rechargement;
		await page.waitForLoadState();
		//  Le rechargement a effacé le témoin posé dans la page.
		expect(
			await page.evaluate(() => (window as unknown as { temoin?: number }).temoin ?? null),
		).toBeNull();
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
		await page.locator('label.pastille', { has: radio }).click();
		await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
		await expect(page.getByRole('alert')).toBeVisible();
		expect(await page.evaluate(() => (window as unknown as { temoin?: number }).temoin)).toBe(1);
	});
});
