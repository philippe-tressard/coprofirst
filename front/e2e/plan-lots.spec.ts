/*
 *  **Espace CS › Plan des lots : le schéma en coupe de la résidence (#3855).**
 *
 *  Ce que le test tient :
 *    1. le schéma rend ce que le serveur range : un bloc par bâtiment, ses étages ; un bloc
 *       par sous-sol, ses circulations et « Sans circulation » ; les lots « Non situés » ;
 *    2. une case mène à la fiche du lot, et la fiche ramène au schéma, le lot allumé ;
 *    3. `?lot=` allume ce lot et l'amène à l'écran ;
 *    4. la recherche allume les lots dont le numéro ou la porte répond, et les compte ;
 *    5. rien ne déborde en largeur au téléphone (`@mise-en-page`) ;
 *    6. la résidence située, le plan à l'échelle montre les bâtiments rattachés, et eux
 *       seuls, avec ses sources (#3930).
 *
 *  Les réponses simulées ont le TYPE du client (`#lib/api/schema-coupe`) : un champ que le
 *  serveur ajoute s'ajoute ici (#3446). Les lots sont inventés.
 */
import type { CaseLotCoupe, PlanResidence, SchemaCoupe } from '../src/lib/api';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';

function lot(id: number, numero: string, nature: string, porte: string | null): CaseLotCoupe {
	const libelle = { logement: 'Logement', parking: 'Parking', cave: 'Cave' }[nature] ?? nature;
	return {
		id,
		numero,
		numero_usage: porte,
		nom_courant: null,
		nature,
		libelle_nature: libelle,
		nom_du_lot:
			[nature === 'parking' ? 'Place' : libelle, porte].filter(Boolean).join(' ') +
			` (lot ${numero})`,
	};
}

const SCHEMA: SchemaCoupe = {
	batiments: [
		{
			id: 1,
			libelle: 'Bât. 1 (D)',
			niveaux: [
				{
					etage: 2,
					libelle: '2ème étage',
					lots: [lot(12, '214', 'logement', '3'), lot(13, '215', 'logement', '12')],
				},
				{
					etage: 0,
					libelle: 'RDC',
					lots: [
						lot(14, '201', 'logement', null),
						{
							...lot(15, '202', 'cave', '7'),
							nom_courant: 'Local à vélos',
							nom_du_lot: 'Local à vélos (lot 202)',
						},
					],
				},
			],
		},
		{
			id: 2,
			libelle: 'Bât. 2 (C)',
			niveaux: [
				{ etage: 1, libelle: '1er étage', lots: [lot(21, '305', 'logement', '7')] },
				{ etage: null, libelle: '', lots: [lot(22, '306', 'logement', null)] },
			],
		},
	],
	sous_sols: [
		{
			etage: -1,
			libelle: 'SS 1',
			circulations: [
				{
					code: 'bat:3/ascenseur',
					libelle: 'Bât. 3 › Ascenseur',
					lots: [lot(31, '417', 'cave', null)],
				},
			],
		},
		{
			etage: -2,
			libelle: 'SS 2',
			circulations: [
				{
					code: 'bat:3/ascenseur',
					libelle: 'Bât. 3 › Ascenseur',
					lots: [lot(41, '450', 'parking', '9'), lot(42, '451', 'parking', '10')],
				},
				{ code: null, libelle: '', lots: [lot(43, '460', 'parking', '1')] },
			],
		},
	],
	non_situes: [lot(51, '999', 'logement', null)],
};

async function simulerPlan(page: import('@playwright/test').Page) {
	await simulerApi(page, (chemin) => (chemin === '/api/lots/schema-coupe' ? SCHEMA : undefined));
}

