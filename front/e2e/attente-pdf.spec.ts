/*
 *  **Un PDF qui se prépare se voit, puis il s'ouvre** (#4099).
 *
 *  Un PDF se compose en une à vingt secondes ; le guide et les consignes s'ouvraient
 *  dans un onglet blanc, et le clic paraissait perdu. Ce que ces tests tiennent, sur ce
 *  que l'utilisateur VOIT : le sablier clignote sur le bouton cliqué, un second clic ne
 *  relance rien, le PDF s'ouvre — par une boîte quand le navigateur refuse l'onglet —,
 *  et un échec se dit. Le manuel en ligne, fichier statique, porte sa propre copie de la
 *  règle : les mêmes gestes y sont éprouvés, dans les deux langues.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';

type Fenetre = typeof window & { ouverts: string[]; refuser: number };

/** `window.open` observé ; les `refuser` premiers appels rendent `null`, comme un onglet bloqué. */
async function observerOnglets(page: Page, refuser = 0) {
	await page.addInitScript((n) => {
		const f = window as Fenetre;
		f.ouverts = [];
		f.refuser = n;
		window.open = (url) => {
			if (f.refuser-- > 0) return null;
			f.ouverts.push(String(url));
			return window;
		};
	}, refuser);
	return () => page.evaluate(() => (window as Fenetre).ouverts);
}

/** Le PDF retenu jusqu'à `liberer`, et le nombre de fois où il a été demandé. */
async function retenirPdf(page: Page, chemin: string, status = 200) {
	let liberer = () => {};
	const retenu = new Promise<void>((r) => (liberer = r));
	const demandes: string[] = [];
	await page.route(
		(url) => url.pathname === chemin,
		async (route) => {
			demandes.push(route.request().url());
			await retenu;
			await route.fulfill(
				status === 200
					? { status, contentType: 'application/pdf', body: '%PDF-1.7' }
					: { status, contentType: 'application/json', body: '{"detail":"panne"}' },
			);
		},
	);
	return { demandes, liberer: () => liberer() };
}

const GUIDE = '/api/manuel/pdf';
const CONSIGNES = '/api/admin/fiche-arrivant';

test('le guide de la FAQ : le sablier clignote, un seul envoi, puis le PDF s’ouvre', async ({
	page,
}) => {
	const ouverts = await observerOnglets(page);
	await simulerApi(page);
	const { demandes, liberer } = await retenirPdf(page, GUIDE);
	await page.goto('/faq');
	await attendreHydratation(page);

	const lien = page.getByRole('link', { name: 'en PDF' });
	await expect(lien.locator('.icone-attente')).toHaveCount(0);
	await lien.click();
	await expect(lien).toHaveAttribute('aria-busy', 'true');
	const sablier = lien.locator('.icone-attente');
	await expect(sablier).toBeVisible();
	await expect(sablier).toHaveCSS('animation-name', /clignote-attente$/);
	await lien.click();

	liberer();
	await expect(lien).toHaveAttribute('aria-busy', 'false');
	await expect(sablier).toHaveCount(0);
	await expect.poll(ouverts).toEqual([expect.stringMatching(/^blob:/)]);
	expect(demandes).toHaveLength(1);
});

test('les consignes de l’accueil : onglet refusé, une boîte ouvre le PDF', async ({ page }) => {
	const ouverts = await observerOnglets(page, 1);
	await simulerApi(page);
	const { liberer } = await retenirPdf(page, CONSIGNES);
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);

	const lien = page.getByRole('link', { name: /Consignes de la copropriété/ });
	await lien.click();
	await expect(lien.locator('.icone-attente')).toBeVisible();
	liberer();

	const boite = page.getByRole('dialog', { name: 'Votre PDF est prêt' });
	await expect(boite).toBeVisible();
	expect(await ouverts()).toEqual([]);
	await boite.getByRole('button', { name: 'Ouvrir le PDF' }).click();
	await expect(boite).toHaveCount(0);
	await expect.poll(ouverts).toEqual([expect.stringMatching(/^blob:/)]);
});

