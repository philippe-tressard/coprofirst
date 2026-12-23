/*
 *  **Les niveaux du plan des lots (#3931)** : la vue « Plan » de l'Espace CS, et l'éditeur
 *  d'Admin › Copropriété › Lots.
 *
 *  Ce que le test tient :
 *    1. un niveau dessiné ouvre la vue « Plan », sur son bâtiment et son étage ; toucher un lot
 *       le nomme et mène à sa fiche ;
 *    2. `?lot=` ouvre l'étage du lot, la coupe s'il n'est pas dessiné ; la recherche aussi ;
 *    3. l'éditeur dessine, coupe, pose une porte, attache un lot, annule — et envoie exactement
 *       ce qui est à l'écran, avec la révision lue ;
 *    4. un refus du serveur laisse le dessin en place ; quitter sans enregistrer se confirme ;
 *    5. un contrôle mène à la zone en cause ;
 *    6. au téléphone, le plan se lit et ne se dessine pas ;
 *    7. les pages disent la même chose (#3992) : étages de gauche à droite en montant, « ESC » sur
 *       le dessin, côtés nommés, porte du lot choisi en rouge, box entre des murs.
 *
 *  Formes et numéros inventés ; les réponses simulées ont le type du client (#3446).
 */
import type { Page } from '@playwright/test';
import type {
	AtelierNiveau,
	ControlesPlan,
	NiveauPlan,
	NiveauResume,
	NiveauSaisi,
	PlanResidence,
	PointsPlan,
	SchemaCoupe,
	ZonePlan,
} from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { rect } from './plan-formes';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

function lot(id: number, numero: string) {
	return { id, numero, nom_du_lot: `Logement (lot ${800 + id})`, nature: 'logement' };
}

function zone(id: number, points: PointsPlan, reste: Partial<ZonePlan>): ZonePlan {
	const [a, , c] = points;
	return {
		id,
		nature: 'lot',
		teinte: 'logement',
		libelle: (reste.lots ?? []).map((l) => l.numero).join(' · '),
		centre: [(a[0] + c[0]) / 2, (a[1] + c[1]) / 2],
		points,
		portes: [],
		seuils: [],
		colonne: null,
		circulation_perimetre_id: null,
		lots: [],
		...reste,
	};
}

/** Un niveau de 24 × 12 m : deux logements au-dessus d'un couloir, rien au-dessous. */
function niveau(id: number, etage: number, libelle: string, lots: [number, number]): NiveauPlan {
	return {
		id,
		batiment_id: 1,
		batiment: 'Bât. 1 (D)',
		etage,
		libelle,
		lots,
		revision: 4,
		contours: [rect(0, 0, 24, 12)],
		orientations: { haut: 'Jardins', droite: '', bas: 'Rue Inventée', gauche: '' },
		cadre: [-2, -2, 28, 16],
		entrees: [],
		legende: [
			{ teinte: 'logement', libelle: 'Logement' },
			{ teinte: 'commune', libelle: 'Partie commune' },
		],
		zones: [
			zone(id * 10 + 1, rect(0, 0, 12, 5), { lots: [lot(lots[0], `${lots[0]}`)] }),
			zone(id * 10 + 2, rect(12, 0, 12, 5), { lots: [lot(lots[1], `${lots[1]}`)] }),
			zone(id * 10 + 3, rect(0, 5, 24, 2), {
				nature: 'couloir',
				teinte: 'commune',
				libelle: 'Couloir',
			}),
		],
	};
}

const ETAGE_2 = niveau(2, 2, '2ème étage', [21, 22]);
const ETAGE_1 = niveau(1, 1, '1er étage', [11, 12]);
/** Un sous-sol commun aux bâtiments : un box, qui a une porte, et une place ouverte. */
const SOUS_SOL: NiveauPlan = {
	...niveau(3, -2, 'SS 2', [31, 32]),
	batiment_id: null,
	batiment: 'Commun',
	legende: [
		{ teinte: 'box', libelle: 'Box fermé' },
		{ teinte: 'parking', libelle: 'Place ouverte' },
	],
	zones: [
		zone(31, rect(0, 0, 12, 5), {
			teinte: 'box',
			portes: [[6, 5]],
			seuils: [rect(5, 5, 2, 0).slice(0, 2)],
			lots: [lot(31, '31')],
		}),
		zone(32, rect(12, 0, 12, 5), { teinte: 'parking', lots: [lot(32, '32')] }),
	],
};
//  Comme l'API les range : du plus bas au plus haut, les niveaux communs après.
const NIVEAUX: NiveauResume[] = [ETAGE_1, ETAGE_2, SOUS_SOL].map(
	({ id, batiment_id, batiment, etage, libelle, lots }) => ({
		id,
		batiment_id,
		batiment,
		etage,
		libelle,
		lots,
	}),
);

