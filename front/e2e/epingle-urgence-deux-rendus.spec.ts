/*
 *  **Un dossier épinglé et urgent se lit pareil à l'accueil et dans Dossiers**
 *  (18/12/2026, arbitrage n° 93).
 *
 *  Signalé à l'écran : le même dossier portait le liseré rouge dans la liste
 *  Dossiers et pas au bandeau « Épinglé » de l'accueil, alors que sa pastille
 *  « ⚡ Urgent » s'y lisait — l'accueil colorait le bord selon le REGISTRE (le
 *  bandeau où la carte se range), la liste selon l'urgence de l'affaire. Et seule
 *  la carte d'une actualité portait l'épingle flottante 📌, en plus de sa pastille
 *  « 📌 Épinglé » : un dossier épinglé ne l'avait pas.
 *
 *  Désormais : le liseré dit `urgente` (servi), sur les deux écrans ; l'épinglé se
 *  dit une fois, par la pastille, sur toutes les cartes.
 *
 *  **Puis les épinglés se regroupent en tête de Dossiers, sous le bandeau de
 *  l'accueil** (18/12/2026, arbitrage n° 94, #3713) : « on ne comprend pas que ces
 *  2 affaires sont épinglées » — la pastille seule ne suffisait pas à la liste.
 */
import type { Page } from '@playwright/test';
import { expect, simulerApi, test } from './aides';

const LIGNE = {
	numero: 'TK-543477',
	categorie: 'panne',
	statut: 'en_cours',
	statut_libelle: 'Chez le syndic',
	priorite: 'haute',
	//  ⚡ servie par l'API (`urgente`, #2508) : le liseré la lit, l'écran ne la recalcule pas.
	urgente: true,
	debut: null,
	perimetre_cible: ['résidence'],
	public_cible: null,
	reserve_perimetre: false,
	confidentiel: false,
	epingle: true,
	assiste_ia: false,
};
const DOSSIER = {
	...LIGNE,
	id: 7,
	titre: 'Badges à vérifier',
	description: 'Vérifiez vos badges',
	auteur_id: 2,
	auteur_nom: 'Reine DURAND',
	nom_proprietaire: 'Reine DURAND',
	cree_le: '2026-12-17T10:00:00',
	mis_a_jour_le: '2026-12-17T17:00:00',
	photos_urls: [],
	fichiers_urls: [],
};
const ACTUALITE = {
	...DOSSIER,
	id: 8,
	numero: 'TK-955537',
	titre: 'Portillon : fermeture incomplète',
	categorie: 'actualite',
	statut: 'publie',
	statut_libelle: 'Publié',
	priorite: 'normale',
	urgente: false,
	cree_le: '2026-12-08T10:00:00',
	mis_a_jour_le: '2026-12-08T10:00:00',
};
//  Un dossier NON épinglé, servi en tête : le regroupement ne se fie pas à l'ordre reçu.
const AUTRE = {
	...DOSSIER,
	id: 9,
	numero: 'TK-100200',
	titre: 'Ampoule du hall',
	priorite: 'normale',
	urgente: false,
	epingle: false,
};
const FLUX = {
	items: [
		{
			id: 'tk_com_7',
			//  Une suite l'a suivi : l'urgence ne le range plus en « Urgences ».
			type: 'ticket_commentaire',
			date: '2026-12-17T17:00:00',
			titre: DOSSIER.titre,
			detail: 'Pris en charge',
			badges: ['#TK-543477'],
			icon: '🔧',
			meta: { ticket_id: 7, auteur: DOSSIER.nom_proprietaire, affaire: LIGNE },
			//  Le registre est SERVI (`FluxItem.registre`, #3169) : ici le bandeau Épinglé.
			registre: 'epingle',
		},
	],
	sante: {},
};

const simuler = (page: Page, tickets: object[] = [DOSSIER, ACTUALITE], flux: object = FLUX) =>
	simulerApi(page, (chemin) => {
		if (chemin === '/api/flux') return flux;
		if (chemin === '/api/tickets') return tickets;
		if (chemin === '/api/tickets/7') return DOSSIER;
	});

/** Le bandeau « 📌 Épinglé » — le même composant à l'accueil et dans Dossiers. */
const bandeau = (page: Page) => page.getByRole('region', { name: 'Épinglé' });

const carteDe = (page: Page, titre: string) =>
	page.locator('.carte-liste', { hasText: titre }).first();

