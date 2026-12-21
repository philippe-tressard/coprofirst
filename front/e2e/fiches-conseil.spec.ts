/*
 *  **Espace CS › Fiches : la recherche à filtres combinés, puis la fiche (#3780).**
 *
 *  Ce que le test tient :
 *    1. un filtre choisi s'écrit dans l'ADRESSE et part au serveur, cumulé aux autres ;
 *       le texte tapé, lui, filtre la liste reçue sans rien demander ;
 *    2. une ligne ouvre la fiche, `?personne=` ajouté aux filtres — « Retour » ramène à
 *       la recherche telle qu'on l'avait laissée ;
 *    3. la fiche d'une personne rend ses neuf sections, le locataire SANS compte tiré du
 *       bail, la personne extérieure qui a un badge en main, et l'export PDF est un lien ;
 *    4. la fiche d'un lot s'ouvre par son adresse directe, et nomme ceux qui n'ont pas de
 *       compte sans leur offrir de fiche ;
 *    5. une fiche absente dit son erreur et garde le retour ; un locataire, son copropriétaire ;
 *    6. rien ne déborde en largeur au téléphone (`@mise-en-page`).
 *
 *  Les réponses simulées ont le TYPE du client (`#lib/api/fiches`) : un champ que le
 *  serveur ajoute s'ajoute ici, sinon le test éprouve un écran qui n'existe pas (#3446).
 */
import type {
	FicheLot,
	FichePersonne,
	MonLot,
	PersonneLiee,
	ResultatRecherche,
} from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';

const LOGEMENT: MonLot = {
	id: 12,
	numero: '214',
	type: 'appartement',
	type_appartement: 'T2',
	etage: 3,
	superficie: 48.5,
	batiment_id: 1,
	batiment_nom: 'Bât. 1',
	est_logement_de_reference: true,
	type_lien: 'bailleur',
	nature: 'logement',
	numero_usage: '32',
	circulation: null,
	perimetres: [],
	quotes_parts: [
		{
			cle: 'generales',
			libelle: 'Charges générales',
			numerateur: 152,
			denominateur: 27054,
			perimetre: null,
			nb_lots: 180,
			somme: 27054,
			description: null,
			note: null,
			appelee: true,
			libelle_syndic: null,
		},
	],
	explication: null,
	alertes: [],
	libelle_type: 'Appartement',
	libelle_type_complet: 'Appartement – T2',
	libelle_nature: 'Logement',
	nom_du_lot: 'Logement 214',
	etage_libelle: '3ème',
	etage_libelle_complet: '3ème étage',
};

const personne = (p: Partial<PersonneLiee> & { nom: string }): PersonneLiee => ({
	id: null,
	lien: null,
	lien_libelle: '',
	courriel: null,
	telephone: null,
	source: null,
	autres_lots: [],
	...p,
});

const BAILLERESSE = personne({
	id: 7,
	nom: 'Claire MERCIER',
	lien: 'bailleur',
	lien_libelle: 'Copropriétaire bailleur',
	courriel: 'claire.mercier@exemple.test',
	autres_lots: ['Cave 412'],
});
//  Le locataire n'a pas de compte : le bail est tout ce qu'on en sait.
const LOCATAIRE = personne({
	nom: 'Paul ROUSSEL',
	lien: 'locataire',
	lien_libelle: 'Locataire',
	courriel: 'paul.roussel@exemple.test',
	telephone: '06 00 00 00 01',
	source: 'bail',
});

const BAIL: FicheLot['baux'][number] = {
	id: 3,
	lot_id: 12,
	bailleur_id: 7,
	locataire_id: null,
	locataire_nom: 'ROUSSEL',
	locataire_prenom: 'Paul',
	locataire_nom_affiche: 'Paul ROUSSEL',
	locataire_email: 'paul.roussel@exemple.test',
	locataire_telephone: '06 00 00 00 01',
	date_entree: '2026-03-01',
	date_sortie_prevue: null,
	date_sortie_reelle: null,
	statut: 'actif',
	notes: null,
	cree_le: '2026-03-01T09:00:00',
	mis_a_jour_le: '2026-03-01T09:00:00',
	objets: [],
	lot_nom: 'Logement 214',
	statut_libelle: 'En cours',
	bailleur: BAILLERESSE,
	locataire: LOCATAIRE,
};

