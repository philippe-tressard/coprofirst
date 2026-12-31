/*
 *  **Admin › Copropriété › Lots** (#2216) — constats en tête, un seul lot déplié,
 *  un périmètre dérivé ne se retire pas, un périmètre posé à la main si. Les clés de
 *  charges se règlent comme le syndic les appelle (#2252). La porte ou la place se
 *  corrige sur la ligne dépliée (#3860), l'étage aussi (#4217), le nom courant s'y
 *  saisit (#3959).
 *  Lots FICTIFS ; l'API simulée rend la forme réelle (`MonLot`, `ConstatPatrimoine`).
 */
import type { Page } from '@playwright/test';
import type { ConstatPatrimoine } from '../src/lib/api/etat-descriptif';
import type { CleDeChargesReglee } from '../src/lib/api/lots-admin';
import type { MonLot } from '../src/lib/api/patrimoine';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreCibleTactile } from './cible-tactile';
import { attendreLisible, forcerTheme } from './contraste-ecran';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { bandeau, deplier } from './sections';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

const PLACE: MonLot = {
	id: 2,
	numero: '902',
	type: 'parking',
	type_appartement: null,
	etage: -2,
	superficie: null,
	batiment_id: null,
	batiment_nom: null,
	//  Aucun bâtiment dans l'acte ; celui dont l'ascenseur le dessert le situe (#4022).
	batiment_situation: 'Bât. 3',
	est_logement_de_reference: false,
	type_lien: null,
	nature: 'parking',
	box: false,
	numero_usage: '5 & 6',
	designation_reglement: 'Emplacement',
	nom_courant: null,
	circulation: null,
	perimetres: [
		{
			code: 'bat:3/ascenseur',
			libelle: 'Bât. 3 › Ascenseur',
			relation: 'desservi_par',
			derive: true,
		},
		{ code: 'bat:3/toit', libelle: 'Bât. 3 › Toit', relation: 'desservi_par', derive: false },
	],
	quotes_parts: [
		{
			cle: 'generales',
			libelle: 'Générales',
			numerateur: 8,
			denominateur: 10000,
			perimetre: null,
			nb_lots: 1,
			somme: 10000,
			description: null,
			note: null,
			appelee: true,
			libelle_syndic: null,
		},
	],
	explication: null,
	alertes: [],
	//  Les libellés que l'API sert avec chaque lot (#2507).
	libelle_type: 'Parking',
	libelle_type_complet: 'Parking',
	libelle_nature: 'Parking',
	nom_du_lot: 'Parking 5 & 6 (lot\u00a0902)',
	etage_libelle: 'SS 2',
	etage_libelle_complet: 'SS 2',
};

const CONSTATS: ConstatPatrimoine[] = [
	{
		code: 'sans_proprietaire',
		gravite: 'avertissement',
		message: 'Lot sans propriétaire actif : personne n’y est rattaché comme copropriétaire.',
		lots: ['902'],
		objets: [],
	},
];

const CLE: CleDeChargesReglee = {
	id: 7,
	code: 'escalier-x',
	libelle: 'Escalier X',
	denominateur: 10000,
	description: 'L’escalier du bâtiment X',
	appelee: true,
	libelle_syndic: null,
};

/** Un nom proche du plafond de la route (60 caractères). */
/** Les sections pliées en tête d'écran (arbitrage n° 143). */
const SECTIONS = [/Constats/, /Clés de charges/, /Plan de la résidence/];

const NOM_LONG = 'Local à vélos, poussettes et trottinettes du rez-de-chaussée';

async function ouvrir(page: Page, ...places: MonLot[]) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin === '/api/lots/admin/tous') return places.length ? places : [PLACE];
		if (chemin === '/api/lots/admin/constats') return CONSTATS;
		if (chemin === '/api/lots/admin/cles') return [CLE];
		if (chemin === '/api/lots/admin/cles/7') return { ...CLE, appelee: false };
		if (chemin === '/api/lots/admin/2/porte')
			return { numero_usage: '66', nom_du_lot: 'Parking 66 (lot\u00a0902)' };
		if (chemin === '/api/lots/admin/2/nom-courant')
			return { nom_courant: 'Box des vélos', nom_du_lot: 'Box des vélos (lot\u00a0902)' };
	});
	await page.goto('/admin?onglet=lots');
	await attendreHydratation(page);
}

