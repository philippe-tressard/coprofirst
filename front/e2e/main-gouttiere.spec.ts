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

//  Le jour des données : passé le délai d'archivage, les cartes quitteraient la liste.
test.beforeEach(async ({ page }) => {
	await page.clock.setFixedTime(new Date('2026-10-21T12:00:00+02:00'));
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets') return DOSSIERS;
		if (chemin === '/api/flux') return FLUX;
	});
});

const carteDe = (page: Page, titre: string): Locator =>
	page.locator('.carte-liste', { hasText: titre });

/** Les écarts entre la bande et la carte (px) : à gauche, en bas, et le texte qui dépasse. */
const ecarts = (carte: Locator) =>
	carte.evaluate((c) => {
		const b = c.querySelector('.main-gouttiere .badge')!;
		const [k, g, m] = [c, c.querySelector('.gouttiere')!, b].map((e) => e.getBoundingClientRect());
		return {
			bas: Math.abs(k.bottom - m.bottom),
			gauche: Math.abs(g.left - m.left),
			droite: m.right - g.right,
			texte: b.scrollWidth - b.clientWidth,
		};
	});

test('Dossiers : le mot au pied, les noms à la place de l’état @mise-en-page', async ({
	page,
}, info) => {
	await page.goto('/tickets');
	await attendreHydratation(page);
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

	const m = await ecarts(carte);
	expect(m.texte, 'le mot sort de sa bande').toBeLessThanOrEqual(0);
	expect(m.droite, 'la bande sort de la gouttière').toBeLessThanOrEqual(1);
	if (!info.project.use.isMobile) {
		expect(m.bas, 'la bande ne touche pas le bas de la carte').toBeLessThanOrEqual(2);
		expect(m.gauche, 'la bande ne touche pas le bord').toBeLessThanOrEqual(2);
	}
	//  Quatre noms sur un téléphone : ils se replient dans leur badge.
	const [k, n] = [
		(await carte.boundingBox())!,
		(await carte.locator('.badge-prestataires').boundingBox())!,
	];
	expect(n.x + n.width).toBeLessThanOrEqual(k.x + k.width);
	await attendreSansDefilementHorizontal(page);
});

test('une actualité sans suivi n’est chez personne, un dossier absorbé dit « Fusionné »', async ({
	page,
}) => {
	await page.goto('/tickets');
	await attendreHydratation(page);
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
	await page.goto('/tableau-de-bord');
	const carte = page.locator('.flux-groupes .carte-liste', { hasText: 'Vérification incendie' });
	await expect(carte.locator('.main-gouttiere .badge')).toHaveText('Prestataire');
	await expect(carte.locator('.ec-tags')).toContainText(NOMS);
	const m = await ecarts(carte);
	expect(m.texte).toBeLessThanOrEqual(0);
	expect(m.droite).toBeLessThanOrEqual(1);
	if (!info.project.use.isMobile) {
		expect(m.bas).toBeLessThanOrEqual(2);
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
	await page.goto('/tickets');
	const g = carteDe(page, 'Ampoule du hall').locator('.gouttiere');
	//  Au téléphone la ligne a son propre corps, un cran dessous : elle n'a jamais eu
	//  de jour en grand.
	const cran = info.project.use.isMobile ? '--fs-sm' : '--fs-base';
	const m = await g.evaluate((el, cran) => {
		const jour = el.querySelector('.g-jour')!;
		const annee = el.querySelector('.g-annee')!;
		const temoin = document.createElement('span');
		temoin.style.fontSize = `var(${cran})`;
		document.body.append(temoin);
		const base = getComputedStyle(temoin).fontSize;
		temoin.remove();
		return {
			base,
			tailles: [jour, annee].map((e) => getComputedStyle(e).fontSize),
			dessous: annee.getBoundingClientRect().top >= jour.getBoundingClientRect().bottom - 1,
		};
	}, cran);
	expect(m.tailles).toEqual([m.base, m.base]);
	expect(m.dessous).toBe(!info.project.use.isMobile);
});
