/*
 *  **Une affaire neuve, de l'ouverture du formulaire à la charge postée** — partagé
 *  par les specs qui lisent ce que la création EMPORTE (`case-montree-charge-envoyee`,
 *  `reprise-affiche-hall`, #3512). Écrit une fois : la confirmation « Avant
 *  d'envoyer » et l'interception du `POST /tickets` ne se recopient pas.
 */
import type { Locator, Page } from '@playwright/test';
import type { Perimetre } from '../src/lib/perimetres';
import { noeud } from './perimetres-temoins';
import { MEMBRE_CS, attendreHydratation, expect, simulerApi } from './aides';

/** La résidence (le défaut) et un bâtiment : de quoi viser autre chose que le défaut. */
export const ARBRE: Perimetre[] = [
	noeud({
		id: 1,
		code: 'résidence',
		libelle: 'Résidence',
		portee_globale: true,
		concerne_tous: true,
		par_defaut: true,
	}),
	noeud({
		id: 2,
		code: 'bat:1',
		libelle: 'Bâtiment 1',
		ordre: 1,
		batiment_id: 1,
	}),
];

/** Retient ce qui est POSTÉ sur `chemin`, et y répond. */
export async function retenirLesEnvois(
	page: Page,
	chemin: string,
	status: number,
	reponse: unknown,
) {
	const envois: unknown[] = [];
	await page.route(
		(url) => url.pathname === chemin,
		(route) => {
			if (route.request().method() !== 'POST') return route.fallback();
			envois.push(route.request().postDataJSON());
			return route.fulfill({
				status,
				contentType: 'application/json',
				body: JSON.stringify(reponse),
			});
		},
	);
	return envois;
}

/**
 *  Ouvre « Nouvelle affaire » sur `/tickets` et choisit la nature. Les charges
 *  postées s'accumulent dans `envois` ; `creee` est la réponse du serveur.
 *  `reponses` complète l'API simulée (l'arbre et le compte y sont déjà).
 */
export async function ouvrirNouvelleAffaire(
	page: Page,
	nature: RegExp,
	options: {
		creee: unknown;
		moi?: object;
		reponses?: (chemin: string) => unknown;
	},
): Promise<{ formulaire: Locator; envois: unknown[] }> {
	const { creee, moi = MEMBRE_CS, reponses = () => undefined } = options;
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/perimetres') return ARBRE;
		if (chemin === '/api/auth/me') return moi;
		return reponses(chemin);
	});
	//  Enregistrée APRÈS : Playwright essaie la dernière route d'abord.
	const envois = await retenirLesEnvois(page, '/api/tickets', 200, creee);
	await page.goto('/tickets');
	await attendreHydratation(page);
	await page.getByRole('button', { name: /Nouveau dossier/ }).click();
	await page.getByText(nature).first().click();
	const formulaire = page.getByRole('group', { name: /^(Nouveau dossier|Nouvelle actualité)$/ });
	return { formulaire, envois };
}

/**
 *  Enregistrer — et confirmer l'aperçu « Avant d'envoyer » quand il s'ouvre (une
 *  affaire qui diffuse ; une actualité qui ne diffuse rien part sans lui).
 *  Rend la charge postée.
 */
export async function enregistrer(
	page: Page,
	formulaire: Locator,
	envois: unknown[],
	bouton = 'Enregistrer',
): Promise<unknown> {
	await formulaire.getByRole('button', { name: bouton }).click();
	const confirmer = page
		.getByRole('dialog', { name: /Avant d'envoyer/ })
		.getByRole('button', { name: 'Confirmer et envoyer' });
	await expect
		.poll(async () => {
			if (envois.length === 0 && (await confirmer.isVisible())) await confirmer.click();
			return envois.length;
		})
		.toBe(1);
	return envois[0];
}