const BADGE: FicheLot['acces'][number] = {
	id: 42,
	code: 'V-0042',
	statut: 'actif',
	chez_locataire: false,
	bail_id: null,
	lot_id: 12,
	perimetre_cible: ['bat:1'],
	perimetre_libelle: 'Bât. 1',
	lot_libelle: 'Logement 214',
	cree_le: '2026-01-10T09:00:00',
	//  Confié par le lot à une personne extérieure (#3777) : la fiche la nomme.
	personne_exterieure: {
		id: 1,
		fonction: 'Infirmière',
		nom: 'Inès DUPONT',
		telephone: '06 00 00 00 03',
		courriel: null,
	},
	peut_confier: false,
	porteur_nom: 'Claire MERCIER',
	porteur_id: 7,
	porteur_rang: 0,
	porteur_sans_compte: false,
	prestataire_id: null,
	modifie_le: null,
	modifie_par_nom: null,
	exception_cs: false,
	commentaire: 'Remis en main propre',
	type_acces: 'vigik',
	type_libelle: 'Badge Vigik',
	statut_libelle: 'Actif',
};

const AFFAIRE: FicheLot['affaires'][number] = {
	id: 90,
	numero: '2026-090',
	titre: 'Porte du hall',
	statut: 'ouvert',
	etat_libelle: 'Ouvert',
	close: false,
	lot_id: 12,
	lot_nom: 'Logement 214',
	auteur_nom: 'Claire MERCIER',
	cree_le: '2026-10-02T08:00:00',
	ferme_le: null,
};

const A_VERIFIER: FicheLot['a_verifier'][number] = {
	code: 'bail_sans_compte',
	gravite: 'information',
	message: 'Le locataire du bail en cours n’a pas de compte.',
	lots: ['214'],
	objets: [],
};

const FICHE_PERSONNE: FichePersonne = {
	compte: {
		id: 7,
		prenom: 'Claire',
		nom: 'MERCIER',
		nom_affiche: 'Claire MERCIER',
		email: 'claire.mercier@exemple.test',
		telephone: '06 00 00 00 02',
		photo_url: null,
		societe: null,
		fonction: null,
		statut: 'copropriétaire_bailleur',
		statut_libelle: 'Copropriétaire bailleur',
		roles: ['résident'],
		roles_libelles: ['Résident'],
		actif: true,
		email_verifie: true,
		fermeture_compte: null,
		compte_ferme_le: null,
		cree_le: '2026-01-05T10:00:00',
		derniere_connexion: '2026-12-18T19:30:00',
		batiment_nom: null,
		etage_libelle: '',
		langue: 'fr',
		nom_proprietaire: null,
		communaute_exclusion: null,
		communaute_exclu_jusqu_au: null,
	},
	lots: [
		{
			...LOGEMENT,
			type_lien_libelle: 'Copropriétaire bailleur',
			occupant: LOCATAIRE,
			coproprietaires: [],
		},
	],
	baux: [BAIL],
	mandats: [],
	delegations: [],
	acces: [BADGE],
	affaires: [AFFAIRE],
	participation: {
		sondages_votes: 1,
		idees: 1,
		annonces: 0,
		sondages: [
			{ id: 5, titre: 'Repeindre le hall ?', date: '2026-11-03T09:00:00', lien: '/sondages/5' },
		],
		liste_idees: [
			{ id: 8, titre: 'Un composteur', date: '2026-10-20T09:00:00', lien: '/idees#idee-8' },
		],
		liste_annonces: [],
	},
	commandes: [],
	demande_profil_en_attente: false,
	a_verifier: [A_VERIFIER],
};

