/*
 *  **La fiche d'une personne montre où sont ses lots** (#4005) : sous le tableau de « Lots et
 *  liens », un plan par niveau dessiné où elle en a un.
 *
 *  Ce que le test tient :
 *    1. deux lots du même étage sont en or sur UN dessin, l'étage écrit au-dessus ; le plan
 *       s'ouvre sur le bâtiment entier, et un long sous-sol commun sur la portion du
 *       bâtiment au droit du lot (#4019) ; seuls les niveaux de ses lots se lisent ;
 *    2. un lot que personne n'a dessiné est nommé, et mène à la coupe ;
 *    3. toucher un voisin propose sa fiche, et le plan ne revient pas en arrière ;
 *    4. un plan illisible le dit, et le tableau des lots reste ;
 *    5. la fiche d'une personne sans compte les montre aussi ;
 *    6. rien ne déborde au téléphone (`@mise-en-page`).
 */
import type { Page } from '@playwright/test';
import type { FichePersonne, NiveauPlan, NiveauResume } from '../src/lib/api';
import { attendreHydratation, expect, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { FICHE_PERSONNE, FICHE_SANS_COMPTE, simulerFiches } from './fiches-conseil-donnees';
import { ETAGE_1, ETAGE_2, lot, SOUS_SOL, zone } from './plan-donnees';
import { rect } from './plan-formes';

type LotFiche = FichePersonne['lots'][number];
const lotFiche = (id: number, nom: string): LotFiche => ({
	...FICHE_PERSONNE.lots[0],
	id,
	numero: `${800 + id}`,
	nom_du_lot: nom,
});

/** Un sous-sol de 150 m : la place 31 y est toute petite. */
const LONG_SOUS_SOL: NiveauPlan = {
	...SOUS_SOL,
	lots: [31, 32],
	cadre: [-1, -1, 152, 12],
	contours: [rect(0, 0, 150, 10)],
	//  Un mètre entre les deux : sur la portion, chacun a sa pastille.
	signes: [
		{ nature: 'bac_sable', point: [110, 7], angle: 0, libelle: 'Bac à sable', texte: '' },
		{ nature: 'extincteur', point: [111, 7], angle: 0, libelle: 'Extincteur', texte: '' },
	],
	portions: [
		{ batiment_id: 2, batiment: 'Bât. 2 (C)', cadre: [40, -1, 27, 12], lots: [33] },
		{ batiment_id: 3, batiment: 'Bât. 3 (B)', cadre: [95, -1, 27, 12], lots: [31, 32] },
	],
	zones: [
		zone(31, rect(100, 0, 2.5, 5), { teinte: 'parking', lots: [lot(31, '31')] }),
		zone(32, rect(102.5, 0, 2.5, 5), { teinte: 'parking', lots: [lot(32, '32')] }),
	],
};
const NIVEAUX: NiveauPlan[] = [ETAGE_1, ETAGE_2, LONG_SOUS_SOL];
const RESUMES: NiveauResume[] = NIVEAUX.map(
	({ id, batiment_id, batiment, etage, libelle, lots }) => ({
		id,
		batiment_id,
		batiment,
		etage,
		libelle,
		lots,
	}),
);

const LOTS = [
	lotFiche(11, 'Logement 11 (lot\u00a0811)'),
	lotFiche(12, 'Logement 12 (lot\u00a0812)'),
	lotFiche(31, 'Parking 31 (lot\u00a0831)'),
	lotFiche(40, 'Cave (lot\u00a0840)'),
];

/** La fiche demandée, et les niveaux que l'écran a lus. */
async function ouvrir(page: Page, adresse = 'personne=7'): Promise<string[]> {
	const lus: string[] = [];
	await simulerFiches(page);
	await page.route('**/api/admin/fiches/personnes/7', (r) =>
		r.fulfill({ json: { ...FICHE_PERSONNE, lots: LOTS } }),
	);
	await page.route('**/api/admin/fiches/sans-compte/bail-3', (r) =>
		r.fulfill({ json: { ...FICHE_SANS_COMPTE, lots: [LOTS[0]] } }),
	);
	await page.route('**/api/plan/niveaux', (r) => r.fulfill({ json: RESUMES }));
	await page.route('**/api/plan/niveaux/*', (r) => {
		const id = new URL(r.request().url()).pathname.split('/').at(-1)!;
		lus.push(id);
		return r.fulfill({ json: NIVEAUX.find((n) => String(n.id) === id) });
	});
	await page.goto(`/espace-cs/fiches?${adresse}`);
	await attendreHydratation(page);
	return lus;
}

const section = (page: Page) => page.getByRole('region', { name: /Lots et liens/ });
const dessin = (page: Page, nom: string) => section(page).getByRole('group', { name: nom });

test('chaque lot se voit sur le plan de son niveau @mise-en-page', async ({ page }) => {
	const lus = await ouvrir(page);

	const etage = section(page).getByRole('region', {
		name: 'Logement 11 (lot 811), Logement 12 (lot 812)',
	});
	await expect(etage).toContainText('Bât. 1 (D) · 1er étage');
	await expect(etage.locator('.zone.allume')).toHaveCount(2);

	const place = section(page).getByRole('region', { name: 'Parking 31 (lot 831)' });
	await expect(place).toContainText('Bât. 3 (B) · SS 2');
	await expect(place.locator('.zone.allume')).toHaveCount(1);
	//  Le bâtiment entier sert de repère : jamais un gros plan sur le lot, ni tout le sous-sol.
	const sousSol = dessin(page, 'Plan : Bât. 3 (B), SS 2');
	await expect(sousSol).toHaveAttribute('viewBox', '95 -1 27 12');
	//  Deux signes voisins se voient tous les deux (#4019).
	const [bac, extincteur] = await Promise.all(
		['bac_sable', 'extincteur'].map((n) =>
			sousSol.locator(`[data-signe=${n}] circle`).boundingBox(),
		),
	);
	expect(extincteur!.x - bac!.x).toBeGreaterThanOrEqual(bac!.width * 0.95);
	await expect(dessin(page, 'Plan : Bât. 1 (D), 1er étage')).toHaveAttribute(
		'viewBox',
		'-2 -2 28 16',
	);

	//  Le deuxième étage n'est pas à elle : il ne se lit ni ne se montre.
	expect([...lus].sort()).toEqual(['1', '3']);

	const cave = section(page).getByText('Pas encore dessiné sur le plan');
	await expect(cave.getByRole('link', { name: 'Cave (lot 840) dans la coupe' })).toHaveAttribute(
		'href',
		'/espace-cs/plan-lots?lot=40',
	);
	await expect(cave.getByRole('link')).toHaveCount(1);

	//  Le plan est sous le tableau, jamais à côté.
	const table = (await section(page).getByRole('table').boundingBox())!;
	const cadre = (await dessin(page, 'Plan : Bât. 1 (D), 1er étage').boundingBox())!;
	expect(cadre.y).toBeGreaterThan(table.y + table.height);
	await attendreSansDefilementHorizontal(page);
});

test('toucher un voisin propose sa fiche', async ({ page }) => {
	await ouvrir(page);
	const place = section(page).getByRole('region', { name: 'Parking 31 (lot 831)' });
	await place.getByRole('button', { name: 'Logement (lot 832)' }).click();
	await expect(place.getByRole('link', { name: 'Fiche : Logement (lot 832)' })).toHaveAttribute(
		'href',
		'/espace-cs/fiches?lot=32',
	);
	await expect(dessin(page, 'Plan : Bât. 3 (B), SS 2')).toHaveAttribute('viewBox', '95 -1 27 12');
});

test('un plan illisible le dit, et le tableau des lots reste', async ({ page }) => {
	await ouvrir(page);
	await page.route('**/api/plan/niveaux', (r) =>
		r.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"Panne"}' }),
	);
	await page.reload();
	await attendreHydratation(page);
	await expect(section(page).getByText('Impossible d’afficher le plan des lots')).toBeVisible();
	await expect(
		section(page).getByRole('link', { name: 'Cave (lot 840)', exact: true }),
	).toBeVisible();
});

test('la fiche d’une personne sans compte montre aussi le plan', async ({ page }) => {
	await ouvrir(page, 'sans-compte=bail-3');
	await expect(
		section(page).getByRole('region', { name: 'Logement 11 (lot 811)' }).locator('.zone.allume'),
	).toHaveCount(1);
});