const caseDe = (id: number) => ({
	id,
	numero: `${800 + id}`,
	numero_usage: `${id}`,
	nom_courant: null,
	nature: 'logement',
	libelle_nature: 'Logement',
	nom_du_lot: `Logement (lot ${800 + id})`,
});
const SCHEMA: SchemaCoupe = {
	batiments: [
		{
			id: 1,
			libelle: 'Bât. 1 (D)',
			niveaux: [
				{ etage: 2, libelle: '2ème étage', lots: [21, 22].map(caseDe) },
				{ etage: 1, libelle: '1er étage', lots: [11, 12, 13].map(caseDe) },
			],
		},
	],
	sous_sols: [],
	non_situes: [],
};

const RESIDENCE: PlanResidence = {
	situe: true,
	adresse_lue: '1 rue Inventée 00001 Exempleville',
	angle: 0,
	lu_le: null,
	source: 'Sources : IGN',
	largeur: 30,
	hauteur: 20,
	parcelles: [rect(1, 1, 28, 18)],
	contours: [
		{
			id: 1,
			reference: 'BATIMENT_ESSAI_1',
			batiment_id: 1,
			libelle: 'Bât. 1 (D)',
			points: rect(3, 4, 24, 12),
			centre: [15, 10],
			surface: 288,
			rang: 1,
			notable: true,
		},
	],
	batiments: [{ id: 1, libelle: 'Bât. 1 (D)' }],
};

const ATELIER: AtelierNiveau = {
	niveau: ETAGE_1,
	lots: [11, 12, 13].map((id) => ({ ...lot(id, `${id}`), au_niveau: true, place: id !== 13 })),
	circulations: [{ id: 5, libelle: 'Bât. 1 › Ascenseur' }],
	natures: [
		{ code: 'lot', libelle: 'Lot', sur_le_dessin: 'Lot' },
		{ code: 'balcon', libelle: 'Balcon', sur_le_dessin: 'Balcon' },
		{ code: 'escalier', libelle: 'Escalier', sur_le_dessin: 'ESC' },
		{ code: 'cage', libelle: 'Cage', sur_le_dessin: 'Cage' },
		{ code: 'couloir', libelle: 'Couloir', sur_le_dessin: 'Couloir' },
	],
};

const CONTROLES: ControlesPlan = {
	alertes: [
		{
			code: 'ecart_tantiemes',
			niveau_id: 1,
			lieu: 'Bât. 1 (D), 1er étage',
			objets: ['Logement (lot 812)'],
			zones: [12],
			mesure: 22,
		},
	],
	lots_places: 4,
	lots_total: 5,
};

function reponse(chemin: string): unknown {
	return {
		'/api/lots/schema-coupe': SCHEMA,
		'/api/plan': RESIDENCE,
		'/api/plan/niveaux': NIVEAUX,
		'/api/plan/niveaux/1': ETAGE_1,
		'/api/plan/niveaux/2': ETAGE_2,
		'/api/plan/niveaux/3': SOUS_SOL,
		'/api/plan/niveaux/1/atelier': ATELIER,
		'/api/plan/controles': CONTROLES,
	}[chemin];
}

async function lire(page: Page, suite = '') {
	await simulerApi(page, reponse);
	await page.goto(`/espace-cs/plan-lots${suite}`);
	await attendreHydratation(page);
}

const pastille = (page: Page, nom: string) => page.getByRole('button', { name: nom, exact: true });