const FICHE_LOT: FicheLot = {
	lot: LOGEMENT,
	personnes: [BAILLERESSE, LOCATAIRE],
	baux: [BAIL],
	mandats: [],
	acces: [BADGE],
	affaires: [AFFAIRE],
	documents: [],
	a_verifier: [A_VERIFIER],
};

const RECHERCHE: ResultatRecherche = {
	lignes: [
		{
			type: 'personne',
			id: 7,
			titre: 'Claire MERCIER',
			sous_titre: 'Copropriétaire bailleur',
			liens: ['Logement 214', 'Cave 412'],
			sans_compte: false,
			nb_a_verifier: 1,
		},
		{
			type: 'lot',
			id: 12,
			titre: 'Paul ROUSSEL',
			sous_titre: 'Sans compte',
			liens: ['Locataire — Logement 214'],
			sans_compte: true,
			nb_a_verifier: 0,
		},
	],
	filtres: {
		batiments: [
			{ valeur: '1', libelle: 'Bât. 1' },
			{ valeur: '2', libelle: 'Bât. 2' },
		],
		etages: [{ valeur: '3', libelle: '3ème' }],
		natures: [{ valeur: 'logement', libelle: 'Logement' }],
	},
};

/** L'API des fiches, et la liste des recherches que l'écran a demandées. */
async function simulerFiches(
	page: import('@playwright/test').Page,
	compte: typeof MEMBRE_CS = MEMBRE_CS,
): Promise<string[]> {
	const recherches: string[] = [];
	await simulerApi(page, (chemin, adresse) => {
		if (chemin === '/api/auth/me') return compte;
		if (chemin === '/api/admin/fiches/recherche') {
			recherches.push(new URL(adresse).search);
			return RECHERCHE;
		}
		if (chemin === '/api/admin/fiches/personnes/7') return FICHE_PERSONNE;
		if (chemin === '/api/admin/fiches/lots/12') return FICHE_LOT;
		return undefined;
	});
	return recherches;
}

test('les filtres se cumulent dans l’adresse, et la ligne ouvre la fiche', async ({ page }) => {
	const recherches = await simulerFiches(page);
	await page.goto('/espace-cs/fiches');
	await attendreHydratation(page);

	const lignes = page.getByRole('list', { name: 'Fiches trouvées' }).getByRole('listitem');
	await expect(lignes).toHaveCount(2);

	//  1. Deux filtres : l'adresse les porte, et le serveur les reçoit ensemble.
	await page.getByLabel('Filtrer par bâtiment').selectOption('2');
	await expect(page).toHaveURL(/\?batiment=2$/);
	await page.getByLabel('Filtrer par bail').selectOption('true');
	await expect(page).toHaveURL(/\?batiment=2&bail=true$/);
	await expect
		.poll(() => Object.fromEntries(new URLSearchParams(recherches.at(-1))))
		.toEqual({ objet: 'personnes', batiment: '2', bail: 'true' });

	//  Le texte tapé filtre la liste reçue : aucune recherche de plus ne part.
	const avant = recherches.length;
	await page.getByRole('searchbox').fill('roussel');
	await expect(lignes).toHaveCount(1);
	await expect(lignes.first()).toContainText('Sans compte');
	expect(recherches.length).toBe(avant);
	await page.getByRole('searchbox').fill('');

	//  2. La ligne ouvre la fiche, filtres gardés ; « Retour » y ramène.
	await lignes.filter({ hasText: 'Claire MERCIER' }).getByRole('link').click();
	await expect(page).toHaveURL(/\?batiment=2&bail=true&personne=7$/);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await page.getByRole('link', { name: /Retour à la recherche/ }).click();
	await expect(page).toHaveURL(/\?batiment=2&bail=true$/);
	await expect(page.getByLabel('Filtrer par bâtiment')).toHaveValue('2');

	//  « Tout effacer » vide les filtres, pas l'objet cherché.
	await page.getByRole('link', { name: 'Tout effacer' }).click();
	await expect(page).toHaveURL(/\/espace-cs\/fiches$/);
});

