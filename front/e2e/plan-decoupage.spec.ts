/*
 *  **Le découpage d'un étage par les tantièmes (#3932)**, dans l'éditeur des niveaux.
 *
 *  Le calcul est dans l'API (`test_plan_decoupage.py`, `test_plan_proposition.py`) ; ce que le
 *  test tient ici :
 *    1. la proposition est un APERÇU : ce qu'elle remplace est dit, et abandonner rend le dessin ;
 *    2. on range les lots au bouton comme au clavier, et l'ordre demandé part à l'API ;
 *    3. gardée, elle se reprend d'un « Annuler », et ne part qu'à l'enregistrement ;
 *    4. un étage sans tantièmes le dit ; un refus laisse l'ordre à l'écran ;
 *    5. au téléphone, rien n'est offert.
 */
import type { Page } from '@playwright/test';
import type { DecoupagePropose, LotDuDecoupage, NiveauSaisi } from '../src/lib/api';
import { expect, test } from './aides';
import { attendreLisible, forcerTheme } from './contraste-ecran';
import { enregistrer, envoye, ouvrirLEditeur, ouvrirLesLots, toile } from './plan-editeur-aides';
import { rect } from './plan-formes';

type Rangees = [number[][], number[][]];
type Demande = Pick<NiveauSaisi, 'contours' | 'zones'> & { rangees: Rangees | null };

const ECARTS: Record<number, number> = { 11: 0, 12: -4, 13: 22 };

/** Ce que l'API rendrait : chaque rangée partagée en parts égales, de part et d'autre du couloir. */
function decouper(demande: Demande, reste: Partial<DecoupagePropose> = {}): DecoupagePropose {
	const rangees = demande.rangees ?? [[[11], [12]], [[13]]];
	const lots = rangees.flat(2);
	const servis = rangees.map((r) =>
		r.map((lot_ids): LotDuDecoupage => ({
			lot_ids,
			nom: '',
			surface: 120 / r.length,
			ecart: ECARTS[lot_ids[0]],
			a_verifier: ECARTS[lot_ids[0]] > 15,
			reserve: null,
		})),
	) as DecoupagePropose['rangees'];
	return {
		horizontal: true,
		couloir: true,
		tantiemes: true,
		tient: true,
		rangees: servis,
		zones: rangees.flatMap((r, cote) =>
			r.map((lot_ids, i) => ({
				id: null,
				nature: 'lot' as const,
				nom: '',
				points: rect((i * 24) / r.length, cote ? 7 : 0, 24 / r.length, 5),
				portes: [],
				colonne: null,
				circulation_perimetre_id: null,
				lot_ids,
			})),
		),
		remplacees: demande.zones.flatMap((z, i) =>
			z.nature === 'lot' && z.lot_ids.some((l) => lots.includes(l)) ? [i] : [],
		),
		surface_libre: 0,
		...reste,
	};
}

/** Ouvre l'éditeur et demande un découpage ; rend les demandes reçues par l'API. */
async function demander(page: Page, reste: Partial<DecoupagePropose> = {}): Promise<Demande[]> {
	const recues: Demande[] = [];
	await ouvrirLEditeur(page);
	await page.route('**/api/plan/niveaux/1/decoupage', (route) => {
		const demande = route.request().postDataJSON() as Demande;
		recues.push(demande);
		return route.fulfill({ json: decouper(demande, reste) });
	});
	await page.getByRole('button', { name: 'Découper par les tantièmes' }).click();
	await expect(garder(page)).toBeEnabled();
	return recues;
}

const panneau = (page: Page) => page.getByRole('region', { name: 'Découper par les tantièmes' });
const garder = (page: Page) => panneau(page).getByRole('button', { name: /ce découpage$/ });
const rangee = (page: Page, nom: RegExp) =>
	panneau(page).getByRole('group', { name: nom }).getByRole('listitem');
const lotsDessines = (page: Page) => toile(page).getByText(/^1[123]$/);