test('un niveau dessiné s’ouvre en plan ; toucher un lot le nomme et mène à sa fiche', async ({
	page,
}) => {
	await lire(page);
	//  Le niveau le plus proche du sol s'ouvre, et les étages montent de gauche à droite.
	const plan = page.getByRole('group', { name: 'Plan : Bât. 1 (D), 1er étage' });
	await expect(plan).toBeVisible();
	await expect(
		page.getByRole('group', { name: 'Étage', exact: true }).getByRole('button'),
	).toHaveText(['SS 2', '1er étage', '2ème étage']);
	await expect(pastille(page, 'Plan')).toHaveClass(/active/);
	await expect(page.getByText('Rue Inventée')).toBeVisible();

	await pastille(page, '2ème étage').click();
	await expect(page.getByRole('group', { name: 'Plan : Bât. 1 (D), 2ème étage' })).toBeVisible();
	await pastille(page, '1er étage').click();
	await plan.getByRole('button', { name: 'Logement (lot 812)' }).click();
	await expect(page.getByRole('link', { name: 'Fiche : Logement (lot 812)' })).toHaveAttribute(
		'href',
		'/espace-cs/fiches?lot=12',
	);

	await pastille(page, 'Résidence').click();
	await expect(page.getByRole('img', { name: /à l’échelle/ })).toBeVisible();

	await pastille(page, 'Coupe').click();
	await expect(page).toHaveURL(/vue=coupe/);
	await expect(page.getByRole('heading', { name: 'Bât. 1 (D)' })).toBeVisible();
});

test('l’adresse et la recherche ouvrent l’étage du lot, ou la coupe s’il n’est pas dessiné', async ({
	page,
}) => {
	await lire(page, '?lot=12');
	const plan = page.getByRole('group', { name: 'Plan : Bât. 1 (D), 1er étage' });
	await expect(plan.getByRole('button', { name: 'Logement (lot 812)' })).toHaveAttribute(
		'aria-pressed',
		'true',
	);

	await page.getByRole('searchbox').fill('821');
	await expect(page.getByRole('group', { name: 'Plan : Bât. 1 (D), 2ème étage' })).toBeVisible();
	await page.getByRole('searchbox').fill('813');
	await expect(page.getByText('dont 1 pas encore dessiné')).toBeVisible();

	await page.goto('/espace-cs/plan-lots?lot=13');
	await attendreHydratation(page);
	await expect(page.locator('#lot-13')).toHaveAttribute('aria-current', 'location');
});

test('un sous-sol commun se lit à gauche des étages, et un box y a des murs', async ({ page }) => {
	await lire(page);
	await expect(pastille(page, 'Commun')).toHaveCount(0);
	await pastille(page, 'SS 2').click();
	await expect(pastille(page, 'Bât. 1 (D)')).toHaveClass(/active/);
	await expect(page.getByText('Box fermé')).toBeVisible();
	await expect(page.getByText('Place ouverte')).toBeVisible();
	const plan = page.getByRole('group', { name: /^Plan : / });
	const epaisseur = (n: number) =>
		plan
			.locator('polygon.zone')
			.nth(n)
			.evaluate((z) => parseFloat(getComputedStyle(z).strokeWidth));
	expect(await epaisseur(0)).toBeGreaterThan(await epaisseur(1));
});

test('le plan d’un niveau tient dans la largeur de l’écran @mise-en-page', async ({ page }) => {
	await lire(page);
	await expect(page.getByRole('group', { name: /^Plan : / })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'le plan d’un niveau');
});

// ── L'éditeur ──────────────────────────────────────────────────────────────────────────────

const toile = (page: Page) => page.getByRole('img', { name: /en cours de dessin/ });

/** Un point du plan, en mètres, à sa place sur l'écran. */
async function surEcran(page: Page, x: number, y: number): Promise<[number, number]> {
	return toile(page).evaluate(
		(svg, [px, py]) => {
			const p = new DOMPoint(px, py).matrixTransform((svg as SVGSVGElement).getScreenCTM()!);
			return [p.x, p.y];
		},
		[x, y],
	);
}

async function glisser(page: Page, de: [number, number], a: [number, number]) {
	await page.mouse.move(...(await surEcran(page, ...de)));
	await page.mouse.down();
	await page.mouse.move(...(await surEcran(page, ...a)), { steps: 5 });
	await page.mouse.up();
}

async function cliquer(page: Page, x: number, y: number) {
	await page.mouse.click(...(await surEcran(page, x, y)));
}

async function ouvrirLEditeur(page: Page) {
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : reponse(chemin)));
	await page.goto('/admin?onglet=lots');
	await attendreHydratation(page);
	await page.getByLabel('Niveau', { exact: true }).selectOption({ label: 'Bât. 1 (D), 1er étage' });
	await expect(toile(page)).toBeVisible();
	await toile(page).scrollIntoViewIfNeeded();
}

const enregistrer = (page: Page) => page.getByRole('button', { name: 'Enregistrer', exact: true });