test('la fiche d’une personne rend ses sections, le locataire sans compte et son PDF', async ({
	page,
}) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches?personne=7');
	await attendreHydratation(page);

	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	const sommaire = page.getByRole('navigation', { name: 'Sommaire de la fiche' });
	await expect(sommaire.getByRole('listitem')).toHaveCount(9);
	await expect(sommaire).toContainText('À vérifier (1)');

	//  Le locataire du bail, sans compte : nommé, ses coordonnées du bail, aucune fiche.
	const baux = page.getByRole('region', { name: /Baux/ });
	await expect(baux).toContainText('Paul ROUSSEL');
	await expect(baux).toContainText('Sans compte');
	await expect(baux.getByRole('link', { name: 'paul.roussel@exemple.test' })).toBeVisible();
	await expect(baux.getByRole('link', { name: 'Paul ROUSSEL' })).toHaveCount(0);

	//  La personne extérieure qui a le badge en main, et la note du conseil.
	const acces = page.getByRole('region', { name: /Badges et télécommandes/ });
	await expect(acces).toContainText('Infirmière');
	await expect(acces).toContainText('Inès DUPONT');
	await expect(acces).toContainText('Remis en main propre');

	//  Le numéro d'un dossier mène au dossier, comme son titre.
	const dossiers = page.getByRole('region', { name: /Dossiers/ });
	await expect(dossiers.getByRole('link', { name: '2026-090' })).toHaveAttribute(
		'href',
		'/tickets/90',
	);

	//  La participation, détaillée : chaque objet par le lien servi, jamais le sens d'un vote.
	const participation = page.getByRole('region', { name: /Participation/ });
	await expect(participation).toContainText('Sondages auxquels la personne a voté');
	await expect(participation.getByRole('link', { name: 'Repeindre le hall ?' })).toHaveAttribute(
		'href',
		'/sondages/5',
	);
	await expect(participation.getByRole('link', { name: 'Un composteur' })).toHaveAttribute(
		'href',
		'/idees#idee-8',
	);
	await expect(participation).toContainText('Le sens des votes n’est jamais consulté.');

	//  L'export est un LIEN vers le PDF de la fiche ; le lot mène à sa fiche.
	await expect(page.getByRole('link', { name: 'Exporter en PDF' })).toHaveAttribute(
		'href',
		'/api/admin/fiches/personnes/7/pdf',
	);
	await page
		.getByRole('region', { name: /Lots et liens/ })
		.getByRole('link', { name: 'Logement 214' })
		.click();
	await expect(page).toHaveURL(/\?lot=12$/);
	await expect(page.getByRole('heading', { name: 'Logement 214' })).toBeVisible();
});

test('la fiche d’un lot s’ouvre par son adresse et nomme ceux qui n’ont pas de compte', async ({
	page,
}) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches?lot=12');
	await attendreHydratation(page);

	await expect(page.getByRole('heading', { name: 'Logement 214' })).toBeVisible();
	await expect(
		page.getByRole('navigation', { name: 'Sommaire de la fiche' }).getByRole('listitem'),
	).toHaveCount(8);
	const bien = page.getByRole('region', { name: /Le bien/ });
	await expect(bien).toContainText('Charges générales : 152 / 27 054');

	const personnes = page.getByRole('region', { name: /Personnes liées/ });
	await expect(personnes.getByRole('link', { name: 'Claire MERCIER' })).toHaveAttribute(
		'href',
		'/espace-cs/fiches?personne=7',
	);
	await expect(personnes).toContainText('Cave 412');
	await expect(personnes.getByRole('row', { name: /Paul ROUSSEL/ })).toContainText('Sans compte');
	await expect(page.getByRole('link', { name: 'Exporter en PDF' })).toHaveAttribute(
		'href',
		'/api/admin/fiches/lots/12/pdf',
	);
});