test('le liseré rouge du dossier urgent : à l’accueil comme dans Dossiers', async ({ page }) => {
	await simuler(page);

	await page.goto('/tickets');
	const liste = carteDe(page, DOSSIER.titre);
	//  Cas zéro : la carte de référence est rendue, et porte l'urgence comparée.
	await expect(liste).toContainText('⚡ Urgent');
	await expect(liste).toHaveClass(/\burgent\b/);

	await page.goto('/tableau-de-bord');
	const accueil = bandeau(page).locator('.carte-liste', { hasText: DOSSIER.titre });
	await expect(accueil).toContainText('⚡ Urgent');
	await expect(accueil).toHaveClass(/\burgent\b/);
});

/** L'épaisseur du liseré gauche, telle que le navigateur la rend. */
const lisere = (carte: ReturnType<Page['locator']>) =>
	carte.evaluate((el) => parseFloat(getComputedStyle(el).borderLeftWidth));

//  Arbitrage n° 128 (29/12/2026) : le rouge seul ne suffisait pas à attirer l'œil. On
//  juge le RAPPORT entre deux cartes rendues, jamais une valeur en pixels.
test('le liseré d’un urgent est deux fois plus épais que celui des autres cartes', async ({
	page,
}) => {
	await simuler(page, [DOSSIER, { ...ACTUALITE, urgente: true }, AUTRE], {
		...FLUX,
		items: [
			...FLUX.items,
			{
				...FLUX.items[0],
				id: 'tk_com_9',
				titre: AUTRE.titre,
				meta: {
					ticket_id: 9,
					auteur: AUTRE.nom_proprietaire,
					affaire: { ...LIGNE, numero: AUTRE.numero, urgente: false, epingle: false },
				},
			},
		],
	});

	const comparer = async (urgents: string[]) => {
		const ordinaire = carteDe(page, AUTRE.titre);
		await expect(ordinaire).not.toHaveClass(/\burgent\b/);
		const reference = await lisere(ordinaire);
		//  Cas zéro : un liseré nul des deux côtés passerait le rapport sans rien dire.
		expect(reference).toBeGreaterThan(0);
		for (const titre of urgents) {
			const carte = carteDe(page, titre);
			await expect(carte).toHaveClass(/\burgent\b/);
			expect(await lisere(carte), titre).toBe(2 * reference);
		}
	};

	await page.goto('/tickets');
	await comparer([DOSSIER.titre, ACTUALITE.titre]);
	await page.goto('/tableau-de-bord');
	await comparer([DOSSIER.titre]);
});

test('l’épinglé se dit une fois, par la pastille, sur toutes les cartes', async ({ page }) => {
	await simuler(page);
	await page.goto('/tickets');

	for (const titre of [DOSSIER.titre, ACTUALITE.titre]) {
		const carte = carteDe(page, titre);
		await expect(carte).toContainText('📌 Épinglé');
		//  Le seul 📌 de la carte est celui de sa pastille — une assertion qui attend (#1830).
		await expect(carte, titre).toHaveText(/^[^📌]*📌[^📌]*$/u);
	}
});

test('les épinglés se regroupent en tête de Dossiers, sous le bandeau de l’accueil', async ({
	page,
}) => {
	await simuler(page, [AUTRE, DOSSIER, ACTUALITE]);
	await page.goto('/tickets');

	await expect(bandeau(page).getByRole('heading', { name: '📌 Épinglé' })).toBeVisible();
	for (const titre of [DOSSIER.titre, ACTUALITE.titre])
		await expect(bandeau(page).locator('.carte-liste', { hasText: titre })).toBeVisible();
	//  L'autre reste dans la liste, hors du bandeau, et après lui.
	const autre = carteDe(page, AUTRE.titre);
	await expect(autre).toBeVisible();
	await expect(bandeau(page).locator('.carte-liste', { hasText: AUTRE.titre })).toHaveCount(0);
	const haut = async (l: ReturnType<Page['locator']>) => (await l.boundingBox())?.y ?? NaN;
	expect(await haut(bandeau(page))).toBeLessThan(await haut(autre));
});

test('pas de bandeau sans épinglé, ni sur la page d’un dossier', async ({ page }) => {
	await simuler(page, [AUTRE]);
	await page.goto('/tickets');
	//  Cas zéro : la liste est rendue avant qu'on juge l'absence du bandeau.
	await expect(carteDe(page, AUTRE.titre)).toBeVisible();
	await expect(bandeau(page)).toHaveCount(0);

	await page.goto('/tickets/7');
	await expect(carteDe(page, DOSSIER.titre)).toBeVisible();
	await expect(bandeau(page)).toHaveCount(0);
});
