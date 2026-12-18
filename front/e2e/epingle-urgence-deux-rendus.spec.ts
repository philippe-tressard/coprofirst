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

const simuler = (page: Page) =>
	simulerApi(page, (chemin) => {
		if (chemin === '/api/flux') return FLUX;
		if (chemin === '/api/tickets') return [DOSSIER, ACTUALITE];
	});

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
	const accueil = page.locator('.epingle-bloc .carte-liste', { hasText: DOSSIER.titre });
	await expect(accueil).toContainText('⚡ Urgent');
	await expect(accueil).toHaveClass(/\burgent\b/);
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