/** Ce que l'enregistrement envoie. */
async function envoye(page: Page): Promise<NiveauSaisi> {
	const requete = page.waitForRequest(
		(r) => r.method() === 'PUT' && r.url().endsWith('/api/plan/niveaux/1'),
	);
	await enregistrer(page).click();
	return (await requete).postDataJSON() as NiveauSaisi;
}

test.describe('l’éditeur, au bureau', () => {
	test.skip(({ isMobile }) => isMobile, 'le plan se dessine à la souris');

	test('dessiner, couper, attacher et poser une porte : ce qui part est ce qu’on voit', async ({
		page,
	}) => {
		await ouvrirLEditeur(page);
		await expect(enregistrer(page)).toBeDisabled();

		//  Un rectangle approximatif sous le couloir : ses bords s'aimantent au couloir et aux murs.
		await pastille(page, 'Rectangle').click();
		await glisser(page, [0.15, 7.1], [23.9, 11.9]);
		await pastille(page, 'Couper │').click();
		await cliquer(page, 12, 9);
		await pastille(page, 'Porte').click();
		await cliquer(page, 4, 7);

		await pastille(page, 'Choisir').click();
		await cliquer(page, 4, 10);
		await page.getByLabel('Attacher un lot').selectOption({ label: 'Logement (lot 813)' });

		const corps = await envoye(page);
		expect(corps.revision).toBe(4);
		expect(corps.contours).toEqual(ETAGE_1.contours);
		expect(corps.orientations).toEqual(ETAGE_1.orientations);
		expect(corps.zones).toHaveLength(5);
		const neuve = corps.zones.find((z) => z.lot_ids.includes(13))!;
		expect([...neuve.points].sort((a, b) => a[0] - b[0] || a[1] - b[1])).toEqual([
			[0, 7],
			[0, 12],
			[12, 7],
			[12, 12],
		]);
		//  La porte est sur le mur, là où l'on a cliqué — du côté de la zone ou du couloir.
		const portes = corps.zones.flatMap((z) => z.portes);
		expect(portes).toHaveLength(1);
		expect(portes[0][1]).toBe(7);
	});

	test('l’éditeur dessine comme la page qu’on lira', async ({ page }) => {
		await ouvrirLEditeur(page);
		await expect(page.getByText('Rue Inventée', { exact: true })).toBeVisible();
		await expect(toile(page).getByText('10 m', { exact: true })).toBeVisible();

		await pastille(page, 'Rectangle').click();
		await page.getByLabel('Nature à dessiner').selectOption('escalier');
		await glisser(page, [8, 8], [12, 11]);
		await expect(toile(page).getByText('ESC', { exact: true })).toBeVisible();
		await expect(page.getByRole('group', { name: 'Zones du niveau' })).toContainText('Escalier');

		//  La porte du lot choisi ressort en rouge, par-dessus le couloir ; lâché, elle se range.
		await pastille(page, 'Choisir').click();
		await cliquer(page, 4, 2);
		await pastille(page, 'Porte').click();
		await cliquer(page, 4, 5);
		await expect(toile(page).locator('.porte-allumee')).toHaveCount(1);
		await page.keyboard.press('Escape');
		await page.keyboard.press('Escape');
		await expect(toile(page).locator('.porte-allumee')).toHaveCount(0);
	});

	test('annuler et rétablir, au bouton et au clavier', async ({ page }) => {
		await ouvrirLEditeur(page);
		const lignes = page.getByRole('group', { name: 'Zones du niveau' }).getByRole('button');
		await expect(lignes).toHaveCount(4);
		await lignes.filter({ hasText: 'Lot 12' }).click();
		await page.getByRole('button', { name: 'Retirer du plan' }).click();
		await expect(lignes).toHaveCount(3);
		await page.getByRole('button', { name: 'Annuler le dernier geste' }).click();
		await expect(lignes).toHaveCount(4);
		await expect(enregistrer(page)).toBeDisabled();
		await page.getByRole('button', { name: 'Rétablir' }).click();
		await expect(lignes).toHaveCount(3);
		await page.keyboard.press('ControlOrMeta+z');
		await expect(lignes).toHaveCount(4);
	});

	test('un refus du serveur laisse le dessin en place, et quitter se confirme', async ({
		page,
	}) => {
		await ouvrirLEditeur(page);
		await page.route('**/api/plan/niveaux/1', (route) =>
			route.request().method() === 'PUT'
				? route.fulfill({
						status: 409,
						contentType: 'application/json',
						body: JSON.stringify({ detail: 'Ce niveau a changé depuis que vous l’avez ouvert.' }),
					})
				: route.fallback(),
		);
		await cliquer(page, 4, 2);
		await page.getByLabel('Largeur (m)').fill('10');
		await page.getByLabel('Largeur (m)').blur();
		await enregistrer(page).click();
		await expect(page.getByText('Ce niveau a changé depuis')).toBeVisible();
		await expect(page.getByText('Changements non enregistrés')).toBeVisible();
		await expect(page.getByLabel('Largeur (m)')).toHaveValue('10');

		await page.getByRole('link', { name: 'Annuaire' }).first().click();
		await page.getByRole('dialog').getByRole('button', { name: 'Annuler' }).click();
		await expect(page).toHaveURL(/\/admin/);
		await expect(page.getByLabel('Largeur (m)')).toHaveValue('10');
		await page.getByRole('link', { name: 'Annuaire' }).first().click();
		await page.getByRole('button', { name: 'Quitter sans enregistrer' }).click();
		await expect(page).toHaveURL(/\/annuaire/);
	});

	test('une cage à peine dessinée s’enregistre, puis se reporte sur les autres niveaux', async ({
		page,
	}) => {
		await ouvrirLEditeur(page);
		//  Le serveur rend les zones dans l'ordre envoyé, chacune avec son identifiant.
		const rendu: NiveauPlan = {
			...ETAGE_1,
			revision: 5,
			zones: [
				...ETAGE_1.zones,
				zone(77, rect(8, 8, 4, 3), { nature: 'cage', teinte: 'cage', libelle: 'Cage' }),
			],
		};
		const json = (corps: unknown) => ({
			status: 200,
			contentType: 'application/json',
			body: JSON.stringify(corps),
		});
		await page.route('**/api/plan/niveaux/1', (route) =>
			route.request().method() === 'PUT' ? route.fulfill(json(rendu)) : route.fallback(),
		);
		await page.route('**/api/plan/zones/77/reporter', (route) =>
			route.fulfill(
				json({ ...rendu, zones: rendu.zones.map((z) => (z.id === 77 ? { ...z, colonne: 1 } : z)) }),
			),
		);

		await pastille(page, 'Rectangle').click();
		await page.getByLabel('Nature à dessiner').selectOption('cage');
		await glisser(page, [8, 8], [12, 11]);
		const report = page.waitForRequest(
			(r) => r.method() === 'POST' && r.url().endsWith('/api/plan/zones/77/reporter'),
		);
		await page
			.getByRole('button', { name: 'Enregistrer et reporter sur les autres niveaux' })
			.click();
		await report;
		await expect(page.getByText('La cage est posée sur les autres niveaux')).toBeVisible();
		await expect(page.getByLabel('Nature de la zone')).toHaveValue('cage');
		await expect(enregistrer(page)).toBeDisabled();
	});

	test('un contrôle mène à la zone en cause', async ({ page }) => {
		await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : reponse(chemin)));
		await page.goto('/admin?onglet=lots');
		await attendreHydratation(page);
		await expect(page.getByText('4 lots placés sur 5.')).toBeVisible();
		await page.getByRole('button', { name: /À vérifier/ }).click();
		await expect(page.getByText(/Logement \(lot 812\) : dessiné 22\s% plus grand/)).toBeVisible();
		await page.getByRole('button', { name: 'Montrer sur le plan' }).click();
		await expect(toile(page)).toBeInViewport();
		await expect(toile(page).locator('.allume')).toHaveCount(1);
	});
});

test('au téléphone, l’administration lit les contrôles et ne dessine pas', async ({
	page,
}, info) => {
	test.skip(!info.project.use.isMobile, 'au bureau, l’éditeur est offert');
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : reponse(chemin)));
	await page.goto('/admin?onglet=lots');
	await attendreHydratation(page);
	await expect(page.getByText(/se dessine sur un ordinateur/)).toBeVisible();
	await expect(page.getByRole('button', { name: 'Nouveau niveau' })).toBeHidden();
	await page.getByRole('button', { name: /À vérifier/ }).click();
	await expect(page.getByText(/Logement \(lot 812\) : dessiné/)).toBeVisible();
	//  Il ouvrirait un éditeur qui n'est pas montré ici.
	await expect(page.getByRole('button', { name: 'Montrer sur le plan' })).toBeHidden();
});
