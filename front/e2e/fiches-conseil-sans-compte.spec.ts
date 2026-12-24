/*
 *  **La fiche d'une personne SANS compte (#3972)** — la recherche et chaque nom y mènent, son
 *  adresse ne porte pas son nom, et ses sections ne promettent rien qu'un compte seul donne.
 */
import { attendreHydratation, expect, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { simulerFiches } from './fiches-conseil-donnees';

test('la recherche ouvre la fiche d’une personne sans compte, et le retour garde les filtres', async ({
	page,
}) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches?bail=true');
	await attendreHydratation(page);
	await page
		.getByRole('list', { name: 'Fiches trouvées' })
		.getByRole('link', { name: /Paul ROUSSEL/ })
		.click();
	await expect(page).toHaveURL(/\?bail=true&sans-compte=bail-3$/);

	await expect(page.getByRole('heading', { name: 'Paul ROUSSEL' })).toBeVisible();
	const sommaire = page.getByRole('navigation', { name: 'Sommaire de la fiche' });
	await expect(sommaire.getByRole('listitem')).toHaveText([
		'Identité et contact',
		'Lots et liens (1)',
		'Baux (1)',
		'Badges et télécommandes (0)',
		'À vérifier (1)',
	]);
	const identite = page.getByRole('region', { name: /Identité et contact/ });
	await expect(identite).toContainText('Un bail en cours');
	await expect(identite.getByRole('link', { name: '06 00 00 00 01' })).toBeVisible();
	await expect(identite.getByRole('link', { name: '06 00 00 00 09' })).toBeVisible();
	//  Un compte au même nom est montré, sans être tenu pour la même personne.
	await expect(identite.getByRole('link', { name: 'Paul ROUSSEL' })).toHaveAttribute(
		'href',
		/personne=9/,
	);

	//  Son propriétaire, sans compte lui aussi, a sa fiche ; son propre nom ne renvoie à rien.
	const lots = page.getByRole('region', { name: /Lots et liens/ });
	await expect(lots.getByRole('link', { name: 'Odile ZELLER' })).toHaveAttribute(
		'href',
		/sans-compte=fichier-12/,
	);
	await expect(lots.getByRole('link', { name: 'Paul ROUSSEL' })).toHaveCount(0);
	await expect(page.getByRole('link', { name: 'Exporter en PDF' })).toHaveAttribute(
		'href',
		'/api/admin/fiches/sans-compte/bail-3/pdf',
	);

	//  Le lot remplace la référence dans l'adresse, et la fiche du lot ramène à la personne.
	await lots.getByRole('link', { name: 'Logement (lot 214)', exact: true }).click();
	await expect(page).toHaveURL(/\?bail=true&lot=12$/);
	const personnes = page.getByRole('region', { name: /Personnes liées/ });
	await personnes.getByRole('link', { name: 'Paul ROUSSEL' }).click();
	await expect(page.getByRole('heading', { name: 'Paul ROUSSEL' })).toBeVisible();
	await page.getByRole('link', { name: /Retour à la recherche/ }).click();
	await expect(page).toHaveURL(/\?bail=true$/);
});

test('une référence illisible rend la recherche', async ({ page }) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches?sans-compte=nimporte');
	await attendreHydratation(page);
	await expect(page.getByRole('list', { name: 'Fiches trouvées' })).toBeVisible();
});

test('la fiche sans compte tient dans la largeur de l’écran @mise-en-page', async ({ page }) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches?sans-compte=bail-3');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'Paul ROUSSEL' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'la fiche d’une personne sans compte');
});
