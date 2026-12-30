/*
 *  **Une sortie enregistrée pour plus tard ne se lit pas comme un bail terminé** (#4132).
 *
 *  La règle vit dans l'API (`utils/fin_de_bail`) : une date à venir n'éteint rien avant ce
 *  jour-là. L'écran le dit — « Sortie enregistrée », jamais « Bail terminé » —, la carte du
 *  lot nomme qui est LÀ et non l'arrivant qui attend, et le bailleur peut préparer le bail
 *  suivant dès que la sortie est enregistrée.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL, BAILLEUR, ouvrirLaPersonne } from './bail-donnees';
import { nomServi } from './noms-servis';

const LOT = {
	id: 1,
	numero: '12',
	batiment_nom: 'Bât. 2',
	batiment_situation: 'Bât. 2',
	type: 'appartement',
	etage: 2,
	libelle_nature: 'Logement',
	nom_du_lot: 'Logement 321 (lot\u00a012)',
};
const EN_COURS = { ...BAIL, date_sortie_prevue: null, date_sortie_reelle: null, objets: [] };
const PROGRAMME = { ...EN_COURS, statut: 'en_cours_sortie', date_sortie_reelle: '2099-03-31' };
const SUIVANT = { prenom: 'Zoé', nom: 'Morel' };
const ATTENDU = {
	...EN_COURS,
	id: 9,
	locataire_id: 56,
	locataire_prenom: SUIVANT.prenom,
	locataire_nom: SUIVANT.nom,
	locataire_nom_affiche: nomServi(SUIVANT),
	locataire_cle: 'compte:56',
	date_entree: '2099-03-31',
};

async function ouvrir(page: Page, adresse: string, baux: object[], rendu: object = PROGRAMME) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return BAILLEUR;
		if (chemin === '/api/lots/mes-lots') return [LOT];
		if (chemin === '/api/bailleur/mes-baux') return baux;
		if (chemin === '/api/bailleur/baux/7/terminer') return rendu;
		if (chemin === '/api/bailleur/baux/7/annuler-sortie') return EN_COURS;
	});
	await page.goto(adresse);
	await attendreHydratation(page);
}

for (const { cas, rendu, dit, tu } of [
	{
		cas: 'à venir',
		rendu: PROGRAMME,
		dit: 'Sortie enregistrée : accès gardés jusqu’au 31/03/2099 inclus',
		tu: 'Bail terminé',
	},
	{
		cas: 'passée',
		rendu: { ...EN_COURS, statut: 'termine', date_sortie_reelle: '2026-02-01' },
		dit: 'Bail terminé',
		tu: 'Sortie enregistrée',
	},
]) {
	test(`terminer à une date ${cas} dit « ${dit} »`, async ({ page }) => {
		await ouvrir(page, '/mon-lot/location', [EN_COURS], rendu);
		await page.locator('.bloc-bail button.btn-danger[aria-pressed]').click();
		await page.getByRole('button', { name: 'Enregistrer' }).click();
		await expect(page.getByText(dit, { exact: true })).toBeVisible();
		await expect(page.getByText(tu)).toHaveCount(0);
	});
}

test('une date à venir dit, avant d’enregistrer, ce que le locataire garde', async ({ page }) => {
	await ouvrir(page, '/mon-lot/location', [EN_COURS]);
	await page.locator('.bloc-bail button.btn-danger[aria-pressed]').click();
	const aide = page.getByText('garde son lot et ses badges jusqu’au 31/03/2099 inclus');
	await page.getByLabel('Date de sortie réelle').fill('2026-02-01');
	await expect(aide).toHaveCount(0);
	await page.getByLabel('Date de sortie réelle').fill('2099-03-31');
	await expect(aide).toBeVisible();
});

test('un bail en cours dit sa sortie enregistrée, jamais une sortie réelle', async ({ page }) => {
	await ouvrir(page, '/mon-lot/location', [PROGRAMME]);
	const dates = page.locator('.dates-bail');
	await expect(dates).toContainText('Sortie enregistrée : 31/03/2099 inclus');
	await expect(dates).not.toContainText('Sortie réelle');
});

test('annuler la sortie rend le bail tel qu’il était', async ({ page }) => {
	await ouvrir(page, '/mon-lot/location', [PROGRAMME]);
	const annuler = page.getByRole('button', { name: 'Annuler la sortie' });
	const [requete] = await Promise.all([
		page.waitForRequest((r) => r.url().endsWith('/api/bailleur/baux/7/annuler-sortie')),
		annuler.click(),
	]);
	expect(requete.method()).toBe('POST');
	await expect(page.getByText('Sortie annulée', { exact: true })).toBeVisible();
	await expect(page.locator('.dates-bail')).not.toContainText('Sortie enregistrée');
	await expect(annuler).toHaveCount(0);
});

test('un refus dit qu’un autre locataire est attendu, et la sortie reste', async ({ page }) => {
	await ouvrir(page, '/mon-lot/location', [PROGRAMME, ATTENDU]);
	const refus = 'Un autre locataire est déjà attendu sur ce lot';
	await page.route('**/api/bailleur/baux/7/annuler-sortie', (route) =>
		route.fulfill({
			status: 409,
			contentType: 'application/json',
			body: JSON.stringify({ detail: refus }),
		}),
	);
	await ouvrirLaPersonne(page.locator('.carte-locataire').first());
	await page.getByRole('button', { name: 'Annuler la sortie' }).click();
	await expect(page.getByText(refus)).toBeVisible();
	await expect(page.locator('.dates-bail').first()).toContainText('Sortie enregistrée');
});

