/*
 *  **« Mes lots & accès » › Ma fiche** (#4026) : la fiche du conseil, lue par la personne.
 *
 *  Ce que le test tient :
 *    1. l'onglet s'ouvre à un résident, rend les huit sections de SA fiche, sans « À vérifier »,
 *       et son PDF est un lien ;
 *    2. aucun nom n'y mène à la fiche d'une autre personne ou d'un lot, et aucune lecture du
 *       conseil ne part ;
 *    3. la note d'un badge est celle adressée à l'occupant ; le pied dit « document personnel » ;
 *    4. deux homonymes ne figent pas l'écran ; un échec se dit ;
 *    5. rien ne déborde au téléphone (`@mise-en-page`).
 *
 *  Ce que le serveur retire se juge sur l'API (`test_ma_fiche.py`). Personnes FICTIVES.
 */
import type { Page } from '@playwright/test';
import type { MaFiche } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { FICHE_PERSONNE } from './fiches-conseil-donnees';

const RESIDENTE = {
	...MEMBRE_CS,
	id: 7,
	role: 'résident',
	roles: ['résident'],
	statut: 'copropriétaire_résident',
};
const LOT = 'Logement (lot\u00a0214)';

const MA_FICHE: MaFiche = {
	compte: FICHE_PERSONNE.compte,
	lots: [
		{
			id: 12,
			nom_du_lot: LOT,
			libelle_type_complet: 'Appartement – T2',
			batiment_situation: 'Bât. 1',
			etage_libelle_complet: '3ème étage',
			type_lien: 'bailleur',
			type_lien_libelle: 'Copropriétaire bailleur',
			occupants: [{ nom: 'Paul ROUSSEL' }, { nom: 'Paul ROUSSEL' }],
			coproprietaires: [{ nom: 'Claire MERCIER' }, { nom: 'Marc PERRIN' }],
		},
	],
	baux: [
		{
			id: 3,
			lot_id: 12,
			lot_nom: LOT,
			statut: 'actif',
			statut_libelle: 'En cours',
			date_entree: '2026-03-01',
			date_entree_connue: true,
			date_sortie_prevue: null,
			date_sortie_reelle: null,
			notes: null,
			bailleur: { nom: 'Claire MERCIER' },
			locataire: { nom: 'Paul ROUSSEL' },
			objets: [],
		},
	],
	mandats: [],
	delegations: [
		{
			id: 1,
			mandant_nom: 'Claire MERCIER',
			aidant_nom: 'Alice PERRIN',
			date_debut: '2026-05-01',
			date_fin: null,
			statut_libelle: 'Active',
		},
	],
	acces: [
		{
			id: 42,
			code: 'V-0042',
			type_acces: 'vigik',
			type_libelle: 'Badge Vigik',
			lot_id: 12,
			lot_libelle: LOT,
			statut: 'actif',
			statut_libelle: 'Actif',
			perimetre_libelle: 'Bât. 1',
			porteur_nom: 'Claire MERCIER',
			porteurs: [{ nom: 'Claire MERCIER' }],
			chez_locataire: false,
			locataire_nom: null,
			personne_exterieure: { fonction: 'Infirmière', nom: 'Inès DUPONT' },
			note_occupant: 'À rapporter au gardien',
		},
	],
	affaires: [
		{
			id: 90,
			numero: '2026-090',
			titre: 'Porte du hall',
			etat_libelle: 'Ouvert',
			close: false,
			lot_nom: LOT,
			auteur: { nom: 'Claire MERCIER' },
			cree_le: '2026-10-02T08:00:00',
			ferme_le: null,
		},
	],
	participation: FICHE_PERSONNE.participation,
	commandes: FICHE_PERSONNE.commandes,
	demande_profil_en_attente: false,
};

/** L'onglet ouvert à une résidente ; rend les chemins d'API demandés. */
async function ouvrir(page: Page): Promise<string[]> {
	const demandes: string[] = [];
	const servies: Record<string, unknown> = {
		'/api/auth/me': RESIDENTE,
		'/api/ma-fiche': MA_FICHE,
		'/api/plan/mes-niveaux': [],
	};
	await simulerApi(page, (chemin) => {
		demandes.push(chemin);
		return servies[chemin];
	});
	await page.goto('/mon-lot/fiche');
	await attendreHydratation(page);
	return demandes;
}

test('une résidente lit sa fiche et l’exporte, sans aucun lien vers les autres', async ({
	page,
}) => {
	const demandes = await ouvrir(page);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await expect(page.getByRole('link', { name: 'Ma fiche' })).toHaveAttribute(
		'aria-current',
		'page',
	);
	const sommaire = page.getByRole('navigation', { name: 'Sommaire de la fiche' });
	await expect(sommaire.getByRole('listitem')).toHaveCount(8);
	await expect(page.getByText('À vérifier')).toHaveCount(0);
	await expect(page.getByRole('link', { name: 'Exporter en PDF' })).toHaveAttribute(
		'href',
		'/api/ma-fiche/pdf',
	);

	//  Les autres : leur nom, jamais un lien ni une coordonnée. Deux homonymes tiennent.
	const lots = page.getByRole('region', { name: /Lots et liens/ });
	await expect(lots.getByRole('cell', { name: 'Paul ROUSSEL Paul ROUSSEL' })).toBeVisible();
	await expect(lots).toContainText('Pas encore dessiné sur le plan');
	const mandats = page.getByRole('region', { name: /Mandats et délégations/ });
	await expect(mandats).toContainText('Alice PERRIN');
	const acces = page.getByRole('region', { name: /Badges et télécommandes/ });
	await expect(acces).toContainText('Inès DUPONT');
	await expect(acces).toContainText('À rapporter au gardien');
	for (const section of [lots, mandats, acces, page.getByRole('region', { name: /Baux/ })]) {
		await expect(section.getByRole('link')).toHaveCount(0);
	}
	//  Sa demande de badge dit où elle en est ; la traiter reste au conseil (#4370).
	const compte = page.getByRole('region', { name: /Compte/ });
	await expect(compte).toContainText('Étape 2 sur 5');
	await expect(compte.getByRole('link', { name: 'Traiter' })).toHaveCount(0);
	//  Son dossier, lui, s'ouvre.
	await expect(page.getByRole('link', { name: 'Porte du hall' })).toHaveAttribute(
		'href',
		'/tickets/90',
	);

	await expect(page.getByText(/document personnel/)).toBeVisible();
	await expect(page.getByText(/réservée au conseil syndical/)).toHaveCount(0);
	expect(demandes).toContain('/api/plan/mes-niveaux');
	expect(demandes.filter((c) => /\/admin\/|\/plan\/niveaux/.test(c))).toEqual([]);
});

test('une fiche qui ne se lit pas le dit', async ({ page }) => {
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? RESIDENTE : undefined));
	await page.route('**/api/ma-fiche', (route) =>
		route.fulfill({ status: 500, json: { detail: 'Panne' } }),
	);
	await page.goto('/mon-lot/fiche');
	await attendreHydratation(page);
	await expect(page.getByText('Impossible d’afficher votre fiche')).toBeVisible();
});

test('ma fiche tient dans la largeur de l’écran @mise-en-page', async ({ page }) => {
	await ouvrir(page);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'ma fiche');
});
