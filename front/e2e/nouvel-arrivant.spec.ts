/*
 *  **Le conseil enregistre le locataire qui emménage** (#3778).
 *
 *  Le conseil syndical change le nom de la platine Vigik : c'est lui qui saisit le
 *  nouvel arrivant, que son propriétaire ait un compte ou non. L'écran lui propose
 *  TOUS les lots de la résidence (`/lots/admin/tous`) ; un lot déjà loué n'est pas
 *  verrouillé, il dit qui sera remplacé. L'envoi part vers `/bailleur/arrivants`,
 *  la route du conseil — jamais vers celle du bailleur, qui refuserait un lot sans
 *  copropriétaire inscrit. La règle serveur : `api/tests/test_locataire_arrivant.py`.
 */
import type { LigneRecherche, ResultatRecherche } from '../src/lib/api/fiches';
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL } from './bail-donnees';
import { lot } from './lot-donnees';

const LOTS = [lot({ id: 1, numero: '901' }), lot({ id: 2, numero: '902' })];

/** L'écran du conseil, la boîte « Nouveau locataire » ouverte — `lire` répond au reste. */
async function ouvrirNouvelArrivant(page: Page, lire: (chemin: string) => unknown) {
	await simulerApi(page, (chemin) =>
		chemin === '/api/bailleur/arrivants' ? [{ ...BAIL, id: 8, bailleur_id: null }] : lire(chemin),
	);
	await page.goto('/espace-cs/baux');
	await attendreHydratation(page);
	await page.getByRole('button', { name: /Nouveau locataire/ }).click();
}

/** Enregistrer, et rendre ce qui part vers la route du conseil. */
async function envoyer(page: Page) {
	const envoi = page.waitForRequest(
		(r) => r.method() === 'POST' && new URL(r.url()).pathname === '/api/bailleur/arrivants',
	);
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	return (await envoi).postDataJSON();
}

test('le conseil enregistre un arrivant sur un lot loué, qui dit qui il remplace', async ({
	page,
}) => {
	await ouvrirNouvelArrivant(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous') return LOTS;
		if (chemin === '/api/bailleur/baux-du-conseil') return [BAIL];
	});
	const loue = page.getByRole('checkbox', { name: /901.*remplace Paul DURAND/ });
	await expect(loue).toBeEnabled();
	await expect(page.getByRole('checkbox', { name: /902/ })).not.toHaveAccessibleName(/remplace/);

	await page.getByLabel("Date d'entrée").fill('2026-12-01');
	await loue.check();
	//  Une personne, pas un lot : sans nom ni compte, rien ne part.
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect(page.getByText('Renseignez le nom du locataire')).toBeVisible();
	await page.getByLabel('Nom', { exact: true }).fill('Martin');
	const corps = await envoyer(page);
	expect(corps.lot_ids).toEqual([1]);
	expect(corps.locataire_nom).toBe('Martin');
	expect(corps.date_entree).toBe('2026-12-01');
});

test('sans bailleur inscrit, le bail n’offre pas les badges à confier', async ({ page }) => {
	//  Les badges se confient DEPUIS le bailleur : sans lui, personne n'en porte.
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous') return LOTS;
		if (chemin === '/api/bailleur/baux-du-conseil')
			return [
				BAIL,
				{
					...BAIL,
					id: 8,
					lot_id: 2,
					locataire_id: null,
					bailleur_id: null,
					locataire_cle: 'nom:autre',
				},
			];
	});
	await page.goto('/espace-cs/baux');
	await attendreHydratation(page);
	await expect(page.locator('.carte-locataire')).toHaveCount(2);
	await expect(page.getByRole('button', { name: /Accès/ })).toHaveCount(1);
	await expect(page.getByRole('button', { name: /Auto/ })).toHaveCount(1);
});

/** Ce que la recherche des Fiches (vue Lots) dit de chaque lot — le rang est SERVI (#3883). */
function ligneDeLot(
	id: number,
	numero: string,
	liens: string[],
	rang: number | null,
): LigneRecherche {
	return {
		type: 'lot',
		id,
		titre: `Logement ${numero}`,
		sous_titre: '',
		liens,
		sans_compte: false,
		nb_a_verifier: 0,
		rang_coproprietaire: rang,
		coproprietaire: rang === null ? '' : liens[liens.length - 1],
	};
}

test('le conseil cherche le lot par son copropriétaire, et ce qu’il a coché reste affiché', async ({
	page,
}) => {
	const lots = [...LOTS, lot({ id: 3, numero: '903' })];
	const recherche: ResultatRecherche = {
		lignes: [
			//  Dans l'ordre des Fiches (par numéro) ; le rang dit l'ordre par copropriétaire.
			ligneDeLot(1, '901', ['Paul DURAND', 'Odile FAURE'], 1),
			ligneDeLot(2, '902', ['Bruno BLONDEL'], 0),
			ligneDeLot(3, '903', [], null),
		],
		filtres: { batiments: [], etages: [], natures: [] },
	};
	await ouvrirNouvelArrivant(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous') return lots;
		if (chemin === '/api/admin/fiches/recherche') return recherche;
	});

	//  Classés par copropriétaire (BLONDEL, FAURE), le lot sans copropriétaire connu à la fin ;
	//  le copropriétaire nommé en tête de son lot.
	const cases = page.getByRole('group', { name: /Lot\(s\) concerné\(s\)/ }).getByRole('checkbox');
	await expect(cases).toHaveCount(3);
	await expect(cases.nth(0)).toHaveAccessibleName(/902.*Bruno BLONDEL/);
	await expect(cases.nth(1)).toHaveAccessibleName(/901.*Odile FAURE ·\sPaul DURAND/);
	await expect(cases.nth(2)).toHaveAccessibleName(/903/);

	const champ = page.getByRole('searchbox', {
		name: 'Recherche',
		description: /copropriétaire, personnes liées et lot/,
	});
	await champ.fill('faure');
	await expect(cases).toHaveCount(1);
	await cases.first().check();
	//  Une recherche qui ne répond plus à lui ne le retire pas : il part, il se voit.
	await champ.fill('blondel');
	await expect(cases).toHaveCount(2);
	await page.getByRole('checkbox', { name: /902/ }).check();
	await champ.fill('introuvable');
	await expect(cases).toHaveCount(2);
	await expect(page.getByText('2 lots sélectionnés')).toBeVisible();

	await page.getByLabel("Date d'entrée").fill('2026-12-01');
	await page.getByLabel('Nom', { exact: true }).fill('Martin');
	expect((await envoyer(page)).lot_ids.sort()).toEqual([1, 2]);
});
