/*
 *  **Toute la carte d'un sondage mène à sa fiche** (#3828).
 *
 *  La carte de Communauté › Sondages s'ouvre par un lien étiré sous son contenu
 *  (`ListeSondages`, #1329). Or l'en-tête de carte (`EnteteCarte`) est lui-même
 *  positionné, et rendu APRÈS le lien : il passait dessus et prenait tous les clics.
 *  La carte ne s'ouvrait plus — ni par le titre, ni par l'aperçu, ni par la date —, et
 *  la fiche, seule à montrer les résultats provisoires, était devenue inaccessible.
 *
 *  Le clic se fait AU POINTEUR (`cliquerAuCentre`). Les gestes de la carte restent
 *  au-dessus du lien : ils sont éprouvés aussi.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { cliquerAuCentre, ligneSondage } from './sondage-simule';

const QUESTION = 'Faut-il repeindre le hall ?';

const LIGNE = ligneSondage({
	question: QUESTION,
	description: '<p>Un avis général, sans engagement.</p>',
});

const FICHE = {
	...LIGNE,
	options: [
		{ id: 31, libelle: 'Oui', ordre: 0, champ_libre: false, nb_votes: 3, part: 75 },
		{ id: 32, libelle: 'Non', ordre: 1, champ_libre: false, nb_votes: 1, part: 25 },
	],
	mon_vote: null,
	commentaires: [],
	resultats_visibles: true,
};

async function simulerSondage(page: Page) {
	await simulerApi(page, (chemin) => (chemin === '/api/sondages' ? [LIGNE] : undefined));
	//  Enregistré APRÈS `simulerApi` : Playwright applique la route la plus récente.
	await page.route('**/api/sondages/7', (route) =>
		route.fulfill({
			status: 200,
			contentType: 'application/json',
			body: JSON.stringify(FICHE),
		}),
	);
}

const carte = (page: Page) => page.locator('.sondage-card').filter({ hasText: QUESTION });

for (const [quoi, zone] of [
	['le titre', (page: Page) => carte(page).getByText(QUESTION)],
	['l’aperçu', (page: Page) => carte(page).getByText('Un avis général')],
	['l’état', (page: Page) => carte(page).getByText('Ouvert', { exact: true })],
	['la date', (page: Page) => carte(page).locator('.gouttiere')],
] as const) {
	test(`un clic sur ${quoi} ouvre la fiche du sondage`, async ({ page }) => {
		await simulerSondage(page);
		await page.goto('/sondages');
		await attendreHydratation(page);

		await cliquerAuCentre(page, zone(page));
		await expect(page).toHaveURL(/\/sondages\/7$/);
		await expect(page.getByText('Résultats provisoires', { exact: false })).toBeVisible();
	});
}

test('les gestes de la carte restent au-dessus du lien', async ({ page }) => {
	await simulerSondage(page);
	await page.goto('/sondages');
	await attendreHydratation(page);

	await cliquerAuCentre(page, page.getByRole('button', { name: 'Modifier ce sondage' }));
	await expect(page).toHaveURL(/\/sondages$/);
	await expect(page.getByLabel('Libellé de la réponse 1')).toBeVisible();
});
