/*
 *  **Le locataire dit ce qu'il loue** — trois questions dans « Mes lots » (04/10/2026).
 *
 *  Son propriétaire n'a pas de compte : les lots viennent du fichier du syndic
 *  (`/lots/ma-location/propositions`). Chaque « Oui » rattache le lot ; le
 *  bouton attend une réponse à chaque question posée, et n'envoie QUE les lots
 *  retenus. La règle et ses bornes sont tenues côté serveur
 *  (`api/tests/test_rattachement_locataire.py`) ; ce test-ci tient l'écran.
 */
import type { Page } from '@playwright/test';
import { expect, MEMBRE_CS, simulerApi, test } from './aides';
import { BAIL } from './bail-donnees';

const LOCATAIRE = { ...MEMBRE_CS, statut: 'locataire', role: 'résident', roles: ['résident'] };

//  Le type en clair est SERVI par l'API (`libelle_type`, #2507) : le simulé le porte.
const LIBELLES: Record<string, string> = {
	appartement: 'Appartement',
	cave: 'Cave',
	parking: 'Parking',
};
//  Le nom servi (`nom_du_lot`) : la porte ou la place d'abord ; inconnue, elle ne se dit pas.
const NOMS: Record<string, string> = {
	appartement: 'Logement 21',
	cave: 'Cave',
	parking: 'Parking 50',
};

const lot = (id: number, numero: string, type: string, acces: Record<string, number>) => ({
	id,
	numero,
	type,
	libelle_type: LIBELLES[type],
	nom_du_lot: `${NOMS[type]} (lot\u00a0${numero})`,
	type_appartement: null,
	etage: null,
	superficie: null,
	batiment_id: type === 'parking' ? null : 4,
	batiment_nom: type === 'parking' ? null : 'Bât. 4',
	batiment_situation: type === 'parking' ? null : 'Bât. 4',
	est_logement_de_reference: false,
	type_lien: null,
	acces,
});

const PROPOSITIONS = {
	proprietaire: 'DURANDAL',
	appartement: [lot(13, '13', 'appartement', { vigik: 1, telecommande: 0 })],
	cave: [lot(408, '408', 'cave', { vigik: 0, telecommande: 0 })],
	parking: [lot(462, '462', 'parking', { vigik: 0, telecommande: 1 })],
};

/** Sans lot, devant « Mes lots » : ce que le serveur lui propose, et ce qu'il rend à sa réponse. */
async function ouvrirSansLot(
	page: Page,
	propositions: typeof PROPOSITIONS,
	reponse: Record<'rattaches' | 'a_l_entree' | 'en_attente', string[]>,
) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return LOCATAIRE;
		if (chemin === '/api/lots/ma-location/propositions') return propositions;
		if (chemin === '/api/lots/ma-location') return reponse;
	});
	await page.goto('/mon-lot');
}

test('trois questions, puis seuls les lots retenus partent', async ({ page }) => {
	await ouvrirSansLot(page, PROPOSITIONS, {
		rattaches: ['Logement 21', 'Parking 50'],
		a_l_entree: [],
		en_attente: [],
	});

	const appartement = page.getByRole('radiogroup', { name: /Résidez-vous dans ce logement/ });
	const cave = page.getByRole('radiogroup', { name: /une cave/ });
	const parking = page.getByRole('radiogroup', { name: /place de parking/ });
	await expect(appartement, 'la question de l’appartement n’est pas posée').toContainText('Oui');
	await expect(appartement).toHaveAccessibleName(/Bât\. 4 \/ Logement 21 \(lot\s13\)/);

	const enregistrer = page.getByRole('button', { name: 'Enregistrer' });
	await appartement.getByText('Oui', { exact: true }).click();
	await cave.getByText('Non', { exact: true }).click();
	await expect(enregistrer, 'une question reste sans réponse').toBeDisabled();
	await parking.getByText('Oui', { exact: true }).click();
	await expect(page.getByRole('checkbox', { name: /Parking 50 \(lot\s462\)/ })).toBeChecked();
	await expect(page.getByText('1 télécommande')).toBeVisible();

	const requete = page.waitForRequest(
		(r) => r.method() === 'POST' && r.url().endsWith('/api/lots/ma-location'),
	);
	await enregistrer.click();
	expect((await requete).postDataJSON()).toEqual({ lot_ids: [13, 462] });
});

