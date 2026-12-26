/*
 *  **Un bailleur et le bail de son locataire**, tels que l'API les sert — partagés par
 *  les specs de « Mes lots » côté bailleur (`lots-bailleur`, `acces-bail-selection`).
 *  Ils y étaient recopiés (#3462, plafond de clones de `front/e2e`).
 */
import type { Page } from '@playwright/test';
import { MEMBRE_CS } from './aides';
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

/** Enregistrer, et rendre ce qui part vers la route du conseil. */
export async function enregistrerLArrivant(page: Page) {
	const envoi = page.waitForRequest(
		(r) => r.method() === 'POST' && new URL(r.url()).pathname === '/api/bailleur/arrivants',
	);
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	return (await envoi).postDataJSON();
}