test('la carte du lot nomme qui est là, pas l’arrivant qui attend', async ({ page }) => {
	//  L'arrivant d'abord : l'écran ne doit rien déduire de l'ordre reçu.
	await ouvrir(page, '/mon-lot', [ATTENDU, PROGRAMME]);
	const carte = page.locator('.lot-possede-card');
	await expect(carte).toContainText(BAIL.locataire_nom_affiche);
	await expect(carte).not.toContainText(ATTENDU.locataire_nom_affiche);
});

for (const { cas, baux, verrouille } of [
	{ cas: 'loué sans sortie enregistrée', baux: [EN_COURS], verrouille: true },
	{ cas: 'dont la sortie est enregistrée', baux: [PROGRAMME], verrouille: false },
	{ cas: 'où un arrivant attend déjà', baux: [PROGRAMME, ATTENDU], verrouille: true },
]) {
	test(`un lot ${cas} ${verrouille ? 'ne se choisit pas' : 'se choisit'} pour un bail neuf`, async ({
		page,
	}) => {
		await ouvrir(page, '/mon-lot/location', baux);
		await page.getByRole('button', { name: /Nouveau bail/ }).click();
		const case_ = page.locator('label', { hasText: 'Logement 321' }).locator('input');
		await expect(case_).toBeVisible();
		if (verrouille) await expect(case_).toBeDisabled();
		else await expect(case_).toBeEnabled();
	});
}

for (const { cas, apres, dit } of [
	{
		cas: 'écrite par l’arrivée',
		apres: EN_COURS,
		dit: `La sortie de ${BAIL.locataire_nom_affiche}, écrite par cette arrivée, est annulée`,
	},
	{
		cas: 'd’avant',
		apres: PROGRAMME,
		dit: `La sortie de ${BAIL.locataire_nom_affiche} reste enregistrée, jusqu’au 31/03/2099 inclus`,
	},
]) {
	test(`l’arrivant supprimé, la sortie ${cas} se dit`, async ({ page }) => {
		let supprime = false;
		//  Sans compte simulé, `simulerApi` ouvre en membre du conseil.
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/bailleur/baux-du-conseil')
				return supprime ? [apres] : [PROGRAMME, ATTENDU];
		});
		await page.route('**/api/bailleur/baux/9', (route) => {
			supprime = route.request().method() === 'DELETE';
			return route.fulfill({ status: 204 });
		});
		await page.goto('/espace-cs/baux');
		await attendreHydratation(page);
		const arrivant = await ouvrirLaPersonne(
			page.locator('.carte-locataire').filter({ hasText: ATTENDU.locataire_nom_affiche }),
		);
		await arrivant.getByRole('button', { name: 'Supprimer' }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Supprimer' }).click();
		await expect(page.getByText(dit, { exact: true })).toBeVisible();
	});
}