//  Un lot déjà loué à un autre attend le conseil, un lot que le précédent n'a pas quitté attend son
//  jour ; le reste se donne tout de suite (#4482). Le serveur range chaque lot, l'écran le répète.
const [LOGEMENT, CAVE, PLACE] = [
	PROPOSITIONS.appartement[0].nom_du_lot,
	PROPOSITIONS.cave[0].nom_du_lot,
	PROPOSITIONS.parking[0].nom_du_lot,
];
const TOUT_EST_A_LUI = 'Vos lots et leurs badges vous sont rattachés';
const DEBUTS = {
	rattaches: 'Rattaché :',
	a_l_entree: 'À votre entrée dans les lieux :',
	en_attente: 'En attente du conseil syndical :',
};

for (const [cas, rattaches, a_l_entree, en_attente, dit] of [
	[
		'le logement libre se donne, la cave prise attend',
		[LOGEMENT],
		[],
		[CAVE],
		'Rattaché : Logement 21 (lot 13). En attente du conseil syndical : Cave (lot 408).',
	],
	[
		'rien n’est encore à lui, la cave prise attend',
		[],
		[],
		[CAVE],
		'En attente du conseil syndical : Cave (lot 408).',
	],
	[
		'tout attend son entrée',
		[],
		[LOGEMENT, CAVE],
		[],
		'À votre entrée dans les lieux : Logement 21 (lot 13), Cave (lot 408).',
	],
	[
		'les trois à la fois',
		[PLACE],
		[LOGEMENT],
		[CAVE],
		'Rattaché : Parking 50 (lot 462). À votre entrée dans les lieux : Logement 21 (lot 13). ' +
			'En attente du conseil syndical : Cave (lot 408).',
	],
	['tout est à lui', [LOGEMENT, CAVE], [], [], TOUT_EST_A_LUI],
] as [string, string[], string[], string[], string][])
	test(`une réponse en partie donnée nomme chaque lot : ${cas}`, async ({ page }) => {
		const reponse = { rattaches, a_l_entree, en_attente };
		const parking = rattaches.includes(PLACE) ? PROPOSITIONS.parking : [];
		await ouvrirSansLot(page, { ...PROPOSITIONS, parking }, reponse);
		await expect(
			page.getByText('Un lot déjà loué ou promis attend l’accord du conseil syndical.'),
		).toBeVisible();
		const questions = [/Résidez-vous dans ce logement/, /une cave/, /place de parking/];
		for (const question of questions.slice(0, 2 + parking.length))
			await page
				.getByRole('radiogroup', { name: question })
				.getByText('Oui', { exact: true })
				.click();
		await page.getByRole('button', { name: 'Enregistrer' }).click();

		//  C'est le seul endroit qui dit ce qui attend : il reste jusqu'à ce qu'on le ferme.
		const message = page.locator('.toast');
		await expect(message).toHaveCount(1);
		await expect(message).toContainText(dit);
		await expect(message).toHaveClass(dit === TOUT_EST_A_LUI ? /success/ : /warning/);
		if (dit !== TOUT_EST_A_LUI) await expect(message).not.toContainText(TOUT_EST_A_LUI);
		for (const [liste, debut] of Object.entries(DEBUTS))
			if (reponse[liste as keyof typeof DEBUTS].length === 0)
				await expect(message).not.toContainText(debut);
	});

