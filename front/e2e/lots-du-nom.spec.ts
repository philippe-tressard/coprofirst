/*
 *  **Les lots au seul nom de famille, ou d'un homonyme : le conseil dit lesquels sont à cette personne** (#4231).
 *
 *  Ce que le test tient :
 *    1. à la validation, ils se proposent, jamais cochés d'avance, et le serveur reçoit les cochés —
 *       ou une liste vide, qui veut dire « vus, aucun n'est à elle » ;
 *    2. un mandataire, qui n'a pas de question d'arrivée, les voit aussi ;
 *    3. une liste qui n'a pas pu se lire ne part pas : le serveur sait que rien n'a été montré ;
 *    4. sur la fiche, le bouton les rattache et la fiche se relit ; compte fermé : rien ;
 *    5. qui d'autre porte ce nom se lit avec ses lots, et un homonyme se dit (27/12/2026) ;
 *    6. rien ne déborde en largeur au téléphone (`@mise-en-page`).
 */
import type { Page } from '@playwright/test';
import type { LigneProposee, LotsAuNom } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { FICHE_PERSONNE } from './fiches-conseil-donnees';

const PAUL: LigneProposee = {
	import_id: 40,
	nom_du_fichier: 'NOUVEAU Paul',
	nom_du_lot: 'AP 214',
};
const SEUL: LigneProposee = { import_id: 41, nom_du_fichier: 'NOUVEAU', nom_du_lot: 'CA 12' };
const PROPOSITION: LotsAuNom = {
	lignes: [PAUL, SEUL],
	porteurs: [{ nom_affiche: 'Paul NOUVEAU', lots: ['Logement 321 (lot 312)'], identique: false }],
};
const LISTE = '/api/admin/utilisateurs/8/lots-du-nom';
const TRAITER = '/api/admin/comptes/8/traiter';

function releverEnvois(page: Page, chemin: string): unknown[] {
	const envois: unknown[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && new URL(r.url()).pathname === chemin)
			envois.push(r.postDataJSON());
	});
	return envois;
}

async function ouvrirValidation(
	page: Page,
	statut = 'copropriétaire_résident',
	panne = false,
	proposition = PROPOSITION,
) {
	const compte = { ...MEMBRE_CS, id: 8, nom_affiche: 'Zoé NOUVEAU', statut };
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/comptes-en-attente') return [compte];
		if (chemin === LISTE) return proposition;
		if (chemin === TRAITER) return {};
	});
	if (panne)
		await page.route(`**${LISTE}`, (route) =>
			route.fulfill({
				status: 409,
				contentType: 'application/json',
				body: JSON.stringify({ detail: 'Lecture refusée' }),
			}),
		);
	const envois = releverEnvois(page, TRAITER);
	await page.goto('/espace-cs');
	await attendreHydratation(page);
	await page
		.locator('.pending-row', { hasText: 'Zoé NOUVEAU' })
		.getByRole('button', { name: /Approuver/ })
		.click();
	return envois;
}

const groupe = (page: Page) => page.getByRole('group', { name: 'Lots à ce nom de famille' });

for (const statut of ['copropriétaire_résident', 'mandataire'])
	test(`à la validation (${statut}) : proposés, jamais cochés, et le coché part`, async ({
		page,
	}) => {
		const envois = await ouvrirValidation(page, statut);
		const paul = groupe(page).getByRole('checkbox', { name: /AP 214.*NOUVEAU Paul/ });
		await expect(paul).not.toBeChecked();
		await expect(groupe(page).getByRole('checkbox', { name: /CA 12/ })).not.toBeChecked();
		await page.screenshot({ path: test.info().outputPath('validation.png'), fullPage: true });
		await paul.check();
		await page.getByRole('button', { name: 'Enregistrer' }).click();
		await expect.poll(() => envois).toEqual([{ action: 'valider', import_ids: [40] }]);
	});

test('le conseil lit qui d’autre porte ce nom, avec ses lots', async ({ page }) => {
	await ouvrirValidation(page);
	await expect(page.getByText('Portent aussi ce nom :')).toBeVisible();
	await expect(page.getByText(/Paul NOUVEAU.*Logement 321/)).toBeVisible();
	await expect(page.getByText(/sans nommer cette personne en entier/)).toBeVisible();
});

