/*
 *  **Un bailleur et le bail de son locataire**, tels que l'API les sert — partagés par
 *  les specs de « Mes lots » côté bailleur (`lots-bailleur`, `acces-bail-selection`).
 *  Ils y étaient recopiés (#3462, plafond de clones de `front/e2e`).
 */
import type { Locator, Page } from '@playwright/test';
import { expect, MEMBRE_CS } from './aides';
import { nomServi } from './noms-servis';

export const BAILLEUR = {
	...MEMBRE_CS,
	id: 30,
	prenom: 'Claire',
	nom: 'Bailleur',
	nom_affiche: nomServi({ prenom: 'Claire', nom: 'Bailleur' }),
	statut: 'copropriétaire_bailleur',
	role: 'propriétaire',
	roles: ['propriétaire'],
};

export const BAIL = {
	id: 7,
	lot_id: 1,
	statut: 'actif',
	locataire_id: 55,
	locataire_prenom: 'Paul',
	locataire_nom: 'Durand',
	locataire_nom_affiche: nomServi({ prenom: 'Paul', nom: 'Durand' }),
	locataire_cle: 'compte:55',
	locataire_email: 'paul@exemple.test',
	date_entree: '2026-01-01',
	date_entree_connue: true,
};

/** Déplie, sans replier ce qui l'est déjà. */
async function deplier(bouton: Locator) {
	if ((await bouton.getAttribute('aria-expanded')) !== 'true') await bouton.click();
	await expect(bouton).toHaveAttribute('aria-expanded', 'true');
}

/** Le bandeau d'un locataire : le premier de sa carte, « 📁 Historique du bail » en est un aussi. */
export const bandeau = (carte: Locator) => carte.locator('.sr-entete').first();

/** La liste des baux se plie (#4364) : une section par locataire, un bloc par lot. */
export async function ouvrirLaPersonne(carte: Locator) {
	await deplier(bandeau(carte));
	return carte;
}
export async function ouvrirLeLot(bloc: Locator) {
	await deplier(bloc.locator('.plier'));
	return bloc;
}

/** Enregistrer, et rendre ce qui part vers la route du conseil. */
export async function enregistrerLArrivant(page: Page) {
	const envoi = page.waitForRequest(
		(r) => r.method() === 'POST' && new URL(r.url()).pathname === '/api/bailleur/arrivants',
	);
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	return (await envoi).postDataJSON();
}
