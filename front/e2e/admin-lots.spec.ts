/*
 *  **Admin › Copropriété › Lots** (#2216) — constats en tête, un seul lot déplié,
 *  un périmètre dérivé ne se retire pas, un périmètre posé à la main si. Les clés de
 *  charges se règlent comme le syndic les appelle (#2252). La porte ou la place se
 *  corrige sur la ligne dépliée (#3860), le nom courant s'y saisit (#3959).
 *  Lots FICTIFS ; l'API simulée rend la forme réelle (`MonLot`, `ConstatPatrimoine`).
 */
import type { Page } from '@playwright/test';
import type { ConstatPatrimoine } from '../src/lib/api/etat-descriptif';
import type { CleDeChargesReglee } from '../src/lib/api/lots-admin';
import type { MonLot } from '../src/lib/api/patrimoine';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreLisible, forcerTheme } from './contraste-ecran';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';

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

test('les constats en tête, et le détail d’un lot distingue dérivé et posé à la main', async ({
	page,
}) => {
	await ouvrir(page);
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
	const reglage = page.locator('section.config-section', {
		has: page.getByRole('heading', { name: 'Clés de charges' }),
	});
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
});

test('@sombre — Admin › Lots : constats, clés de charges et détail d’un lot se lit au thème sombre', async ({
	page,
}) => {
	await ouvrir(page);
	await page.getByRole('button', { name: 'Périmètres du lot 902' }).click();
	await expect(page.getByText('Tantièmes : Générales 8/10000')).toBeVisible();
	await forcerTheme(page, 'sombre');
	await attendreLisible(page, '#contenu');
});