test('les constats comptés sur leur bandeau, et le détail d’un lot distingue dérivé et posé à la main', async ({
	page,
}) => {
	await ouvrir(page);
	//  Pliés à l'arrivée (arbitrage n° 143) : le compte se lit sans ouvrir.
	await expect(bandeau(page, /Constats/)).toHaveText(/Constats\s*1/);
	await expect(page.getByText('Lot sans propriétaire actif')).toHaveCount(0);
	await deplier(page, /Constats/);
	await expect(page.getByText('Lot sans propriétaire actif')).toBeVisible();
	await expect(page.getByRole('cell', { name: 'Bât. 3 › Ascenseur, Bât. 3 › Toit' })).toBeVisible();
	await page.getByRole('button', { name: 'Périmètres du lot 902' }).click();
	await expect(page.getByRole('button', { name: 'Retirer Bât. 3 › Toit' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Retirer Bât. 3 › Ascenseur' })).toHaveCount(0);
	await expect(page.getByText('Tantièmes : Générales 8/10000')).toBeVisible();
});

test('une clé de charges se règle comme le syndic l’appelle, chaque réglage part seul', async ({
	page,
}) => {
	await ouvrir(page);
	const reglage = await deplier(page, /Clés de charges/);
	await expect(reglage).toContainText('L’escalier du bâtiment X');

	const appel = page.waitForRequest(
		(r) => r.method() === 'PATCH' && r.url().endsWith('/api/lots/admin/cles/7'),
	);
	await reglage.getByRole('checkbox', { name: 'Appelée par le syndic' }).uncheck();
	expect((await appel).postDataJSON()).toEqual({ appelee: false });

	const libelle = page.waitForRequest(
		(r) => r.method() === 'PATCH' && r.url().endsWith('/api/lots/admin/cles/7'),
	);
	const champ = reglage.getByLabel('Sur l’appel de fonds');
	await champ.fill('CHARGES ESCALIER X');
	await champ.blur();
	expect((await libelle).postDataJSON()).toEqual({ libelle_syndic: 'CHARGES ESCALIER X' });
});

test('la porte ou la place se corrige sur la ligne dépliée, et la ligne la montre', async ({
	page,
}) => {
	await ouvrir(page);
	await page.getByRole('button', { name: 'Périmètres du lot 902' }).click();
	const champ = page.getByLabel('Porte ou place', { exact: true });
	await expect(champ).toHaveValue('5 & 6');
	const envoi = page.waitForRequest(
		(r) => r.method() === 'PATCH' && r.url().endsWith('/api/lots/admin/2/porte'),
	);
	await champ.fill('66');
	await champ.blur();
	expect((await envoi).postDataJSON()).toEqual({ numero_usage: '66' });
	await expect(page.getByRole('cell', { name: '66', exact: true })).toBeVisible();
	await expect(page.getByRole('cell', { name: 'Parking 66 (lot 902)' })).toBeVisible();
	await expect(page.getByText('Un prochain import de l’état descriptif la réécrit')).toBeVisible();
});

/** Ouvre le lot 902 et rend son champ « Étage », avec les corps que l'écran envoie. */
async function ouvrirEtage(page: Page) {
	const envois: unknown[] = [];
	await ouvrir(page);
	await page.route('**/api/lots/admin/2/etage', async (route) => {
		const corps = route.request().postDataJSON();
		envois.push(corps);
		const libelle = corps.etage === null ? '' : corps.etage === 0 ? 'RDC' : 'SS 1';
		await route.fulfill({
			json: { ...corps, etage_libelle: libelle, etage_libelle_complet: libelle },
		});
	});
	await page.getByRole('button', { name: 'Périmètres du lot 902' }).click();
	return { champ: page.getByLabel('Étage', { exact: true }), envois };
}

test('l’étage se corrige sur la ligne dépliée, 0 est le rez-de-chaussée, et il se vide (#4217)', async ({
	page,
}) => {
	const { champ, envois } = await ouvrirEtage(page);
	await expect(champ).toHaveValue('-2');
	//  La cinquième colonne de la ligne : son étage en clair.
	const cellule = page
		.getByRole('row', { name: /Parking 5 & 6/ })
		.getByRole('cell')
		.nth(4);
	await expect(cellule).toHaveText('SS 2');
	for (const [saisie, corps, lu] of [
		['0', { etage: 0 }, 'RDC'],
		['-1', { etage: -1 }, 'SS 1'],
		['', { etage: null }, '—'],
	] as const) {
		await champ.fill(saisie);
		await champ.blur();
		await expect(cellule).toHaveText(lu);
		expect(envois.at(-1)).toEqual(corps);
		await expect(champ).toHaveValue(saisie);
	}
	//  Le reste de la ligne n'a pas bougé : ni ce qui la dessert, ni ses tantièmes.
	await expect(page.getByRole('cell', { name: 'Bât. 3 › Ascenseur, Bât. 3 › Toit' })).toBeVisible();
	await expect(page.getByText('Tantièmes : Générales 8/10000')).toBeVisible();
});

test('un étage illisible ou hors bornes ne part pas, et n’efface rien (#4217)', async ({
	page,
}) => {
	const { champ, envois } = await ouvrirEtage(page);
	//  « - » seul se lit VIDE dans un champ numérique : envoyé tel quel, il effacerait.
	for (const saisie of ['-', '51', '-3', '1.5']) {
		await champ.fill('');
		await champ.pressSequentially(saisie);
		await champ.blur();
		await expect(page.getByText('Étage attendu : un nombre entier, de -2 à 50.')).toBeVisible();
	}
	expect(envois).toEqual([]);
	await expect(page.getByRole('cell', { name: 'SS 2' })).toBeVisible();
});

test('au doigt, les trois champs d’un lot sont entiers à l’écran et font au moins 44 px (#4217) @mise-en-page', async ({
	page,
}, info) => {
	test.skip(!info.project.use.hasTouch, 'la hauteur ne vaut que pour un doigt');
	await ouvrirEtage(page);
	for (const nom of ['Nom courant', 'Porte ou place', 'Étage']) {
		const boite = await page.getByLabel(nom, { exact: true }).boundingBox();
		attendreCibleTactile(boite, nom);
		//  Le tableau a défilé jusqu'au chevron : le champ reste ENTIER à l'écran.
		expect(boite!.x, nom).toBeGreaterThanOrEqual(0);
		expect(boite!.x + boite!.width, nom).toBeLessThanOrEqual(page.viewportSize()!.width);
	}
	//  Les phrases d'aide reviennent à la ligne : aucune ne déborde du détail.
	const debord = await page.locator('.carte-corps').evaluate((e) => e.scrollWidth - e.clientWidth);
	expect(debord).toBeLessThanOrEqual(1);
	await attendreSansDefilementHorizontal(page);
});

test('le nom courant se saisit à côté de la désignation du règlement, et la ligne le montre', async ({
	page,
}) => {
	await ouvrir(page);
	await page.getByRole('button', { name: 'Périmètres du lot 902' }).click();
	await expect(page.getByText('Désignation du règlement : Emplacement')).toBeVisible();
	const envoi = page.waitForRequest(
		(r) => r.method() === 'PATCH' && r.url().endsWith('/api/lots/admin/2/nom-courant'),
	);
	const champ = page.getByLabel('Nom courant', { exact: true });
	await champ.fill('Box des vélos');
	await champ.blur();
	expect((await envoi).postDataJSON()).toEqual({ nom_courant: 'Box des vélos' });
	await expect(page.getByRole('cell', { name: 'Box des vélos (lot 902)' })).toBeVisible();
	await page.getByPlaceholder('N° de lot, nom courant').fill('velos');
	await expect(page.getByRole('cell', { name: 'Box des vélos (lot 902)' })).toBeVisible();
});

test('un lot se nomme et se situe comme dans les fiches, et un box a sa pastille', async ({
	page,
}) => {
	const box: MonLot = {
		...PLACE,
		id: 3,
		numero: '903',
		numero_usage: '7',
		box: true,
		libelle_nature: 'Box',
		nom_du_lot: 'Box 7 (lot\u00a0903)',
	};
	await ouvrir(page, PLACE, box);
	const ligne = page.getByRole('row', { name: /Parking 5 & 6 \(lot 902\)/ });
	await expect(ligne).toContainText('Bât. 3');
	await page.getByRole('button', { name: 'Box', exact: true }).click();
	await expect(page.getByRole('cell', { name: 'Box 7 (lot 903)' })).toBeVisible();
	await expect(ligne).toHaveCount(0);
});

test('le tableau défile seul : la page ne s’élargit pas, même en texte large (#2437) @mise-en-page', async ({
	page,
}) => {
	await ouvrir(page, { ...PLACE, nom_courant: NOM_LONG, nom_du_lot: `${NOM_LONG} (lot\u00a0902)` });
	await expect(page.getByRole('button', { name: 'Périmètres du lot 902' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page);
	await page.getByRole('button', { name: 'Périmètres du lot 902' }).click();
	await expect(page.getByText('Tantièmes : Générales 8/10000')).toBeVisible();
	await attendreSansDefilementHorizontal(page);
	//  Pliées, les trois sections du haut ne montrent rien à mesurer.
	for (const titre of SECTIONS) {
		await deplier(page, titre);
		await attendreSansDefilementHorizontal(page);
	}
});

test('des constats illisibles se disent sur le bandeau plié, sans compte (arbitrage n° 143)', async ({
	page,
}) => {
	await ouvrir(page);
	await page.route('**/api/lots/admin/constats', (route) =>
		route.fulfill({ status: 500, json: { detail: 'Panne' } }),
	);
	await page.reload();
	await attendreHydratation(page);
	await expect(bandeau(page, /Constats/)).toHaveText(/Constats\s*Chargement impossible\s*▼/);
});

test('@sombre — Admin › Lots : constats, clés de charges et détail d’un lot se lit au thème sombre', async ({
	page,
}) => {
	await ouvrir(page);
	await page.getByRole('button', { name: 'Périmètres du lot 902' }).click();
	await expect(page.getByText('Tantièmes : Générales 8/10000')).toBeVisible();
	await forcerTheme(page, 'sombre');
	for (const titre of SECTIONS) {
		await deplier(page, titre);
		await attendreLisible(page, '#contenu');
	}
});
