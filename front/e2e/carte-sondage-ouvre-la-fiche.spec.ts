/*
 *  **Toute la carte d'un sondage mène à sa fiche** (#3828).
 *
 *  La carte de Communauté › Sondages s'ouvre par un lien étiré sous son contenu
 *  (`ListeSondages`, #1329). Or l'en-tête de carte (`EnteteCarte`) est lui-même
 *  positionné, et rendu APRÈS le lien : il passait dessus et prenait tous les clics.
 *  La carte ne s'ouvrait plus — ni par le titre, ni par l'aperçu, ni par la date —, et
 *  la fiche, seule à montrer les résultats provisoires, était devenue inaccessible.
 *
 *  Le clic se fait AU POINTEUR, au centre de chaque zone : un `locator.click()` viserait
 *  l'élément lui-même et ne dirait rien de ce qui le recouvre. Les gestes de la carte
 *  restent au-dessus du lien : ils sont éprouvés aussi.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const QUESTION = 'Faut-il repeindre le hall ?';

const LIGNE = {
	id: 7,
	question: QUESTION,
	description: '<p>Un avis général, sans engagement.</p>',
	cloture_le: '2027-04-30T10:00:00',
	cloture_forcee: false,
	resultats_publics: true,
	//  Le compte simulé (`MEMBRE_CS`, id 1) en est l'auteur : les gestes sont offerts.
	auteur_id: 1,
	cree_le: '2026-05-01T10:00:00',
	perimetre_cible: ['résidence'],
	public_cible: ['résidents'],
	nb_votants: 4,
	cloture: false,
	archivee: false,
	assiste_ia: false,
};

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

/** Clique au pointeur, au centre de la zone : ce qui la recouvre reçoit le clic. */
async function cliquerAuCentre(page: Page, zone: ReturnType<Page['locator']>) {
	const boite = await zone.boundingBox();
	expect(boite, 'la zone visée est affichée').not.toBeNull();
	await page.mouse.click(boite!.x + boite!.width / 2, boite!.y + boite!.height / 2);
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