test('un homonyme : la phrase le dit, et rien n’est coché', async ({ page }) => {
	const porteurs = [{ nom_affiche: 'Zoé NOUVEAU', lots: [], identique: true }];
	await ouvrirValidation(page, undefined, false, { lignes: [PAUL], porteurs });
	await expect(page.getByText(/porte le même nom et le même prénom/)).toBeVisible();
	await expect(page.getByText(/Zoé NOUVEAU.*Aucun lot/)).toBeVisible();
	await expect(groupe(page).getByRole('checkbox')).not.toBeChecked();
});

test('aucun coché : une liste vide part', async ({ page }) => {
	const envois = await ouvrirValidation(page);
	await expect(groupe(page)).toBeVisible();
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois).toEqual([{ action: 'valider', import_ids: [] }]);
});

test('la liste n’a pas pu se lire : rien ne part, et l’écran le dit', async ({ page }) => {
	const envois = await ouvrirValidation(page, 'mandataire', true);
	await expect(page.getByText('Lecture refusée')).toBeVisible();
	await expect(groupe(page)).toHaveCount(0);
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois).toEqual([{ action: 'valider' }]);
});

async function ouvrirFiche(page: Page, actif: boolean, proposition: unknown = PROPOSITION) {
	const lectures: string[] = [];
	const fiche = { ...FICHE_PERSONNE, compte: { ...FICHE_PERSONNE.compte, actif } };
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/fiches/personnes/7') {
			lectures.push(chemin);
			return fiche;
		}
		if (chemin === '/api/admin/utilisateurs/7/lots-du-nom') return proposition;
		if (chemin === '/api/admin/utilisateurs/7/lots-du-nom/confirmer')
			return { ...PROPOSITION, lignes: [SEUL] };
	});
	await page.goto('/espace-cs/fiches?personne=7');
	await attendreHydratation(page);
	return lectures;
}

test('sur la fiche : le bouton rattache, la fiche se relit, le reste est encore proposé', async ({
	page,
}) => {
	const envois = releverEnvois(page, '/api/admin/utilisateurs/7/lots-du-nom/confirmer');
	const lectures = await ouvrirFiche(page, true);
	const bouton = page.getByRole('button', { name: 'Rattacher ces lots' });
	await expect(bouton).toBeDisabled();
	await groupe(page)
		.getByRole('checkbox', { name: /AP 214/ })
		.check();
	await page.screenshot({ path: test.info().outputPath('fiche.png'), fullPage: true });
	const avant = lectures.length;
	await bouton.click();
	await expect(page.getByText('Lots rattachés à ce compte.')).toBeVisible();
	expect(envois).toEqual([{ import_ids: [40] }]);
	await expect.poll(() => lectures.length).toBeGreaterThan(avant);
	await expect(groupe(page).getByRole('checkbox')).toHaveCount(1);
	await expect(bouton).toBeDisabled();
});

for (const [cas, reponse] of [
	['une liste', []],
	['un objet vide', {}],
	['une moitié', { lignes: [] }],
] as const)
	test(`une réponse inattendue (${cas}) : la fiche reste, et la liste dit qu’elle n’est pas lue`, async ({
		page,
	}) => {
		await ouvrirFiche(page, true, reponse);
		await expect(page.getByRole('region', { name: /Lots et liens/ })).toBeVisible();
		await expect(
			page.getByText('Les lots à ce nom de famille n’ont pas pu être lus.'),
		).toBeVisible();
		await expect(page.getByRole('button', { name: 'Rattacher ces lots' })).toHaveCount(0);
	});

test('sur la fiche d’un compte fermé : rien n’est proposé', async ({ page }) => {
	await ouvrirFiche(page, false);
	await expect(page.getByRole('region', { name: /Lots et liens/ })).toBeVisible();
	await expect(groupe(page)).toHaveCount(0);
});

test('la proposition tient dans la largeur @mise-en-page', async ({ page }) => {
	await ouvrirValidation(page);
	await expect(groupe(page)).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page);
});
