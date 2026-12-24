/*
 *  **L'éditeur des niveaux du plan des lots (#3931)**, sous Admin › Copropriété › Lots.
 *
 *  Ce que le test tient :
 *    1. l'éditeur dessine, coupe, pose une porte, attache un lot, annule — et envoie exactement
 *       ce qui est à l'écran, avec la révision lue ;
 *    2. il dessine comme la page qu'on lira (#3992) : « ESC » sur le dessin, côtés nommés,
 *       porte du lot choisi en rouge, échelle ;
 *    3. un refus du serveur laisse le dessin en place ; quitter sans enregistrer se confirme ;
 *    4. un contrôle mène à la zone en cause ;
 *    5. au téléphone, le plan se lit et ne se dessine pas.
 */
import type { Page } from '@playwright/test';
import type { NiveauPlan, NiveauSaisi } from '../src/lib/api';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { ADMIN, ETAGE_1, pastille, reponse, zone } from './plan-donnees';
import { rect } from './plan-formes';

const toile = (page: Page) => page.getByRole('img', { name: /en cours de dessin/ });

/** Un point du plan, en mètres, à sa place sur l'écran. */
async function surEcran(page: Page, x: number, y: number): Promise<[number, number]> {
	return toile(page).evaluate(
		(svg, [px, py]) => {
			const p = new DOMPoint(px, py).matrixTransform((svg as SVGSVGElement).getScreenCTM()!);
			return [p.x, p.y];
		},
		[x, y],
	);
}

async function glisser(page: Page, de: [number, number], a: [number, number]) {
	await page.mouse.move(...(await surEcran(page, ...de)));
	await page.mouse.down();
	await page.mouse.move(...(await surEcran(page, ...a)), { steps: 5 });
	await page.mouse.up();
}

async function cliquer(page: Page, x: number, y: number) {
	await page.mouse.click(...(await surEcran(page, x, y)));
}

async function ouvrirLEditeur(page: Page) {
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : reponse(chemin)));
	await page.goto('/admin?onglet=lots');
	await attendreHydratation(page);
	await page.getByLabel('Niveau', { exact: true }).selectOption({ label: 'Bât. 1 (D), 1er étage' });
	await expect(toile(page)).toBeVisible();
	await toile(page).scrollIntoViewIfNeeded();
}

const enregistrer = (page: Page) => page.getByRole('button', { name: 'Enregistrer', exact: true });

/** Ce que l'enregistrement envoie. */
async function envoye(page: Page): Promise<NiveauSaisi> {
	const requete = page.waitForRequest(
		(r) => r.method() === 'PUT' && r.url().endsWith('/api/plan/niveaux/1'),
	);
	await enregistrer(page).click();
	return (await requete).postDataJSON() as NiveauSaisi;
}

