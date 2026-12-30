/*
 *  **L'Espace CS rangé en quatre rubriques (arbitrage n° 135).**
 *
 *  Le motif est celui de l'administration (`admin-groupes.spec.ts`) : une rangée de
 *  rubriques, puis les onglets de la rubrique ouverte. Ce test tient ce qui peut se
 *  perdre sans un mot : un onglet rangé hors de sa rubrique ne disparaît pas, il
 *  dédouble un nom de rubrique ; et l'adresse d'un onglet doit ouvrir la sienne.
 */
import { expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';

/** Les quatre rubriques, dans l'ordre, et leur première adresse — le compte peut suivre. */
const QUATRE = ['📥 À traiter', '🏠 Lots & occupants', '🔑 Accès & matériel', '📣 Conseil'].map(
	(nom) => new RegExp(`^ *${nom} *[0-9]* *$`),
);

test.beforeEach(async ({ page }) => {
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? MEMBRE_CS : undefined));
});

test('quatre rubriques, et seuls les onglets de la rubrique ouverte', async ({ page }) => {
	const rubriques = page.locator('nav.groupes .groupe');
	const onglets = page.locator('.tabs .tab-btn');

	await page.goto('/espace-cs');
	await expect(rubriques).toHaveText(QUATRE);
	await expect(page.locator('.groupe[aria-current="true"]')).toContainText('À traiter');
	await expect(onglets).toHaveText([/Comptes & accès/, /Courriels dossiers/]);

	//  Une rubrique est un lien vers son premier onglet.
	await rubriques.filter({ hasText: 'Lots & occupants' }).click();
	await expect(page).toHaveURL(/\/espace-cs\/fiches$/);
	await expect(onglets).toHaveText([/Fiches/, /Baux/, /Plan des lots/]);

	await rubriques.filter({ hasText: 'Accès & matériel' }).click();
	await expect(page).toHaveURL(/\/espace-cs\/badges$/);
	await expect(onglets).toHaveText([/Badges & télécommandes/, /Matériel & clés/]);

	await rubriques.filter({ hasText: 'Conseil' }).click();
	await expect(page).toHaveURL(/\/espace-cs\/reporting$/);
	await expect(onglets).toHaveText([/Reporting/, /Annonces Hall/, /Annuaire CS & Syndic/]);
});

test('l’adresse d’un onglet ouvre sa rubrique', async ({ page }) => {
	await page.goto('/espace-cs/badges');
	await expect(page.locator('.groupe[aria-current="true"]')).toContainText('Accès & matériel');
	await expect(page.locator('.tab-btn.active')).toContainText('Badges & télécommandes');
});

test('au doigt : pas de défilement de page, cibles de 44 px @mise-en-page', async ({
	page,
	isMobile,
}) => {
	test.skip(!isMobile, 'mesure tactile : profil mobile seulement');
	await page.goto('/espace-cs/fiches');
	await expect(page.locator('.tabs .tab-btn').first()).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page);
	for (const cible of [page.locator('nav.groupes .groupe'), page.locator('.tabs .tab-btn')]) {
		const boite = await cible.first().boundingBox();
		expect(boite?.height ?? 0).toBeGreaterThanOrEqual(44);
	}
});
