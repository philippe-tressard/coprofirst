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
 *    6. rien ne déborde en largeur au téléphone (`@mise-en-page`) ;
 *    7. liste changée entre-temps : au refus du serveur, sa phrase, la liste relue sur place et les
 *       lots encore proposés toujours cochés ; rien n'est relu sur une panne de réseau (#4297).
 */
import type { Page } from '@playwright/test';
import type { LigneProposee, LotsAuNom } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { ARRIVEE_NON_DITE } from './reponses-par-defaut';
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

/** Le serveur refuse l'envoi et, dès lors, propose `apres` ; `reseau` : l'envoi n'arrive pas. */
async function perimer(
	page: Page,
	envoi: string,
	liste: string,
	apres: unknown,
	code: string,
	reseau = false,
) {
	const lectures = { apresRefus: 0 };
	let refuse = false;
	await page.route(`**${envoi}`, (route) => {
		refuse = true;
		if (reseau) return route.abort();
		return route.fulfill({
			status: 409,
			contentType: 'application/json',
			body: JSON.stringify({ detail: 'Relisez-les', code }),
		});
	});
	await page.route(`**${liste}`, (route) => {
		if (!refuse) return route.fallback();
		lectures.apresRefus += 1;
		return route.fulfill({ contentType: 'application/json', body: JSON.stringify(apres) });
	});
	return lectures;
}

const AUTRE: LigneProposee = { import_id: 42, nom_du_fichier: 'NOUVEAU', nom_du_lot: 'PK 7' };
const RELUE: LotsAuNom = { lignes: [PAUL, AUTRE], porteurs: [] };
const PERIME_NOM = 'ces_lots_ne_sont_plus_proposes_pour_ce_nom_relisez_les';

async function attendreLaListeRelue(page: Page, cases: ReturnType<typeof groupe>) {
	await expect(page.getByText('Relisez-les')).toBeVisible();
	await expect(cases.getByRole('checkbox', { name: /PK 7/ })).not.toBeChecked();
	await expect(cases.getByRole('checkbox', { name: /AP 214/ })).toBeChecked();
	await expect(cases.getByRole('checkbox', { name: /CA 12/ })).toHaveCount(0);
}

test('liste périmée, sur la fiche : relue sur place, le coché reste', async ({ page }) => {
	await ouvrirFiche(page, true);
	const envoi = '/api/admin/utilisateurs/7/lots-du-nom/confirmer';
	await perimer(page, envoi, '/api/admin/utilisateurs/7/lots-du-nom', RELUE, PERIME_NOM);
	await groupe(page)
		.getByRole('checkbox', { name: /AP 214/ })
		.check();
	await groupe(page).getByRole('checkbox', { name: /CA 12/ }).check();
	await page.getByRole('button', { name: 'Rattacher ces lots' }).click();
	await attendreLaListeRelue(page, groupe(page));
});

test('liste périmée, à la validation : relue sans fermer la boîte', async ({ page }) => {
	await ouvrirValidation(page);
	await perimer(page, TRAITER, LISTE, RELUE, PERIME_NOM);
	await groupe(page)
		.getByRole('checkbox', { name: /AP 214/ })
		.check();
	await groupe(page).getByRole('checkbox', { name: /CA 12/ }).check();
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await attendreLaListeRelue(page, groupe(page));
});

test('liste périmée, lots d’une société : relue aussi', async ({ page }) => {
	const arrivee = { ...ARRIVEE_NON_DITE, renseignee: true, societe: 'SCI LES TILLEULS' };
	const envoi = '/api/admin/utilisateurs/7/societe/confirmer';
	await ouvrirFiche(page, true);
	await page.route('**/api/admin/utilisateurs/7/arrivee', (route) =>
		route.fulfill({
			contentType: 'application/json',
			body: JSON.stringify({ ...arrivee, lignes_de_la_societe: [PAUL, SEUL] }),
		}),
	);
	const relue = { ...arrivee, lignes_de_la_societe: [PAUL, AUTRE] };
	const code = 'ces_lots_ne_sont_plus_proposes_pour_cette_societe_relisez_les';
	await perimer(page, envoi, '/api/admin/utilisateurs/7/arrivee', relue, code);
	await page.reload();
	await attendreHydratation(page);
	const cases = page.getByRole('group', { name: 'Lots au nom de la société déclarée' });
	await cases.getByRole('checkbox', { name: /AP 214/ }).check();
	await cases.getByRole('checkbox', { name: /CA 12/ }).check();
	await cases.locator('xpath=following-sibling::button[1]').click();
	await attendreLaListeRelue(page, cases);
});

test('panne de réseau : rien n’est relu', async ({ page }) => {
	await ouvrirFiche(page, true);
	const envoi = '/api/admin/utilisateurs/7/lots-du-nom/confirmer';
	const liste = '/api/admin/utilisateurs/7/lots-du-nom';
	const lectures = await perimer(page, envoi, liste, RELUE, PERIME_NOM, true);
	await groupe(page).getByRole('checkbox', { name: /CA 12/ }).check();
	await page.getByRole('button', { name: 'Rattacher ces lots' }).click();
	await expect(page.getByText(/Impossible de joindre le serveur/)).toBeVisible();
	await expect(groupe(page).getByRole('checkbox', { name: /CA 12/ })).toBeChecked();
	expect(lectures.apresRefus).toBe(0);
});