/** Logé par le conseil, devant « Mes lots » : le serveur lui propose encore `reste`. */
async function ouvrirLoge(
	page: Page,
	reste: Partial<typeof PROPOSITIONS>,
	locations: object[] = [],
) {
	const envois: unknown[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/api/lots/ma-location'))
			envois.push(r.postDataJSON());
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return LOCATAIRE;
		if (chemin === '/api/lots/mes-lots')
			return [{ ...PROPOSITIONS.appartement[0], type_lien: 'locataire' }];
		if (chemin === '/api/bailleur/mes-locations') return locations;
		if (chemin === '/api/lots/ma-location/propositions')
			return { ...PROPOSITIONS, appartement: [], cave: [], parking: [], ...reste };
		if (chemin === '/api/lots/ma-location')
			return { rattaches: ['Cave'], a_l_entree: [], en_attente: [] };
	});
	const lues = page.waitForResponse((r) => r.url().endsWith('/ma-location/propositions'));
	await page.goto('/mon-lot');
	await lues;
	await expect(page.getByText(locations.length ? 'Lot loué' : 'Lots loués')).toBeVisible();
	return {
		envois,
		bandeau: page.getByRole('button', { name: /Louez-vous un autre lot à ce propriétaire/ }),
		repondre: (question: RegExp, reponse: string) =>
			page.getByRole('radiogroup', { name: question }).getByText(reponse, { exact: true }).click(),
		enregistrer: page.getByRole('button', { name: 'Enregistrer' }),
	};
}

/** Il ouvre le bandeau et dit louer la cave : elle seule part, et la question avec. */
async function demanderLaCave(ecran: Awaited<ReturnType<typeof ouvrirLoge>>) {
	await ecran.bandeau.click();
	await ecran.repondre(/une cave/, 'Oui');
	await ecran.enregistrer.click();
	await expect(ecran.bandeau).toHaveCount(0);
	expect(ecran.envois).toEqual([{ lot_ids: [408] }]);
}

test('logé par le conseil, ce qu’il louait aussi se demande encore, jusqu’à son « Oui »', async ({
	page,
}) => {
	const ecran = await ouvrirLoge(page, { cave: PROPOSITIONS.cave });
	await expect(ecran.bandeau).toHaveAttribute('aria-expanded', 'false');
	await expect(page.getByRole('radiogroup')).toHaveCount(0);
	await demanderLaCave(ecran);
});

test('logé avec son bail, ce qu’il louait aussi se demande encore', async ({ page }) => {
	const { id, nom_du_lot } = PROPOSITIONS.appartement[0];
	const bail = { ...BAIL, lot_id: id, lot_nom: nom_du_lot, bailleur_cle: 'compte:7' };
	const ecran = await ouvrirLoge(page, { cave: PROPOSITIONS.cave }, [
		{ ...bail, lot_numero: '13', lot_type: 'appartement', objets: [], acces: [] },
	]);
	await demanderLaCave(ecran);
});

test('logé, « Non » partout : rien ne part, et la question reste pliée', async ({ page }) => {
	const { cave, parking } = PROPOSITIONS;
	const ecran = await ouvrirLoge(page, { cave, parking });
	await ecran.bandeau.click();
	await ecran.repondre(/une cave/, 'Non');
	await ecran.repondre(/place de parking/, 'Non');
	await expect(page.getByText('Aucun lot n’est retenu : rien ne sera rattaché.')).toBeVisible();
	await expect(ecran.enregistrer).toBeDisabled();

	await page.reload();
	await expect(ecran.bandeau).toHaveAttribute('aria-expanded', 'false');
	expect(ecran.envois, 'un envoi que le serveur refuserait').toEqual([]);
});

test('logé, sans rien d’autre à demander : aucun bandeau', async ({ page }) => {
	const ecran = await ouvrirLoge(page, {});
	await expect(ecran.bandeau).toHaveCount(0);
	await expect(page.getByText('Aucun bail actif')).toHaveCount(0);
});