test('un PDF impossible se dit, et le bouton se rend', async ({ page }) => {
	const ouverts = await observerOnglets(page);
	await simulerApi(page);
	const { liberer } = await retenirPdf(page, CONSIGNES, 500);
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);

	const lien = page.getByRole('link', { name: /Consignes de la copropriété/ });
	await lien.click();
	liberer();
	await expect(page.getByText(/Une erreur est survenue/)).toBeVisible();
	await expect(lien).toHaveAttribute('aria-busy', 'false');
	expect(await ouverts()).toEqual([]);
});

//  Sur l'écran d'accueil d'un iPhone, le système montre le fichier remis, sans autre clic.
test('site posé sur l’écran d’accueil : le fichier est remis au système, sous son nom', async ({
	page,
}) => {
	const ouverts = await observerOnglets(page);
	await page.addInitScript(() => Object.defineProperty(navigator, 'standalone', { value: true }));
	await simulerApi(page);
	await page.route(
		(url) => url.pathname === GUIDE,
		(route) =>
			route.fulfill({
				status: 200,
				contentType: 'application/pdf',
				headers: {
					'Content-Disposition':
						'inline; filename="manuel-residence.pdf"; filename*=UTF-8\'\'manuel-r%C3%A9sidence.pdf',
				},
				body: '%PDF-1.7',
			}),
	);
	await page.goto('/faq');
	await attendreHydratation(page);
	const recu = page.waitForEvent('download');
	await page.getByRole('link', { name: 'en PDF' }).click();
	expect((await recu).suggestedFilename()).toBe('manuel-résidence.pdf');
	expect(await ouverts()).toEqual([]);
});

test('mouvement réduit : le sablier reste, immobile', async ({ page }) => {
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await simulerApi(page);
	await retenirPdf(page, CONSIGNES);
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);
	const lien = page.getByRole('link', { name: /Consignes de la copropriété/ });
	await lien.click();
	await expect(lien.locator('.icone-attente')).toHaveCSS('animation-name', 'none');
});

test('le guide du menu mobile prévient aussi', async ({ page, isMobile }) => {
	test.skip(!isMobile, 'le menu latéral n’a pas l’entrée PDF');
	const ouverts = await observerOnglets(page);
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? MEMBRE_CS : undefined));
	const { liberer } = await retenirPdf(page, GUIDE);
	await page.goto('/sondages');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Menu' }).click();
	const lien = page.getByRole('link', { name: 'Guide PDF' });
	await lien.click();
	await expect(lien.locator('.icone-attente')).toBeVisible();
	liberer();
	await expect.poll(ouverts).toHaveLength(1);
});

for (const [langue, manuel, lienPdf, ouvrir] of [
	['fr', '/manuel-utilisateur.html', 'Télécharger en PDF', 'Ouvrir le PDF'],
	['en', '/manuel-utilisateur.en.html', /PDF/, 'Open the PDF'],
] as const) {
	test(`le manuel en ligne (${langue}) : son PDF se prépare à vue, puis s’ouvre`, async ({
		page,
	}) => {
		const ouverts = await observerOnglets(page, 1);
		await simulerApi(page);
		const { demandes, liberer } = await retenirPdf(page, GUIDE);
		await page.goto(manuel);

		const lien = page.locator('.hero').getByRole('link', { name: lienPdf });
		await lien.click();
		await expect(lien).toHaveAttribute('aria-busy', 'true');
		expect(await lien.evaluate((el) => getComputedStyle(el, '::before').animationName)).toBe(
			'clignote-attente',
		);
		await lien.click();
		liberer();

		const boite = page.getByRole('dialog');
		await boite.getByRole('button', { name: ouvrir }).click();
		await expect(boite).toHaveCount(0);
		await expect(lien).not.toHaveAttribute('aria-busy');
		await expect.poll(ouverts).toEqual([expect.stringMatching(/^blob:/)]);
		expect(demandes).toHaveLength(1);
		expect(new URL(demandes[0]).searchParams.get('langue')).toBe(langue);
	});
}