test('le schéma rend les bâtiments, les sous-sols par circulation et les lots non situés', async ({
	page,
}) => {
	await simulerPlan(page);
	await page.goto('/espace-cs/plan-lots');
	await attendreHydratation(page);

	const bat1 = page.locator('section', { has: page.getByRole('heading', { name: 'Bât. 1 (D)' }) });
	await expect(bat1).toContainText('2ème étage');
	await expect(bat1).toContainText('RDC');
	//  Un lot sans étage reste dans son bâtiment, sur la rangée « Étage non renseigné ».
	const bat2 = page.locator('section', { has: page.getByRole('heading', { name: 'Bât. 2 (C)' }) });
	await expect(bat2).toContainText('Étage non renseigné');
	await expect(bat2.getByRole('link', { name: /306/ })).toBeVisible();

	const ss2 = page.locator('section', { has: page.getByRole('heading', { name: 'SS 2' }) });
	await expect(ss2).toContainText('Bât. 3 › Ascenseur');
	await expect(ss2).toContainText('Sans circulation');
	await expect(page.getByRole('heading', { name: 'Non situés' })).toBeVisible();
	await expect(page.getByText(/Schéma, pas à l’échelle/)).toBeVisible();

	//  La case dit la porte, puis le lot ; elle mène à la fiche du lot.
	const case12 = page.getByRole('link', { name: 'Logement 3 (lot 214)' });
	await expect(case12).toContainText('3');
	await expect(case12).toContainText('lot 214');
	await expect(case12).toHaveAttribute('href', '/espace-cs/fiches?lot=12');

	//  Un nom courant tait la porte que la case montre : l'étiquette lue la redit (#3975).
	await expect(page.getByRole('link', { name: 'Local à vélos (lot 202), n° 7' })).toBeVisible();
});

test('l’adresse allume un lot, et la recherche allume ceux qui répondent', async ({ page }) => {
	await simulerPlan(page);
	await page.goto('/espace-cs/plan-lots?lot=42');
	await attendreHydratation(page);

	const place = page.locator('#lot-42');
	await expect(place).toHaveAttribute('aria-current', 'location');
	await expect(place).toBeInViewport();
	await expect(page.locator('[aria-current="location"]')).toHaveCount(1);

	await page.getByRole('searchbox').fill('214');
	await expect(page.getByRole('status')).toHaveText('1 lot trouvé');
	await expect(page.locator('#lot-12')).toHaveAttribute('aria-current', 'location');
	await page.getByRole('searchbox').fill('45');
	await expect(page.getByRole('status')).toHaveText('2 lots trouvés');
});

test('le schéma tient dans la largeur de l’écran @mise-en-page', async ({ page }) => {
	await simulerPlan(page);
	await page.goto('/espace-cs/plan-lots');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'SS 2' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'le plan des lots');
});

const PLAN_SITUE: PlanResidence = {
	situe: true,
	adresse_lue: '1 rue Inventée 00001 Exempleville',
	angle: 0,
	lu_le: null,
	source:
		'Sources : IGN — BD TOPO®, cadastre (API Carto), Base adresse nationale ; Licence Ouverte 2.0',
	largeur: 44,
	hauteur: 34,
	parcelles: [
		[
			[2, 2],
			[42, 2],
			[42, 32],
			[2, 32],
		],
	],
	contours: [
		{
			id: 1,
			reference: 'BATIMENT_ESSAI_1',
			batiment_id: 1,
			libelle: 'Bât. 1 (D)',
			points: [
				[7, 7],
				[17, 7],
				[17, 27],
				[7, 27],
			],
			centre: [12, 17],
			surface: 200,
			rang: 1,
			notable: true,
		},
		{
			id: 2,
			reference: 'ANNEXE_ESSAI',
			batiment_id: null,
			libelle: '',
			points: [
				[35, 5],
				[38, 5],
				[38, 8],
				[35, 8],
			],
			centre: [36.5, 6.5],
			surface: 9,
			rang: 2,
			notable: false,
		},
	],
	batiments: [{ id: 1, libelle: 'Bât. 1 (D)' }],
};

test('la résidence située, le plan à l’échelle montre ses bâtiments rattachés et ses sources', async ({
	page,
}) => {
	await simulerApi(page, (chemin) =>
		chemin === '/api/lots/schema-coupe' ? SCHEMA : chemin === '/api/plan' ? PLAN_SITUE : undefined,
	);
	await page.goto('/espace-cs/plan-lots');
	await attendreHydratation(page);

	const dessin = page.getByRole('img', { name: /à l’échelle/ });
	await expect(dessin).toBeVisible();
	await expect(dessin.locator('text', { hasText: 'Bât. 1 (D)' })).toHaveCount(1);
	//  L'annexe sans bâtiment ne se trace pas pour le conseil : un polygone par bâtiment
	//  rattaché, plus la parcelle.
	await expect(dessin.locator('polygon')).toHaveCount(2);
	await expect(page.getByText(/Sources : IGN/)).toBeVisible();
});
