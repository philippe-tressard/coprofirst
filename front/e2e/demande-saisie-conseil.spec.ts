/*
 *  **Le conseil saisit une demande de badge au nom d'un résident** (#4370) — reçue de vive voix
 *  ou par courriel, elle s'ouvre aussitôt et se traite comme les autres.
 *
 *  Comptes, lots et badges fictifs.
 */
import type { Page, Request } from '@playwright/test';
import type { Demandeur } from '../src/lib/api';
import { attendreHydratation, choisirPastille, expect, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { DEMANDE_OUVERTE } from './demandes-acces';

const COMPTE = {
	type: 'personne',
	id: 21,
	titre: 'Anne DURAND',
	sous_titre: 'Copropriétaire résident',
	liens: [],
	sans_compte: false,
	fiche_sans_compte: null,
	compte_ouvert: true,
	nb_a_verifier: 0,
	rang_coproprietaire: null,
	coproprietaire: '',
};
const LOTS: Demandeur = {
	prix: [
		{ type: 'vigik', prix_centimes: 1200 },
		{ type: 'telecommande', prix_centimes: null },
	],
	lots: [
		{
			id: 12,
			nom_du_lot: 'Logement 214',
			batiment_situation: 'Bât. 2',
			facture_au_bailleur: false,
		},
		{ id: 13, nom_du_lot: 'Parking 50', batiment_situation: null, facture_au_bailleur: true },
	],
};

async function ouvrirLaSaisie(page: Page, demandeur: Demandeur) {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().endsWith('/api/acces/demandes') && r.method() === 'POST') ecritures.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/fiches/recherche')
			return {
				lignes: [
					COMPTE,
					{ ...COMPTE, id: 22, titre: 'Paul MARTIN', sans_compte: true },
					{ ...COMPTE, id: 23, titre: 'Zoé DURAND', compte_ouvert: false },
				],
				filtres: { batiments: [], etages: [], natures: [] },
			};
		if (chemin === '/api/acces/demandes/demandeurs/21') return demandeur;
		//  La liste est lue à l'arrivée ; la même adresse rend ensuite la demande saisie.
		if (chemin === '/api/acces/demandes') return ecritures.length ? DEMANDE_OUVERTE : [];
		if (chemin === '/api/acces/demandes/5') return DEMANDE_OUVERTE;
		return undefined;
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Saisir une demande' }).click();
	const formulaire = page.locator('.formulaire-creation');
	await formulaire.getByRole('searchbox').fill('durand');
	await expect(formulaire.getByRole('button', { name: /Zoé DURAND/ })).toHaveCount(0);
	await formulaire.getByRole('button', { name: /Anne DURAND/ }).click();
	return { formulaire, ecritures };
}

test('la demande saisie part au nom du résident, puis s’ouvre @mise-en-page', async ({ page }) => {
	const { formulaire, ecritures } = await ouvrirLaSaisie(page, LOTS);
	const enregistrer = formulaire.getByRole('button', { name: 'Enregistrer', exact: true });
	await expect(enregistrer).toBeDisabled();
	//  Qui paiera se lit avant d'enregistrer, et suit le lot choisi.
	await formulaire.getByRole('combobox').selectOption('13');
	await expect(formulaire).toContainText('Son bailleur sera facturé 12 €.');
	await formulaire.getByRole('combobox').selectOption('12');
	await expect(formulaire).toContainText('Le demandeur sera facturé 12 €.');
	await choisirPastille(page, 'Perte');
	await formulaire.getByLabel(/^Commentaire du conseil/).fill('Demandé par téléphone.');
	await attendreSansDefilementHorizontal(page);
	await enregistrer.click();
	await expect.poll(() => ecritures.length).toBe(1);
	expect(ecritures[0].postDataJSON()).toEqual({
		user_id: 21,
		lot_id: 12,
		type: 'vigik',
		quantite: 1,
		raison: 'perte',
		commentaire_cs: 'Demandé par téléphone.',
	});
	await expect(formulaire).toHaveCount(0);
	await expect(
		page.locator('#demande-acces-5').getByRole('heading', { name: 'Prendre dans le stock' }),
	).toBeVisible();
});

test('sans lot, la demande ne s’enregistre pas, et l’écran dit pourquoi', async ({ page }) => {
	const { formulaire } = await ouvrirLaSaisie(page, { ...LOTS, lots: [] });
	await expect(formulaire).toContainText('Ce compte n’est rattaché à aucun lot');
	await expect(formulaire.getByRole('button', { name: 'Enregistrer', exact: true })).toBeDisabled();
	//  Quelqu'un sans compte ne se propose pas : une demande a besoin d'un compte.
	await formulaire.getByRole('button', { name: /Changer/ }).click();
	await formulaire.getByRole('searchbox').fill('martin');
	await expect(formulaire).toContainText('Aucun compte trouvé');
});
