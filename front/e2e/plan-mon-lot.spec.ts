/*
 *  **« Où se trouve mon lot » dans « Mes lots & accès »** (#3990).
 *
 *  Ce que le test tient :
 *    1. la fiche d'un lot montre l'étage où il est dessiné, le lot en valeur, et rien ne s'y
 *       touche : aucune fiche n'est proposée à un résident ;
 *    2. un lot que personne n'a dessiné n'affiche rien ; un plan illisible le dit ;
 *    3. le bailleur choisit parmi tous ses lots (#4034), le locataire voit l'étage de son bail ;
 *    4. au téléphone, l'écran ne défile pas de côté.
 *
 *  Le masquage des voisins se juge sur l'API (`test_plan_mes_niveaux.py`). Formes inventées.
 */
import type { Page } from '@playwright/test';
import type { NiveauATracer, ZoneATracer } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { rect } from './plan-formes';

const LOTS = [
	{
		id: 11,
		numero: '811',
		nom_du_lot: 'Logement 11 (lot\u00a0811)',
		type: 'appartement',
		etage: 1,
	},
	{
		id: 12,
		numero: '812',
		nom_du_lot: 'Logement 12 (lot\u00a0812)',
		type: 'appartement',
		etage: 1,
	},
	{ id: 40, numero: '840', nom_du_lot: 'Cave (lot\u00a0840)', type: 'cave', etage: -1 },
].map((l) => ({
	...l,
	batiment_nom: 'Bât. 1',
	batiment_situation: 'Bât. 1',
	libelle_type: l.type,
	libelle_type_complet: l.type,
}));

function zone(id: number, x: number, reste: Partial<ZoneATracer>): ZoneATracer {
	return {
		id,
		teinte: 'autre_lot',
		libelle: '',
		centre: [x + 4, 2.5],
		points: rect(x, 0, 8, 5),
		seuils: [],
		partagee: false,
		lots: [],
		...reste,
	};
}
const mien = (id: number, x: number) =>
	zone(id, x, {
		teinte: 'mon_lot',
		libelle: `${id}`,
		seuils: [
			[
				[x + 3.5, 5],
				[x + 4.5, 5],
			],
		],
		lots: [
			{ id, numero: `${id}`, nom_du_lot: `Logement ${id} (lot\u00a08${id})`, nature: 'logement' },
		],
	});

const ETAGE: NiveauATracer = {
	id: 1,
	batiment_id: 1,
	batiment: 'Bât. 1 (D)',
	etage: 1,
	libelle: '1er étage',
	lots: [11, 12],
	contours: [rect(0, 0, 24, 8)],
	orientations: { haut: 'Jardins', droite: '', bas: 'Rue Inventée', gauche: '' },
	cadre: [-1, -1, 26, 12],
	entrees: [
		{ depuis: [12, 9.8], vers: [12, 8], libelle: 'Entrée résidence (RDC)', a_ce_niveau: false },
	],
	legende: [
		{ teinte: 'mon_lot', libelle: 'Mon lot' },
		{ teinte: 'autre_lot', libelle: 'Autres lots' },
	],
	signes: [{ nature: 'extincteur', point: [12, 6.5], angle: 0, libelle: 'Extincteur', texte: '' }],
	legende_signes: [{ nature: 'extincteur', libelle: 'Extincteur', texte: '', oriente: false }],
	zones: [mien(11, 0), mien(12, 8), zone(3, 16, {})],
	portions: [],
};

const RESIDENT = { ...MEMBRE_CS, role: 'propriétaire', roles: ['propriétaire'] };

async function ouvrir(page: Page, moi: unknown, reponses: Record<string, unknown> = {}) {
	const servies: Record<string, unknown> = {
		'/api/auth/me': moi,
		'/api/lots/mes-lots': LOTS,
		'/api/lots/mes-charges': { colonnes: [], lignes: [], non_appelees: [] },
		'/api/plan/mes-niveaux': [ETAGE],
		...reponses,
	};
	await simulerApi(page, (chemin) => servies[chemin]);
	await page.goto('/mon-lot');
	await attendreHydratation(page);
}

const plan = (page: Page) => page.getByRole('region', { name: 'Où se trouve mon lot' });