//  Arbitré le 20/12/2026 : la fiche s'ouvre au conseil ET à l'administrateur. Tous les autres
//  tests prennent un membre du conseil ; celui-ci prend un administrateur sans rôle au conseil.
test('un administrateur sans rôle au conseil ouvre la recherche et une fiche', async ({ page }) => {
	await simulerFiches(page, { ...MEMBRE_CS, role: 'admin', roles: ['admin'] });
	await page.goto('/espace-cs/fiches');
	await attendreHydratation(page);
	await expect(
		page.getByRole('list', { name: 'Fiches trouvées' }).getByRole('listitem'),
	).toHaveCount(2);

	await page.goto('/espace-cs/fiches?personne=7');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await expect(page).toHaveURL(/\/espace-cs\/fiches\?personne=7$/);
});

test('une fiche absente dit son erreur et garde le retour', async ({ page }) => {
	await simulerFiches(page);
	await page.route(
		(url) => url.pathname === '/api/admin/fiches/personnes/999',
		(route) =>
			route.fulfill({
				status: 404,
				contentType: 'application/json',
				body: JSON.stringify({ detail: 'Utilisateur introuvable' }),
			}),
	);
	await page.goto('/espace-cs/fiches?personne=999');
	await attendreHydratation(page);

	await expect(page.getByText('Impossible d’afficher la fiche')).toBeVisible();
	await expect(page.getByRole('link', { name: /Retour à la recherche/ })).toBeVisible();
});

test('un même écart sur deux lots : deux constats, pas de page d’erreur (#3839)', async ({
	page,
}) => {
	//  Un constat par lot : même code, même message. Une clé répétée est fatale en Svelte.
	await simulerFiches(page);
	const ecart = (lot: string) => ({ ...A_VERIFIER, lots: [lot] });
	const fiche = { ...FICHE_PERSONNE, a_verifier: [ecart('214'), ecart('316')] };
	await page.route('**/api/admin/fiches/personnes/8', (route) => route.fulfill({ json: fiche }));
	await page.goto('/espace-cs/fiches?personne=8');
	await attendreHydratation(page);
	const aVerifier = page.getByRole('region', { name: /À vérifier/ });
	await expect(aVerifier.getByRole('listitem')).toHaveCount(2);
	await expect(aVerifier).toContainText('Lot 316');
});

test('la fiche d’un locataire nomme le copropriétaire du lot', async ({ page }) => {
	await simulerFiches(page);
	const lot = { ...FICHE_PERSONNE.lots[0], type_lien: 'locataire', coproprietaires: [BAILLERESSE] };
	const fiche = { ...FICHE_PERSONNE, lots: [lot] };
	await page.route('**/api/admin/fiches/personnes/9', (route) => route.fulfill({ json: fiche }));
	await page.goto('/espace-cs/fiches?personne=9');
	await attendreHydratation(page);
	const lots = page.getByRole('region', { name: /Lots et liens/ });
	await expect(lots.getByRole('columnheader', { name: 'Copropriétaire' })).toBeVisible();
	await expect(lots.getByRole('link', { name: 'Claire MERCIER' })).toBeVisible();
	await page.goto('/espace-cs/fiches?personne=7'); //  une bailleresse : pas de colonne
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await expect(lots.getByRole('columnheader', { name: 'Copropriétaire' })).toHaveCount(0);
});

test('la recherche et la fiche tiennent dans la largeur de l’écran @mise-en-page', async ({
	page,
}) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches');
	await attendreHydratation(page);
	await expect(page.getByRole('list', { name: 'Fiches trouvées' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'la recherche');

	await page.goto('/espace-cs/fiches?personne=7');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'la fiche d’une personne');
});
