/*
 *  **« Répondre » écrit sous chaque réponse de la Suite** (arbitrage n° 90,
 *  16/12/2026, maquette 2 parmi quatre).
 *
 *  Le n° 83 avait retiré de la carte toute icône Répondre : le geste ne vivait plus
 *  que sous le fil des messages de la page de l'affaire. Un résident ayant répondu,
 *  le conseil a cherché deux fois, sur la carte, comment lui répondre, sans trouver.
 *  Le mot s'écrit donc sous la réponse elle-même, et mène au formulaire de la page :
 *
 *  - un lien « Répondre » sous une entrée `reponse`, rien sous une autre entrée ;
 *  - depuis la liste, il ouvre la page de l'affaire, formulaire ouvert, curseur dans
 *    le texte, et le paramètre quitte l'adresse ;
 *  - sur la page de l'affaire, il ouvre le même formulaire ;
 *  - l'en-tête de la carte ne reprend aucune icône Répondre (n° 83 maintenu).
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, deplierEtape, expect, simulerApi, test } from './aides';

const AFFAIRE = {
	id: 7,
	numero: 'TK-209077',
	titre: 'Borne de recharge au parking',
	description: '<p>Trois solutions possibles.</p>',
	categorie: 'travaux',
	statut: 'en_ag',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	nom_proprietaire: 'CS Témoin',
	categorie_libelle: 'Travaux',
	statut_libelle: 'À l’AG',
	colonne_kanban: 'cs',
	urgente: false,
	close: false,
	peut_archiver: true,
	peut_changer_etat: true,
	peut_repondre: true,
	peut_modifier: false,
	peut_corriger: true,
	cree_le: '2026-12-12T10:00:00',
	mis_a_jour_le: '2026-12-15T10:48:00',
	perimetre_cible: [],
	photos_urls: [],
	fichiers_urls: [],
};

const entree = (id: number, type: string, contenu: string, auteur: string) => ({
	id,
	ticket_id: 7,
	type,
	contenu,
	auteur_id: id,
	auteur_nom: auteur,
	cree_le: `2026-12-1${id - 30}T10:48:00`,
	fichiers_urls: [],
	peut_modifier: false,
});
const REPONSE = entree(
	35,
	'reponse',
	'<p>Je voterai pour la préinstallation.</p>',
	'Voisin Témoin',
);
const COMMENTAIRE = entree(32, 'commentaire', '<p>Périmètre précisé.</p>', 'CS Témoin');

async function simuler(page: Page) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets') return [AFFAIRE];
		if (chemin === '/api/tickets/7') return AFFAIRE;
		if (chemin === '/api/tickets/7/evolutions') return [REPONSE, COMMENTAIRE];
		if (chemin === '/api/tickets/7/messages') return [];
	});
}

const lienRepondre = (page: Page) =>
	page.locator('#ticket-7 .evol-repondre', { hasText: 'Répondre' });

async function formulaireOuvert(page: Page) {
	const formulaire = page.getByRole('group', { name: 'Répondre' });
	await expect(formulaire.locator('[contenteditable="true"]')).toBeFocused();
	//  Le paramètre est retiré : un second clic rouvrira le formulaire.
	await expect.poll(() => new URL(page.url()).search).toBe('');
	return formulaire;
}

test('depuis la liste : le lien sous la réponse ouvre la page, formulaire prêt', async ({
	page,
}) => {
	await simuler(page);
	await page.goto('/tickets');
	await attendreHydratation(page);
	await page
		.locator('#ticket-7')
		.getByRole('button', { name: /Borne de recharge/ })
		.click();
	await deplierEtape(page, 'La suite');

	//  Un lien sous la réponse, aucun sous le commentaire.
	await expect(lienRepondre(page)).toHaveCount(1);
	await expect(page.locator('#ticket-7 .evol-reponse .evol-repondre')).toHaveCount(1);
	await expect(page.locator('#ticket-7 .evol-commentaire .evol-repondre')).toHaveCount(0);
	//  L'en-tête ne reprend pas d'icône Répondre (n° 83).
	await expect(
		page.locator('#ticket-7').getByRole('button', { name: 'Répondre', exact: true }),
	).toHaveCount(0);

	await lienRepondre(page).click();
	await expect(page).toHaveURL(/\/tickets\/7/);
	await formulaireOuvert(page);
});

test('sur la page de l’affaire : le lien ouvre le formulaire sous le fil', async ({ page }) => {
	await simuler(page);
	await page.goto('/tickets/7');
	await attendreHydratation(page);
	await deplierEtape(page, 'La suite');
	await expect(page.getByRole('group', { name: 'Répondre' })).toHaveCount(0);

	await lienRepondre(page).click();
	await formulaireOuvert(page);
});
