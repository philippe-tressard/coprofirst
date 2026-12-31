/*
 *  **Le conseil saisit une demande de badge au nom d'un résident** (#4370) — reçue de vive voix
 *  ou par courriel, elle s'ouvre aussitôt et se traite comme les autres. Quelqu'un sans compte,
 *  connu par son bail, se choisit aussi : l'écran dit que le site ne lui envoie rien.
 *
 *  Comptes, lots et badges fictifs.
 */
import type { Page, Request } from '@playwright/test';
import type { Demandeur, DemandeDetail } from '../src/lib/api';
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
	attend_son_entree: false,
	nb_a_verifier: 0,
	rang_coproprietaire: null,
	coproprietaire: '',
};
/** Son `id` est celui de son lot : il vaut ici celui du compte. */
const SANS_COMPTE = {
	...COMPTE,
	type: 'lot',
	titre: 'Paul MARTIN',
	sous_titre: 'Sans compte',
	liens: ['Logement 112'],
	sans_compte: true,
	fiche_sans_compte: 'bail-71',
	compte_ouvert: false,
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

async function ouvrirLaSaisie(
	page: Page,
	demandeur: Demandeur,
	{ qui = COMPTE.titre, demande = DEMANDE_OUVERTE }: { qui?: string; demande?: DemandeDetail } = {},
) {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().endsWith('/api/acces/demandes') && r.method() === 'POST') ecritures.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/fiches/recherche')
			return {
				lignes: [
					COMPTE,
					SANS_COMPTE,
					{ ...COMPTE, id: 23, titre: 'Zoé DURAND', compte_ouvert: false },
					{ ...SANS_COMPTE, titre: 'Luc PERRIN', attend_son_entree: true },
				],
				filtres: { batiments: [], etages: [], natures: [] },
			};
		if (chemin === '/api/acces/demandes/demandeurs/21') return demandeur;
		if (chemin === '/api/acces/demandes/demandeurs-sans-compte/bail-71') return demandeur;
		//  La liste est lue à l'arrivée ; la même adresse rend ensuite la demande saisie.
		if (chemin === '/api/acces/demandes') return ecritures.length ? demande : [];
		if (chemin === '/api/acces/demandes/5') return demande;
		return undefined;
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Saisir une demande' }).click();
	const formulaire = page.locator('.formulaire-creation');
	await formulaire.getByRole('searchbox').fill(qui);
	await formulaire.getByRole('button', { name: qui }).click();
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
	await formulaire.getByRole('button', { name: /Changer/ }).click();
	//  Ni un compte fermé ni un locataire pas encore entré ne se proposent, pas plus qu'un inconnu.
	for (const nom of ['inconnu', 'Zoé', 'PERRIN']) {
		await formulaire.getByRole('searchbox').fill(nom);
		await expect(formulaire).toContainText('Personne à ce nom');
	}
});

test('sans compte : la demande part à son nom, et rien ne lui est envoyé @mise-en-page', async ({
	page,
}) => {
	const demande: DemandeDetail = {
		...DEMANDE_OUVERTE,
		demandeur_nom: SANS_COMPTE.titre,
		sans_compte: true,
		user_id: 0,
		recap_a: [],
	};
	const { formulaire, ecritures } = await ouvrirLaSaisie(page, LOTS, {
		qui: SANS_COMPTE.titre,
		demande,
	});
	await expect(formulaire).toContainText('Sans compte · Logement 112');
	await expect(formulaire).toContainText('le site ne lui envoie rien');
	await formulaire.getByRole('combobox').selectOption('13');
	await choisirPastille(page, 'Supplémentaire');
	await attendreSansDefilementHorizontal(page);
	await formulaire.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => ecritures.length).toBe(1);
	expect(ecritures[0].postDataJSON()).toEqual({
		fiche_sans_compte: 'bail-71',
		lot_id: 13,
		type: 'vigik',
		quantite: 1,
		raison: 'supplementaire',
		commentaire_cs: null,
	});
	const carte = page.locator('#demande-acces-5');
	await expect(carte.getByText('Sans compte', { exact: true })).toBeVisible();
	//  Ses badges se lisent, mais la liste ne peut pas lui être envoyée.
	await expect(carte.getByRole('button', { name: /Déjà enregistrés/ })).toBeVisible();
	await expect(carte.getByRole('button', { name: /sa liste/ })).toHaveCount(0);
	await attendreSansDefilementHorizontal(page);
});
