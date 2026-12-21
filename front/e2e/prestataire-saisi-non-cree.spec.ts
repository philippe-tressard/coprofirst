/*
 *  **Un prestataire saisi dans un dossier n'est jamais jeté en silence** (21/12/2026).
 *
 *  La section Intervenant offre « ＋ Nouveau prestataire » : un nom, un équipement,
 *  puis « Créer » — un geste à part, qui seul écrit la fiche dans l'annuaire.
 *  Enregistrer le dossier, ou sa suite, sans l'avoir cliqué jetait la saisie sans un
 *  mot : la fiche n'arrivait jamais dans Prestataires (signalé à l'écran). Les deux
 *  formulaires refusent désormais de partir, en nommant le prestataire
 *  (`erreurPrestataireEnAttente`, `#lib/prestataires`).
 */
import type { Locator, Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { intervenantDUnNouvelEntretien, sectionFormulaire } from './sections';

const NOM = 'Vitrerie Martin';
const MESSAGE = `Le prestataire « ${NOM} » n’est pas encore créé`;

const PANNE = {
	id: 61,
	numero: 'TK-A00061',
	titre: 'Portillon bloqué',
	description: 'Le badge ne l’ouvre plus.',
	categorie: 'panne',
	statut: 'ouvert',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	perimetre_cible: ['résidence'],
	public_cible: [],
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	natures: ['affaire'],
	peut_repondre: true,
	peut_changer_prestataires: true,
	prestataire_ids: [],
	cree_le: '2026-12-20T10:00:00',
	mis_a_jour_le: '2026-12-20T10:00:00',
};

/** Les écritures parties vers l'API — aucune ne doit partir pendant le refus. */
function ecritures(page: Page): string[] {
	const vues: string[] = [];
	page.on('request', (r) => {
		const chemin = new URL(r.url()).pathname;
		if (r.method() !== 'GET' && chemin.startsWith('/api/tickets')) vues.push(chemin);
	});
	return vues;
}

/** La section, VIDE donc pliée : on la déplie, on ouvre la création, on tape un nom. */
async function saisirSansCreer(intervenant: Locator) {
	await intervenant.locator('button.section-pliee').click();
	await intervenant.getByRole('button', { name: /Nouveau prestataire/ }).click();
	await intervenant.getByLabel('Nom du prestataire').fill(NOM);
}

test('un nouveau dossier ne part pas avec un prestataire saisi mais pas créé', async ({ page }) => {
	await simulerApi(page);
	const vues = ecritures(page);
	const intervenant = await intervenantDUnNouvelEntretien(page);
	//  Le titre, que le navigateur exige avant toute autre règle.
	await page.getByPlaceholder(/Ascenseur bâtiment A en panne/).fill('Visite du portillon');
	await saisirSansCreer(intervenant);

	await page.getByRole('button', { name: 'Enregistrer', exact: true }).first().click();
	await expect(page.locator('.alert-error')).toContainText(MESSAGE);
	expect(vues).toEqual([]);

	//  « Annuler » rend la main : le refus ne parle plus du prestataire.
	await intervenant.getByRole('button', { name: 'Annuler', exact: true }).click();
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).first().click();
	await expect(page.locator('.alert-error')).not.toContainText(MESSAGE);
});

test('une suite ne part pas avec un prestataire saisi mais pas créé', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets') return [PANNE];
		if (chemin === '/api/tickets/61') return PANNE;
	});
	const vues = ecritures(page);
	await page.goto('/tickets');
	await attendreHydratation(page);
	await page.getByRole('button', { name: PANNE.titre }).click();
	await page.getByRole('button', { name: 'Ajouter une suite', exact: true }).first().click();
	await saisirSansCreer(sectionFormulaire(page, 'Intervenant'));
	await page
		.locator('.ProseMirror, [contenteditable="true"]')
		.first()
		.fill('Une entreprise va intervenir');

	await page.getByRole('button', { name: 'Enregistrer', exact: true }).first().click();
	await expect(page.getByText(MESSAGE)).toBeVisible();
	expect(vues).toEqual([]);
});