test.describe('le découpage, au bureau', () => {
	test.skip(({ isMobile }) => isMobile, 'le plan se dessine à la souris');

	test('la proposition est un aperçu : ce qu’elle remplace est dit, abandonner rend le dessin', async ({
		page,
	}) => {
		const recues = await demander(page);
		expect(recues[0].rangees).toBeNull();
		expect(recues[0].zones).toHaveLength(3);

		await expect(rangee(page, /haut/)).toHaveCount(2);
		await expect(rangee(page, /bas/)).toHaveCount(1);
		await expect(rangee(page, /bas/)).toContainText(/\+22\s%/);
		await expect(panneau(page)).toContainText('2 zones de lot déjà dessinées seront remplacées');
		await expect(garder(page)).toHaveText('Remplacer par ce découpage');
		await expect(enregistrer(page)).toBeDisabled();
		await expect(page.getByRole('group', { name: 'Zones du niveau' })).toBeHidden();

		//  Une touche de l'éditeur n'atteint pas le dessin pendant l'aperçu.
		await page.keyboard.press('Delete');
		await page.keyboard.press('Escape');
		await expect(panneau(page)).toBeHidden();
		await expect(page.getByRole('button', { name: 'Découper par les tantièmes' })).toBeFocused();
		await expect(
			page.getByRole('group', { name: 'Zones du niveau' }).getByRole('button'),
		).toHaveCount(4);
		await expect(enregistrer(page)).toBeDisabled();
	});

	test('on range les lots, et l’ordre demandé part à l’API', async ({ page }) => {
		const recues = await demander(page);
		const descendre = panneau(page).getByRole('button', { name: 'Descendre Logement (lot 811)' });
		await descendre.focus();
		await page.keyboard.press('Enter');
		await expect(rangee(page, /haut/).first()).toContainText('lot 812');
		await expect.poll(() => recues.at(-1)?.rangees).toEqual([[[12], [11]], [[13]]]);
		//  Le lot est au bout : son bouton s'éteint, et le focus reste sur sa ligne.
		await expect(
			panneau(page).getByRole('button', { name: 'Monter Logement (lot 811)' }),
		).toBeFocused();

		await panneau(page)
			.getByRole('button', { name: 'Changer Logement (lot 813) de rangée' })
			.click();
		await expect.poll(() => recues.at(-1)?.rangees).toEqual([[[13], [12], [11]], []]);
		await expect(panneau(page)).toContainText('Aucun lot de ce côté.');

		await panneau(page).getByRole('button', { name: 'Ne pas placer Logement (lot 812)' }).click();
		await expect.poll(() => recues.at(-1)?.rangees).toEqual([[[13], [11]], []]);
		await expect(panneau(page)).toContainText('1 zone de lot déjà dessinée sera remplacée');
		await panneau(page)
			.getByLabel('Ajouter un lot au découpage')
			.selectOption({ label: 'Logement (lot 812) (déjà dessiné)' });
		await expect.poll(() => recues.at(-1)?.rangees).toEqual([[[13], [11]], [[12]]]);
	});

	test('gardé, il se reprend d’un geste, et ne part qu’à l’enregistrement', async ({ page }) => {
		await demander(page);
		const ecrits: string[] = [];
		page.on('request', (r) => {
			if (r.method() === 'PUT') ecrits.push(r.url());
		});
		await garder(page).click();
		await expect(panneau(page)).toBeHidden();
		await expect(page.getByText('Changements non enregistrés')).toBeVisible();
		const lignes = page.getByRole('group', { name: 'Zones du niveau' }).getByRole('button');
		await expect(lignes).toHaveCount(5);
		await page.getByRole('button', { name: 'Annuler le dernier geste' }).click();
		await expect(lignes).toHaveCount(4);
		await page.getByRole('button', { name: 'Rétablir' }).click();
		await expect(lignes).toHaveCount(5);
		expect(ecrits).toEqual([]);

		const corps = await envoye(page);
		expect(corps.zones.map((z) => z.lot_ids)).toEqual([[], [11], [12], [13]]);
		expect(corps.zones[3].points).toEqual(rect(0, 7, 24, 5));
	});

	test('un étage sans tantièmes le dit, sans écart ; sans couloir aussi', async ({ page }) => {
		await demander(page, { tantiemes: false, couloir: false });
		await expect(panneau(page)).toContainText('Aucune clé de charges ne couvre ces lots');
		await expect(panneau(page)).toContainText('Aucun couloir n’est dessiné');
	});

	for (const theme of ['clair', 'sombre'] as const)
		test(`@${theme} — pendant le calcul, la mesure d’avant se dit et se lit`, async ({ page }) => {
			await demander(page);
			await page.route('**/api/plan/niveaux/1/decoupage', () => {});
			await panneau(page).getByRole('button', { name: 'Descendre Logement (lot 811)' }).click();
			await expect(panneau(page)).toHaveAttribute('aria-busy', 'true');
			await expect(garder(page)).toBeDisabled();
			const mesure = page.locator('.perimee').last();
			await expect(mesure).toHaveText(/m².*\+22\s%/);
			await expect(mesure).toHaveCSS('font-style', 'italic');
			await mesure.evaluate((e) => e.setAttribute('data-temoin', ''));
			await forcerTheme(page, theme);
			await attendreLisible(page, '[data-temoin]');
		});

	test('refermé avant la réponse, le panneau ne repose pas son aperçu', async ({ page }) => {
		await demander(page);
		await expect(lotsDessines(page)).toHaveCount(3);
		let repondre = () => {};
		const attente = new Promise<void>((r) => (repondre = r));
		await page.route('**/api/plan/niveaux/1/decoupage', async (route) => {
			await attente;
			await route.fulfill({ json: decouper(route.request().postDataJSON() as Demande) });
		});
		//  Le lot 813 n'est pas dessiné : seul un aperçu le montrerait.
		await panneau(page).getByRole('button', { name: 'Descendre Logement (lot 811)' }).click();
		await page.keyboard.press('Escape');
		await expect(panneau(page)).toBeHidden();
		await expect(lotsDessines(page)).toHaveCount(2);
		const recue = page.waitForResponse('**/api/plan/niveaux/1/decoupage');
		repondre();
		await (await recue).finished();
		await page.evaluate(() => new Promise((r) => setTimeout(r, 100)));
		await expect(lotsDessines(page)).toHaveCount(2);
	});

	test('quand la place manque, l’ordre essayé se montre et se corrige', async ({ page }) => {
		await ouvrirLEditeur(page);
		await page.route('**/api/plan/niveaux/1/decoupage', (route) =>
			route.fulfill({
				json: decouper(route.request().postDataJSON() as Demande, {
					tient: false,
					zones: [],
					remplacees: [],
				}),
			}),
		);
		await page.getByRole('button', { name: 'Découper par les tantièmes' }).click();
		await expect(panneau(page)).toContainText('La place manque pour ces lots');
		await expect(rangee(page, /haut/)).toHaveCount(2);
		await expect(rangee(page, /haut/).first()).not.toContainText('m²');
		await expect(garder(page)).toBeDisabled();
	});

	test('un refus de l’API laisse l’ordre à l’écran et le dessin intact', async ({ page }) => {
		await demander(page);
		await expect(lotsDessines(page)).toHaveCount(3);
		await page.route('**/api/plan/niveaux/1/decoupage', (route) =>
			route.fulfill({ status: 400, json: { detail: 'La place manque pour ces lots.' } }),
		);
		await panneau(page)
			.getByRole('button', { name: 'Changer Logement (lot 813) de rangée' })
			.click();
		await expect(panneau(page)).toContainText('La place manque pour ces lots.');
		await expect(rangee(page, /haut/)).toHaveCount(3);
		await expect(garder(page)).toBeDisabled();
		await expect(lotsDessines(page)).toHaveCount(2);
	});
});

test('au téléphone, le découpage n’est pas offert', async ({ page }, info) => {
	test.skip(!info.project.use.isMobile, 'au bureau, il est offert');
	await ouvrirLesLots(page);
	await expect(page.getByText(/se dessine sur un ordinateur/)).toBeVisible();
	await expect(page.getByRole('button', { name: 'Découper par les tantièmes' })).toBeHidden();
});
