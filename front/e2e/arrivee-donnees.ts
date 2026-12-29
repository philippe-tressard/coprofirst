/*
 *  La déclaration d'arrivée d'un acheteur, et l'écran où le conseil valide son compte :
 *  ce que `arrivee-declaree.spec.ts` pose avant d'éprouver (#4130, #4342).
 */
import type { Page } from '@playwright/test';
import type { ArriveeDuConseil } from '../src/lib/api';
import { attendreHydratation, MEMBRE_CS, simulerApi } from './aides';
import { ARRIVEE_NON_DITE } from './reponses-par-defaut';

export const ACHAT: ArriveeDuConseil = {
	...ARRIVEE_NON_DITE,
	renseignee: true,
	achat: true,
	date_arrivee: '2026-12-01',
	ancien_coproprietaire: 'Luc MARTIN',
	achat_a_plusieurs: false,
	biens: [
		{
			id: 1,
			nature: 'logement',
			numero: '214',
			traite: false,
			lots: [{ id: 12, nom_du_lot: 'Logement (lot 214)' }],
		},
		{ id: 2, nature: 'cave', numero: null, traite: false, lots: [] },
	],
};

/** Les corps envoyés à ce chemin, dans l'ordre. */
export function releverEnvois(page: Page, chemin: string): Record<string, unknown>[] {
	const envois: Record<string, unknown>[] = [];
	page.on('request', (r) => {
		if (r.method() !== 'GET' && new URL(r.url()).pathname === chemin) envois.push(r.postDataJSON());
	});
	return envois;
}

const EN_ATTENTE = {
	...MEMBRE_CS,
	id: 8,
	nom_affiche: 'Zoé NOUVEAU',
	statut: 'copropriétaire_résident',
};
export const LIGNE = {
	import_id: 40,
	nom_du_fichier: 'SCI LES TILLEULS',
	nom_du_lot: 'Appartement 214',
};

/** `apresLesReponses` : ce qu'un test retient par-dessus l'API simulée, avant que l'écran s'ouvre. */
export async function ouvrirValidation(page: Page, apresLesReponses?: () => Promise<void>) {
	const ordre: string[] = [];
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/comptes-en-attente') return [EN_ATTENTE];
		if (chemin === '/api/admin/utilisateurs/8/arrivee')
			return {
				...ACHAT,
				emmenage: true,
				achat_a_plusieurs: null,
				societe: 'SCI LES TILLEULS',
				lignes_de_la_societe: [LIGNE],
			};
		if (chemin === '/api/admin/utilisateurs/8/accueil-arrivant')
			return { ok: true, groupe: 'programme' };
		if (/valider|comptes-en-attente\/8|utilisateurs\/8\/traiter/.test(chemin)) return {};
	});
	page.on('request', (r) => {
		if (r.method() !== 'GET' && r.url().includes('/api/admin/'))
			ordre.push(new URL(r.url()).pathname);
	});
	await apresLesReponses?.();
	await page.goto('/espace-cs');
	await attendreHydratation(page);
	const ligne = page.locator('.pending-row', { hasText: 'Zoé NOUVEAU' });
	await ligne.getByRole('button', { name: /Approuver/ }).click();
	return ordre;
}
