/**
 *  **Qui a la main sur un dossier se lit au pied de sa gouttière** (maquette B, choisie
 *  parmi trois le 25/12/2026), au Fil comme dans Dossiers.
 *
 *  Le mot est SERVI (`a_la_main`), comme le nom des prestataires
 *  (`prestataires_en_main`) qui prend la place du badge d'état sur la dernière ligne.
 *
 *  Ce que rien d'autre ne verrait :
 *    • l'état dit deux fois, ou plus du tout ;
 *    • une bande qui ne toucherait pas le bas de la carte, ou un mot qui en sortirait ;
 *    • une liste de noms plus large que le téléphone ;
 *    • une date restée en grand.
 */
import type { Locator, Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { AFFAIRE } from './affaire-close-donnees';
import { attendreSansDefilementHorizontal } from './defilement';
import { ouvrirFilSimule } from './fil-simule';
import { etagesEnOrdre } from './gouttiere';

const NOMS = 'Plomberie Témoin, Sécurité incendie Témoin, Ascenseurs Témoin, Espaces verts Témoin';
const BASE = { ...AFFAIRE, close: false, synthese_validee: false, nombre_suites: 4 };
const CHEZ_EUX = {
	statut: 'chez_prestataire',
	statut_libelle: 'Chez le prestataire',
	a_la_main: 'Prestataire',
	prestataires_en_main: NOMS,
};
const DOSSIERS = [
	{ ...BASE, ...CHEZ_EUX, id: 42, numero: 'TK-142', titre: 'Fuite au plafond' },
	{
		...BASE,
		id: 43,
		numero: 'TK-143',
		titre: 'Ampoule du hall',
		statut: 'en_cours',
		statut_libelle: 'Chez le syndic',
		a_la_main: 'Syndic',
		prestataires_en_main: '',
	},
	{
		...BASE,
		id: 44,
		numero: 'TK-144',
		titre: 'Ravalement voté',
		categorie: 'actualite',
		natures: ['actualite'],
		statut: 'publie',
		a_la_main: '',
		prestataires_en_main: '',
	},
	{ ...BASE, ...CHEZ_EUX, id: 45, numero: 'TK-145', titre: 'Doublon absorbé', fusionnee: true },
];
const FLUX = {
	items: [
		{
			id: 'tk_50',
			type: 'ticket_ouvert',
			date: '2026-10-21T08:00:00Z',
			titre: 'Vérification incendie',
			detail: 'Mise à jour',
			badges: [],
			icon: '🛠️',
			meta: {
				ticket_id: 50,
				perimetre_codes: [],
				affaire: {
					...CHEZ_EUX,
					numero: 'TK-150',
					categorie: 'entretien',
					natures: ['calendrier'],
					close: false,
					debut: '2026-10-24T08:00:00Z',
					fin: null,
					echeance: { etat: 'a_venir', jours: 3, libelle: 'J-3', plusieurs_jours: false },
					nombre_suites: 12,
				},
			},
		},
	],
	sante: {},
};

/** La page Dossiers sur ces quatre dossiers, au jour des données (sinon archivés). */
async function ouvrirDossiers(page: Page): Promise<void> {
	await page.clock.setFixedTime(new Date('2026-10-21T12:00:00+02:00'));
	await simulerApi(page, (chemin) => (chemin === '/api/tickets' ? DOSSIERS : undefined));
	await page.goto('/tickets');
	await attendreHydratation(page);
}

const carteDe = (page: Page, titre: string): Locator =>
	page.locator('.carte-liste', { hasText: titre });

/** Ce qui dépasse ou ne touche pas, en clair ; passée à `expect.poll`. `bande` : au bureau,
 *  le mot est une bande collée au coin bas gauche de la carte. */
const defauts = (carte: Locator, bande: boolean) =>
	carte.evaluate((c, bande) => {
		const badge = c.querySelector('.main-gouttiere .badge')!;
		const boite = (e: Element) => e.getBoundingClientRect();
		const [k, g, m] = [c, c.querySelector('.gouttiere')!, badge].map(boite);
		const noms = boite(c.querySelector('.badge-prestataires')!);
		return Object.entries({
			'le mot sort de sa bande': badge.scrollWidth > badge.clientWidth,
			'la bande sort de la gouttière': m.right > g.right + 1,
			'les noms sortent de la carte': noms.right > k.right,
			'la bande ne touche pas le bas de la carte': bande && Math.abs(k.bottom - m.bottom) > 2,
			'la bande ne touche pas le bord': bande && Math.abs(g.left - m.left) > 2,
		})
			.filter(([, faute]) => faute)
			.map(([nom]) => nom);
	}, bande);

test('Dossiers : le mot au pied, les noms à la place de l’état @mise-en-page', async ({
	page,
}, info) => {
	await ouvrirDossiers(page);
	const carte = carteDe(page, 'Fuite au plafond');
	const main = carte.locator('.main-gouttiere');
	await expect(main.locator('.badge')).toHaveText('Prestataire');
	await expect(main).toHaveAttribute('title', 'Chez le prestataire');
	await expect(carte.locator('.ec-tags')).toContainText(NOMS);
	await expect(carte.locator('.ec-tags')).not.toContainText('Chez le prestataire');

	//  Chez le syndic : le mot, et plus d'état ni de nom sur la ligne.
	const syndic = carteDe(page, 'Ampoule du hall');
	await expect(syndic.locator('.main-gouttiere .badge')).toHaveText('Syndic');
	await expect(syndic.locator('.ec-tags')).not.toContainText('syndic');
	await expect(syndic.locator('.badge-prestataires')).toHaveCount(0);

	//  Quatre noms sur un téléphone : ils se replient dans leur badge.
	await expect.poll(() => defauts(carte, !info.project.use.isMobile)).toEqual([]);
	await attendreSansDefilementHorizontal(page);
});

test('une actualité sans suivi n’est chez personne, un dossier absorbé dit « Fusionné »', async ({
	page,
}) => {
	await ouvrirDossiers(page);
	//  Cas zéro : la carte est rendue, avec sa gouttière.
	await expect(carteDe(page, 'Ravalement voté').locator('.gouttiere')).toBeVisible();
	await expect(carteDe(page, 'Ravalement voté').locator('.main-gouttiere')).toHaveCount(0);

	const absorbe = carteDe(page, 'Doublon absorbé');
	await expect(absorbe.locator('.main-gouttiere .badge')).toHaveText('🔀 Fusionné');
	//  L'état et les noms reçus sont ceux de sa principale.
	await expect(absorbe.locator('.main-gouttiere')).not.toHaveAttribute('title');
	await expect(absorbe.locator('.badge-prestataires')).toHaveCount(0);
});

test('Fil : en dernier, sous l’échéance et les suites @mise-en-page', async ({ page }, info) => {
	await ouvrirFilSimule(page, FLUX, 1);
	const carte = page.locator('.flux-groupes .carte-liste', { hasText: 'Vérification incendie' });
	await expect(carte.locator('.main-gouttiere .badge')).toHaveText('Prestataire');
	await expect(carte.locator('.ec-tags')).toContainText(NOMS);
	await expect.poll(() => defauts(carte, !info.project.use.isMobile)).toEqual([]);
	if (!info.project.use.isMobile) {
		await expect
			.poll(() =>
				etagesEnOrdre(carte.locator('.gouttiere'), [
					'.g-nature',
					'.echeance',
					'.suites',
					'.main-gouttiere',
				]),
			)
			.toBe(true);
	}
	await attendreSansDefilementHorizontal(page);
});

test('la date se lit en taille de texte, sur deux lignes au bureau', async ({ page }, info) => {
	await ouvrirDossiers(page);
	const g = carteDe(page, 'Ampoule du hall').locator('.gouttiere');
	const mobile = !!info.project.use.isMobile;
	//  Au téléphone la ligne a son propre corps, un cran dessous : elle n'a jamais eu
	//  de jour en grand.
	await expect(g.locator('.g-jour')).toHaveCSS('font-size', mobile ? '11.2px' : '14.4px');
	await expect(g.locator('.g-annee')).toHaveCSS('font-size', mobile ? '11.2px' : '14.4px');
	await expect.poll(() => etagesEnOrdre(g, ['.g-jour', '.g-annee', '.g-nature'])).toBe(true);
});