test.describe('l’éditeur, au bureau', () => {
	test.skip(({ isMobile }) => isMobile, 'le plan se dessine à la souris');

	test('dessiner, couper, attacher et poser une porte : ce qui part est ce qu’on voit', async ({
		page,
	}) => {
		await ouvrirLEditeur(page);
		await expect(enregistrer(page)).toBeDisabled();

		//  Un rectangle approximatif sous le couloir : ses bords s'aimantent au couloir et aux murs.
		await pastille(page, 'Rectangle').click();
		await glisser(page, [0.15, 7.1], [23.9, 11.9]);
		await pastille(page, 'Couper │').click();
		await cliquer(page, 12, 9);
		await pastille(page, 'Porte').click();
		await cliquer(page, 4, 7);

		await pastille(page, 'Choisir').click();
		await cliquer(page, 4, 10);
		await page.getByLabel('Attacher un lot').selectOption({ label: 'Logement (lot 813)' });

		const corps = await envoye(page);
		expect(corps.revision).toBe(4);
		expect(corps.contours).toEqual(ETAGE_1.contours);
		expect(corps.orientations).toEqual(ETAGE_1.orientations);
		expect(corps.zones).toHaveLength(5);
		const neuve = corps.zones.find((z) => z.lot_ids.includes(13))!;
		expect([...neuve.points].sort((a, b) => a[0] - b[0] || a[1] - b[1])).toEqual([
			[0, 7],
			[0, 12],
			[12, 7],
			[12, 12],
		]);
		//  La porte est sur le mur, là où l'on a cliqué — du côté de la zone ou du couloir.
		const portes = corps.zones.flatMap((z) => z.portes);
		expect(portes).toHaveLength(1);
		expect(portes[0][1]).toBe(7);
	});

	test('l’éditeur dessine comme la page qu’on lira', async ({ page }) => {
		await ouvrirLEditeur(page);
		await expect(page.getByText('Rue Inventée', { exact: true })).toBeVisible();
		await expect(toile(page).getByText('10 m', { exact: true })).toBeVisible();

		await pastille(page, 'Rectangle').click();
		await page.getByLabel('Nature à dessiner').selectOption('escalier');
		await glisser(page, [8, 8], [12, 11]);
		await expect(toile(page).getByText('ESC', { exact: true })).toBeVisible();
		await expect(page.getByRole('group', { name: 'Zones du niveau' })).toContainText('Escalier');

		//  La porte du lot choisi ressort en rouge, par-dessus le couloir ; lâché, elle se range.
		await pastille(page, 'Choisir').click();
		await cliquer(page, 4, 2);
		await pastille(page, 'Porte').click();
		await cliquer(page, 4, 5);
		await expect(toile(page).locator('.porte-allumee')).toHaveCount(1);
		await page.keyboard.press('Escape');
		await page.keyboard.press('Escape');
		await expect(toile(page).locator('.porte-allumee')).toHaveCount(0);
	});

	test('annuler et rétablir, au bouton et au clavier', async ({ page }) => {
		await ouvrirLEditeur(page);
		const lignes = page.getByRole('group', { name: 'Zones du niveau' }).getByRole('button');
		await expect(lignes).toHaveCount(4);
		await lignes.filter({ hasText: 'Lot 12' }).click();
		await page.getByRole('button', { name: 'Retirer du plan' }).click();
		await expect(lignes).toHaveCount(3);
		await page.getByRole('button', { name: 'Annuler le dernier geste' }).click();
		await expect(lignes).toHaveCount(4);
		await expect(enregistrer(page)).toBeDisabled();
		await page.getByRole('button', { name: 'Rétablir' }).click();
		await expect(lignes).toHaveCount(3);
		await page.keyboard.press('ControlOrMeta+z');
		await expect(lignes).toHaveCount(4);
	});

	test('un refus du serveur laisse le dessin en place, et quitter se confirme', async ({
		page,
	}) => {
		await ouvrirLEditeur(page);
		await page.route('**/api/plan/niveaux/1', (route) =>
			route.request().method() === 'PUT'
				? route.fulfill({
						status: 409,
						contentType: 'application/json',
						body: JSON.stringify({ detail: 'Ce niveau a changé depuis que vous l’avez ouvert.' }),
					})
				: route.fallback(),
		);
		await cliquer(page, 4, 2);
		await page.getByLabel('Largeur (m)').fill('10');
		await page.getByLabel('Largeur (m)').blur();
		await enregistrer(page).click();
		await expect(page.getByText('Ce niveau a changé depuis')).toBeVisible();
		await expect(page.getByText('Changements non enregistrés')).toBeVisible();
		await expect(page.getByLabel('Largeur (m)')).toHaveValue('10');

		await page.getByRole('link', { name: 'Annuaire' }).first().click();
		await page.getByRole('dialog').getByRole('button', { name: 'Annuler' }).click();
		await expect(page).toHaveURL(/\/admin/);
		await expect(page.getByLabel('Largeur (m)')).toHaveValue('10');
		await page.getByRole('link', { name: 'Annuaire' }).first().click();
		await page.getByRole('button', { name: 'Quitter sans enregistrer' }).click();
		await expect(page).toHaveURL(/\/annuaire/);
	});

	test('une cage à peine dessinée s’enregistre, puis se reporte sur les autres niveaux', async ({
		page,
	}) => {
		await ouvrirLEditeur(page);
		//  Le serveur rend les zones dans l'ordre envoyé, chacune avec son identifiant.
		const rendu: NiveauPlan = {
			...ETAGE_1,
			revision: 5,
			zones: [
				...ETAGE_1.zones,
				zone(77, rect(8, 8, 4, 3), { nature: 'cage', teinte: 'cage', libelle: 'Cage' }),
			],
		};
		const json = (corps: unknown) => ({
			status: 200,
			contentType: 'application/json',
			body: JSON.stringify(corps),
		});
		await page.route('**/api/plan/niveaux/1', (route) =>
			route.request().method() === 'PUT' ? route.fulfill(json(rendu)) : route.fallback(),
		);
		await page.route('**/api/plan/zones/77/reporter', (route) =>
			route.fulfill(
				json({ ...rendu, zones: rendu.zones.map((z) => (z.id === 77 ? { ...z, colonne: 1 } : z)) }),
			),
		);

		await pastille(page, 'Rectangle').click();
		await page.getByLabel('Nature à dessiner').selectOption('cage');
		await glisser(page, [8, 8], [12, 11]);
		const report = page.waitForRequest(
			(r) => r.method() === 'POST' && r.url().endsWith('/api/plan/zones/77/reporter'),
		);
		await page
			.getByRole('button', { name: 'Enregistrer et reporter sur les autres niveaux' })
			.click();
		await report;
		await expect(page.getByText('La cage est posée sur les autres niveaux')).toBeVisible();
		await expect(page.getByLabel('Nature de la zone')).toHaveValue('cage');
		await expect(enregistrer(page)).toBeDisabled();
	});

	test('un contrôle mène à la zone en cause', async ({ page }) => {
		await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : reponse(chemin)));
		await page.goto('/admin?onglet=lots');
		await attendreHydratation(page);
		await expect(page.getByText('4 lots placés sur 5.')).toBeVisible();
		await page.getByRole('button', { name: /À vérifier/ }).click();
		await expect(page.getByText(/Logement \(lot 812\) : dessiné 22\s% plus grand/)).toBeVisible();
		await page.getByRole('button', { name: 'Montrer sur le plan' }).click();
		await expect(toile(page)).toBeInViewport();
		await expect(toile(page).locator('.allume')).toHaveCount(1);
	});
});

test('au téléphone, l’administration lit les contrôles et ne dessine pas', async ({
	page,
}, info) => {
	test.skip(!info.project.use.isMobile, 'au bureau, l’éditeur est offert');
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : reponse(chemin)));
	await page.goto('/admin?onglet=lots');
	await attendreHydratation(page);
	await expect(page.getByText(/se dessine sur un ordinateur/)).toBeVisible();
	await expect(page.getByRole('button', { name: 'Nouveau niveau' })).toBeHidden();
	await page.getByRole('button', { name: /À vérifier/ }).click();
	await expect(page.getByText(/Logement \(lot 812\) : dessiné/)).toBeVisible();
	//  Il ouvrirait un éditeur qui n'est pas montré ici.
	await expect(page.getByRole('button', { name: 'Montrer sur le plan' })).toBeHidden();
});
