/*
 *  **L'inscription nomme le responsable que dit la politique servie (#3303).**
 *
 *  Elle l'écrivait en dur, et contredisait la page qu'elle cite. Le paragraphe vient du point 1
 *  de `GET /config/legal/politique_confidentialite` ; sans lui, l'écran y renvoie et ne nomme
 *  personne. Les durées sont tenues par `api/tests/test_inscription_information_rgpd.py`.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';

const POLITIQUE = '**/api/config/legal/politique_confidentialite*';
const information = '.rgpd-info';

test('le responsable est celui du point 1 de la politique', async ({ page }) => {
	await simulerApi(page);
	await page.route(POLITIQUE, (route) =>
		route.fulfill({
			json: {
				cle: 'politique_confidentialite',
				langue: 'fr',
				langue_interface: 'fr',
				fait_foi: 'fr',
				html:
					'<p>Avis.</p><h2>1. Responsable du traitement</h2>' +
					'<p>Le responsable du traitement est <strong>la résidence Exemple</strong> : contact@exemple.test.</p>' +
					'<p>Sous-traitant.</p><h2>2. Données</h2><p>Autre.</p>',
				avis: null,
				lien_version_qui_fait_foi: null,
			},
		}),
	);
	await page.goto('/auth/inscription');
	await attendreHydratation(page);
	const bloc = page.locator(information);
	await expect(bloc).toHaveText(
		/^\s*Le responsable du traitement est la résidence Exemple : contact@exemple\.test\./,
	);
	await expect(bloc).not.toContainText('Sous-traitant');
});

test('sans la politique, l’écran y renvoie et ne nomme personne', async ({ page }) => {
	await simulerApi(page);
	await page.route(POLITIQUE, (route) => route.fulfill({ status: 500, json: {} }));
	await page.goto('/auth/inscription');
	await attendreHydratation(page);
	await expect(page.locator(information)).toContainText(
		'son nom et son adresse sont au point 1 de la politique de confidentialité.',
	);
});

test('l’essentiel se lit sans geste, le détail s’ouvre au clavier', async ({ page }) => {
	await simulerApi(page);
	await page.goto('/auth/inscription');
	await attendreHydratation(page);
	const bloc = page.locator(information);
	for (const visible of ['Finalités', 'Droit d’opposition', 'Vos autres droits'])
		await expect(bloc.getByText(visible)).toBeVisible();
	await expect(bloc.getByRole('link', { name: 'Voir la politique complète' })).toBeVisible();
	// Le droit d'opposition se présente à part (RGPD, art. 21-4) : rien d'autre dans son paragraphe.
	await expect(bloc.locator('p', { hasText: 'Droit d’opposition' }).locator('strong')).toHaveCount(
		1,
	);

	const replie = bloc.getByText('Conservation');
	await expect(replie).toBeHidden();
	await expect(bloc.getByText('Base légale')).toBeHidden();
	await bloc.getByText('Voir le détail').focus();
	await page.keyboard.press('Enter');
	await expect(replie).toBeVisible();
	await expect(bloc).toContainText('2 ans sans connexion');
	await page.keyboard.press('Enter');
	await expect(replie).toBeHidden();
});
