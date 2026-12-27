/*
 *  **L'inscription nomme le responsable que dit la politique servie (#3303).**
 *
 *  Elle l'écrivait en dur, et contredisait la page qu'elle cite. Le paragraphe vient du point 1
 *  de `GET /config/legal/politique_confidentialite` ; sans lui, l'écran y renvoie et ne nomme
 *  personne. Les durées sont tenues par `api/tests/test_inscription_information_rgpd.py`.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { attendreToutEnAnglais, simulerAnglais } from './anglais';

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
	for (const visible of ['Finalité', 'Droit d’opposition', 'Vos autres droits'])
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

/** La politique telle que la sert l'API : traduite, ou restée en français (#4203). */
const servie = (langue: 'fr' | 'en') => ({
	cle: 'politique_confidentialite',
	langue,
	langue_interface: 'en',
	fait_foi: 'fr',
	html:
		langue === 'en'
			? '<h2>1. Data controller</h2><p>The data controller is the Example residence.</p>'
			: '<h2>1. Responsable du traitement</h2><p>Le responsable du traitement est la résidence Exemple.</p>',
	avis: null,
	lien_version_qui_fait_foi: null,
});

for (const langue of ['en', 'fr'] as const)
	test(`l’encadré se lit en anglais, la politique servie en « ${langue} »`, async ({ page }) => {
		await simulerAnglais(page, {});
		const demandes: string[] = [];
		await page.route(POLITIQUE, (route) => {
			demandes.push(new URL(route.request().url()).searchParams.get('langue') ?? '');
			return route.fulfill({ json: servie(langue) });
		});
		await page.goto('/auth/inscription');
		await attendreHydratation(page);
		const bloc = page.locator(information);
		await expect(bloc).toContainText('Right to object: you can object at any time');
		//  Un paragraphe resté en français garde son intitulé anglais, et dit sa langue.
		await expect(bloc).toHaveText(
			langue === 'en'
				? /^\s*The data controller is the Example residence\./
				: /^\s*Data controller:\s+Le responsable du traitement est la résidence Exemple\./,
		);
		await expect(bloc.locator(`span[lang="${langue}"]`)).toHaveCount(1);
		await expect(bloc).toContainText('the French version is the authoritative one');
		expect(demandes.at(-1)).toBe('en');
		await attendreToutEnAnglais(page, 'inscription');
	});