test('la fiche de mon lot montre son étage, le lot en valeur sous son numéro @mise-en-page', async ({
	page,
}) => {
	await ouvrir(page, { ...RESIDENT, statut: 'copropriétaire_résident' });
	await expect(plan(page)).toContainText('Bât. 1 (D) · 1er étage');
	const dessin = plan(page).getByRole('group', { name: 'Plan : Bât. 1 (D), 1er étage' });
	await expect(dessin).toBeVisible();
	await expect(dessin.locator('.zone.allume')).toHaveCount(1);
	//  Son contour passe par-dessus les voisins (#3999).
	await expect(dessin.locator('.en-valeur')).toHaveCount(1);
	await expect(dessin.locator('.en-valeur')).toHaveCSS('stroke-width', '1.5px');
	//  Sous les yeux, l'or bat trois fois puis reste fixe ; jamais pour qui réduit les animations.
	await dessin.scrollIntoViewIfNeeded();
	const lot = dessin.locator('.zone.allume');
	await expect(lot).toHaveCSS('animation-iteration-count', '3');
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await expect(lot).toHaveCSS('animation-name', 'none');
	//  La forme n'écrit que le numéro ; le nom complet vient au survol, au focus ou au toucher.
	await expect(dessin.locator('.libelle').first()).toHaveText('11');
	const mien = dessin.getByRole('button', { name: 'Logement 11 (lot 811)' });
	const nom = plan(page).locator('.nom');
	await expect(nom).toHaveCount(0);
	await mien.hover();
	await expect(nom).toHaveText('Logement 11 (lot 811)');
	await page.mouse.move(0, 0);
	await expect(nom).toHaveCount(0);
	await mien.click();
	await expect(nom).toHaveText('Logement 11 (lot 811)');
	await page.getByRole('heading', { name: 'Bât. 1 / Logement 11 (lot 811)' }).click();
	await expect(nom).toHaveCount(0);
	await expect(dessin.locator('.porte-allumee')).toHaveCount(1);
	//  Le plan est sous le texte de la fiche, jamais à côté.
	const texte = await page.locator('.carte-lot dl').boundingBox();
	const cadre = await dessin.boundingBox();
	expect(cadre!.y).toBeGreaterThan(texte!.y + texte!.height);
	//  L'étage se lit d'abord ; l'entrée, qui est en bas, reste un repère discret (#3999).
	const etage = plan(page).getByText('Bât. 1 (D) · 1er étage');
	const entree = dessin.getByText('Entrée résidence (RDC)');
	await expect(etage).toHaveCSS('font-weight', '700');
	await expect(entree).toHaveCSS('font-weight', '400');
	await expect(plan(page)).toContainText('Autres lots');
	await expect(dessin.locator('[data-signe]')).toHaveCount(1);
	await expect(plan(page).getByRole('listitem').filter({ hasText: 'Extincteur' })).toBeVisible();
	//  Mes deux lots se nomment ; le voisin, muet, n'offre rien.
	await expect(dessin.getByRole('button')).toHaveCount(2);
	await expect(plan(page).getByRole('link')).toHaveCount(0);
	await attendreSansDefilementHorizontal(page);

	//  Une cave que personne n'a dessinée : la fiche reste, sans plan ni message.
	await page.getByRole('button', { name: 'Bât. 1 / Cave (lot 840)' }).click();
	await expect(page.getByRole('heading', { name: 'Bât. 1 / Cave (lot 840)' })).toBeVisible();
	await expect(plan(page)).toHaveCount(0);
});

test('un plan qui n’a pas pu se lire le dit, et la fiche du lot reste', async ({ page }) => {
	await ouvrir(page, { ...RESIDENT, statut: 'copropriétaire_résident' }, {});
	await page.route('**/api/plan/mes-niveaux', (r) =>
		r.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"Panne"}' }),
	);
	await page.reload();
	await attendreHydratation(page);
	await expect(page.getByText('Le plan de votre étage n’a pas pu être chargé')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Bât. 1 / Logement 11 (lot 811)' })).toBeVisible();
});

