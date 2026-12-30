/*
 *  **Demander un badge et suivre sa demande** — Mes lots & accès (#4370).
 *
 *  « Mes demandes » est revenu avec le traitement pas à pas : le résident y lit où elle en est,
 *  relit sa liste si le conseil le lui demande, et sait AVANT d'envoyer qui sera facturé.
 *
 *  Compte, lot et badges fictifs.
 */
import type { Page, Request } from '@playwright/test';
import type { ConditionsDemande, DemandeSuivie } from '../src/lib/api';
import { attendreHydratation, choisirPastille, expect, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { DEMANDE_SUIVIE } from './demandes-acces';
import { lot } from './lot-donnees';

async function ouvrir(page: Page, demandes: DemandeSuivie[], conditions?: ConditionsDemande) {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().includes('/api/acces/') && r.method() === 'POST') ecritures.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/mes-lots') return [lot({ id: 12, numero: '214' })];
		if (chemin === '/api/acces/mes-commandes') return demandes;
		if (chemin === '/api/acces/commandes/conditions') return conditions;
		if (chemin.endsWith('/liste-verifiee')) return { ...demandes[0], a_verifier: false };
		return undefined;
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);
	return ecritures;
}

test('un locataire sait que son bailleur sera facturé, et le motif est obligatoire @mise-en-page', async ({
	page,
}) => {
	const ecritures = await ouvrir(page, [], {
		prix: [
			{ type: 'vigik', prix_centimes: 1200 },
			{ type: 'telecommande', prix_centimes: null },
		],
		facture_au_bailleur: true,
	});
	await page.getByRole('button', { name: /Nouvel accès/ }).click();
	const formulaire = page.locator('.formulaire-creation');
	await formulaire.getByRole('combobox').selectOption('12');
	await expect(formulaire).toContainText('Votre bailleur sera facturé 12 €.');
	const envoyer = formulaire.getByRole('button', { name: 'Enregistrer', exact: true });
	await expect(envoyer).toBeDisabled();
	await choisirPastille(page, 'Perte');
	await formulaire.getByLabel(/^Commentaire/).fill('Là le soir.');
	await attendreSansDefilementHorizontal(page);
	await envoyer.click();
	await expect.poll(() => ecritures.length).toBe(1);
	expect(ecritures[0].postDataJSON()).toEqual({
		lot_id: 12,
		type: 'vigik',
		quantite: 1,
		raison: 'perte',
		motif: 'Là le soir.',
	});
});

test('« Mes demandes » dit où elle en est, et ce que le conseil a répondu', async ({ page }) => {
	await ouvrir(page, [
		DEMANDE_SUIVIE,
		{
			...DEMANDE_SUIVIE,
			id: 6,
			suivi: 'remise',
			suivi_libelle: 'Remis',
			codes: ['V-2101'],
			remise: 'Dans votre boîte aux lettres le 30/12/2026, par Paul MARTIN.',
		},
		{
			...DEMANDE_SUIVIE,
			id: 7,
			suivi: 'refusee',
			suivi_libelle: 'Refusée',
			motif_refus: 'Déjà deux badges.',
		},
	]);
	const demandes = page
		.locator('section.card', { has: page.getByRole('heading', { name: 'Mes demandes' }) })
		.getByRole('listitem');
	await expect(demandes).toHaveCount(3);
	await expect(demandes.nth(0)).toContainText('En préparation');
	await expect(demandes.nth(0)).toContainText('Là le soir.');
	await expect(demandes.nth(1)).toContainText('V-2101');
	await expect(demandes.nth(1)).toContainText('Dans votre boîte aux lettres');
	await expect(demandes.nth(2)).toContainText('Motif du refus : Déjà deux badges.');
});

test('relire sa liste : « Ma liste est à jour » répond au conseil', async ({ page }) => {
	const ecritures = await ouvrir(page, [{ ...DEMANDE_SUIVIE, a_verifier: true }]);
	await page.getByRole('button', { name: 'Ma liste est à jour' }).click();
	await expect
		.poll(() => ecritures.map((r) => new URL(r.url()).pathname))
		.toEqual(['/api/acces/mes-commandes/5/liste-verifiee']);
	await expect(page.getByRole('button', { name: 'Ma liste est à jour' })).toHaveCount(0);
});
