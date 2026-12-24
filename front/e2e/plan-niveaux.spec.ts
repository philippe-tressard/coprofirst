/*
 *  **La vue « Plan » de l'Espace CS (#3931)** : les niveaux dessinés se lisent. L'éditeur de
 *  l'administration : `plan-editeur.spec.ts`.
 *
 *  Ce que le test tient :
 *    1. un niveau dessiné ouvre la vue « Plan », sur son bâtiment et son étage ; toucher un lot
 *       le nomme et mène à sa fiche ;
 *    2. `?lot=` ouvre l'étage du lot, la coupe s'il n'est pas dessiné ; la recherche aussi ;
 *    3. les étages montent de gauche à droite, le sous-sol commun compris, et un box a des
 *       murs (#3992) ;
 *    4. le plan tient dans la largeur de l'écran.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { pastille, reponse } from './plan-donnees';

async function lire(page: Page, suite = '') {
	await simulerApi(page, reponse);
	await page.goto(`/espace-cs/plan-lots${suite}`);
	await attendreHydratation(page);
}

test('un niveau dessiné s’ouvre en plan ; toucher un lot le nomme et mène à sa fiche', async ({
	page,
}) => {
	await lire(page);
	//  Le niveau le plus proche du sol s'ouvre, et les étages montent de gauche à droite.
	const plan = page.getByRole('group', { name: 'Plan : Bât. 1 (D), 1er étage' });
	await expect(plan).toBeVisible();
	await expect(
		page.getByRole('group', { name: 'Étage', exact: true }).getByRole('button'),
	).toHaveText(['SS 2', '1er étage', '2ème étage']);
	await expect(pastille(page, 'Plan')).toHaveClass(/active/);
	await expect(page.getByText('Rue Inventée')).toBeVisible();

	await pastille(page, '2ème étage').click();
	await expect(page.getByRole('group', { name: 'Plan : Bât. 1 (D), 2ème étage' })).toBeVisible();
	await pastille(page, '1er étage').click();
	await plan.getByRole('button', { name: 'Logement (lot 812)' }).click();
	await expect(page.getByRole('link', { name: 'Fiche : Logement (lot 812)' })).toHaveAttribute(
		'href',
		'/espace-cs/fiches?lot=12',
	);

	await pastille(page, 'Résidence').click();
	await expect(page.getByRole('img', { name: /à l’échelle/ })).toBeVisible();

	await pastille(page, 'Coupe').click();
	await expect(page).toHaveURL(/vue=coupe/);
	await expect(page.getByRole('heading', { name: 'Bât. 1 (D)' })).toBeVisible();
});

test('l’adresse et la recherche ouvrent l’étage du lot, ou la coupe s’il n’est pas dessiné', async ({
	page,
}) => {
	await lire(page, '?lot=12');
	const plan = page.getByRole('group', { name: 'Plan : Bât. 1 (D), 1er étage' });
	await expect(plan.getByRole('button', { name: 'Logement (lot 812)' })).toHaveAttribute(
		'aria-pressed',
		'true',
	);

	await page.getByRole('searchbox').fill('821');
	await expect(page.getByRole('group', { name: 'Plan : Bât. 1 (D), 2ème étage' })).toBeVisible();
	await page.getByRole('searchbox').fill('813');
	await expect(page.getByText('dont 1 pas encore dessiné')).toBeVisible();

	await page.goto('/espace-cs/plan-lots?lot=13');
	await attendreHydratation(page);
	await expect(page.locator('#lot-13')).toHaveAttribute('aria-current', 'location');
});

test('un sous-sol commun se lit à gauche des étages, et un box y a des murs', async ({ page }) => {
	await lire(page);
	await expect(pastille(page, 'Commun')).toHaveCount(0);
	await pastille(page, 'SS 2').click();
	await expect(pastille(page, 'Bât. 1 (D)')).toHaveClass(/active/);
	//  La légende seule doit dire lequel est lequel : un fond et un trait à chacun (#4019).
	const cases = ['Box', 'Parking'].map((nom) =>
		page
			.getByRole('listitem')
			.filter({ hasText: new RegExp(`^${nom}$`) })
			.locator('.pastille'),
	);
	const styles = await Promise.all(
		cases.map((c) =>
			c.evaluate((e) => {
				const s = getComputedStyle(e);
				return { fond: s.backgroundColor, trait: parseFloat(s.borderTopWidth) };
			}),
		),
	);
	expect(styles[0].fond).not.toBe(styles[1].fond);
	expect(styles[0].trait).toBeGreaterThan(styles[1].trait);
	const plan = page.getByRole('group', { name: /^Plan : / });
	const epaisseur = (n: number) =>
		plan
			.locator('polygon.zone')
			.nth(n)
			.evaluate((z) => parseFloat(getComputedStyle(z).strokeWidth));
	expect(await epaisseur(0)).toBeGreaterThan(await epaisseur(1));
});

test('un local dit son nom, et la légende nomme les repères posés', async ({ page }) => {
	await lire(page);
	await pastille(page, 'SS 2').click();
	const plan = page.getByRole('group', { name: /^Plan : / });
	await expect(plan.getByText('Local vélos', { exact: true })).toBeVisible();
	await expect(plan.locator('[data-signe]')).toHaveCount(2);
	await expect(plan.getByText('Sortie', { exact: true })).toBeVisible();
	//  La flèche est tournée vers la droite.
	await expect(plan.locator('[data-signe] .icone').nth(1)).toHaveAttribute(
		'transform',
		/^rotate\(90\)/,
	);
	for (const nom of ['Local technique', 'Extincteur', 'Sortie du parking'])
		await expect(page.getByRole('listitem').filter({ hasText: nom })).toBeVisible();
});

test('le plan d’un niveau tient dans la largeur de l’écran @mise-en-page', async ({ page }) => {
	await lire(page);
	await expect(page.getByRole('group', { name: /^Plan : / })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'le plan d’un niveau');
});