test('le bailleur choisit parmi tous ses lots ; un lot non dessiné n’a pas de plan @mise-en-page', async ({
	page,
}) => {
	await ouvrir(page, { ...RESIDENT, statut: 'copropriétaire_bailleur' });
	const choix = page.getByRole('group', { name: 'Lot affiché' });
	await expect(choix.getByRole('button')).toHaveCount(3);
	const allume = plan(page).locator('.zone.allume');
	await expect(allume).toHaveAttribute('points', /^0,0 /);
	await choix.getByRole('button', { name: 'Bât. 1 / Logement 12 (lot 812)' }).click();
	await expect(allume).toHaveAttribute('points', /^8,0 /);
	await choix.getByRole('button', { name: 'Bât. 1 / Cave (lot 840)' }).click();
	await expect(page.locator('.plan-des-lots')).toHaveCount(0);
	await attendreSansDefilementHorizontal(page);
});

test('le locataire voit l’étage du lot de son bail en cours, pas celui d’un bail terminé', async ({
	page,
}) => {
	const bail = (id: number, lot_id: number, statut: string) => ({
		id,
		lot_id,
		statut,
		lot_batiment_nom: 'Bât. 1',
		lot_batiment_situation: 'Bât. 1',
		lot_nom: `Logement ${lot_id}`,
		lot_libelle_type_complet: 'Appartement',
		lot_etage_libelle: '1er',
		bailleur_cle: `compte:${id}`,
		date_entree: '2026-01-01',
		date_entree_connue: true,
		date_sortie_prevue: null,
		date_sortie_reelle: null,
		objets: [],
		acces: [],
	});
	await ouvrir(
		page,
		{ ...RESIDENT, role: 'résident', roles: ['résident'], statut: 'locataire' },
		{
			'/api/lots/mes-lots': [],
			'/api/bailleur/mes-locations': [bail(1, 11, 'actif'), bail(2, 12, 'termine')],
		},
	);
	await expect(plan(page)).toHaveCount(1);
	await expect(plan(page).locator('.zone.allume')).toHaveCount(1);
	await page.getByRole('button', { name: /Archives/ }).click();
	await expect(page.getByText('Bât. 1 / Logement 12')).toBeVisible();
	await expect(plan(page)).toHaveCount(1);
});

test('une petite place dans un long sous-sol s’ouvre d’assez près pour lire son numéro', async ({
	page,
}) => {
	const place = (id: number, x: number, reste: Partial<ZoneATracer>): ZoneATracer => ({
		...zone(id, x, reste),
		centre: [x + 1.25, 2.5],
		points: rect(x, 0, 2.5, 5),
	});
	const { lots, teinte, libelle } = mien(11, 0);
	await ouvrir(
		page,
		{ ...RESIDENT, statut: 'copropriétaire_résident' },
		{
			'/api/plan/mes-niveaux': [
				{
					...ETAGE,
					cadre: [-1, -1, 152, 12],
					contours: [rect(0, 0, 150, 10)],
					zones: [place(1, 100, { lots, teinte, libelle }), place(2, 102.5, {})],
				},
			],
		},
	);
	const dessin = plan(page).getByRole('group', { name: 'Plan : Bât. 1 (D), 1er étage' });
	await dessin.scrollIntoViewIfNeeded();
	const tout = plan(page).getByRole('button', { name: 'Tout voir' });
	await expect(tout).toBeEnabled();
	await expect(dessin.getByRole('button', { name: 'Logement 11 (lot 811)' })).toBeInViewport();
	await tout.click();
	await expect(dessin).toHaveAttribute('viewBox', '-1 -1 152 12');
});

test('un parking se montre sur la portion entière de son bâtiment', async ({ page }) => {
	const SOUS_SOL: NiveauATracer = {
		...ETAGE,
		id: 3,
		batiment_id: null,
		batiment: 'Commun',
		libelle: 'SS 2',
		lots: [11],
		cadre: [-1, -1, 152, 32],
		portions: [{ batiment_id: 4, batiment: 'Bât. 4 (A)', cadre: [-1, -1, 60, 32], lots: [11] }],
	};
	await ouvrir(
		page,
		{ ...RESIDENT, statut: 'copropriétaire_résident' },
		{ '/api/plan/mes-niveaux': [SOUS_SOL] },
	);
	await expect(plan(page)).toContainText('Bât. 4 (A) · SS 2');
	await expect(plan(page).getByRole('group', { name: 'Plan : Bât. 4 (A), SS 2' })).toHaveAttribute(
		'viewBox',
		'-1 -1 60 32',
	);
});
