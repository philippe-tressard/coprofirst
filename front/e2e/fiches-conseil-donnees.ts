/*
 *  **Les réponses simulées des fiches du conseil** (#3780) — une personne, un lot, la
 *  recherche, et `simulerFiches` qui les sert ; partagées par `fiches-conseil.spec.ts`.
 *  Elles ont le TYPE du client (`#lib/api/fiches`) : un champ que le serveur ajoute
 *  s'ajoute ici, sinon le test éprouve un écran qui n'existe pas (#3446). Personnes et
 *  lots FICTIFS.
 */
import type {
	FicheLot,
	FichePersonne,
	FicheSansCompte,
	MonLot,
	PersonneLiee,
	ResultatRecherche,
} from '../src/lib/api';
import { MEMBRE_CS, simulerApi } from './aides';

const LOGEMENT: MonLot = {
	id: 12,
	numero: '214',
	type: 'appartement',
	type_appartement: 'T2',
	etage: 3,
	superficie: 48.5,
	batiment_id: 1,
	batiment_nom: 'Bât. 1',
	batiment_situation: 'Bât. 1',
	est_logement_de_reference: true,
	type_lien: 'bailleur',
	nature: 'logement',
	box: false,
	numero_usage: '32',
	designation_reglement: null,
	nom_courant: null,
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
	nom_du_lot: 'Logement (lot\u00a0214)',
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
	fiche_sans_compte: null,
	autres_lots: [],
	...p,
});

export const BAILLERESSE = personne({
	id: 7,
	nom: 'Claire MERCIER',
	lien: 'bailleur',
	lien_libelle: 'Copropriétaire bailleur',
	courriel: 'claire.mercier@exemple.test',
	autres_lots: ['Cave (lot\u00a0412)'],
});
//  Son conjoint, inscrit lui aussi : copropriétaire du même lot.
export const CONJOINT_COPRO = personne({
	id: 11,
	nom: 'Marc PERRIN',
	lien: 'bailleur',
	lien_libelle: 'Copropriétaire bailleur',
});
//  Le locataire n'a pas de compte : le bail est tout ce qu'on en sait.
const LOCATAIRE = personne({
	nom: 'Paul ROUSSEL',
	lien: 'locataire',
	lien_libelle: 'Locataire',
	courriel: 'paul.roussel@exemple.test',
	telephone: '06 00 00 00 01',
	source: 'bail',
	fiche_sans_compte: 'bail-3',
});
//  Sa conjointe s'est inscrite : liée au lot, absente du bail, qui ne porte qu'un nom.
const CONJOINTE = personne({
	id: 9,
	nom: 'Alice PERRIN',
	lien: 'locataire',
	lien_libelle: 'Locataire',
	courriel: 'alice.perrin@exemple.test',
});

const BAIL: FicheLot['baux'][number] = {
	id: 3,
	lot_id: 12,
	bailleur_id: 7,
	locataire_id: null,
	locataire_nom: 'ROUSSEL',
	locataire_prenom: 'Paul',
	locataire_nom_affiche: 'Paul ROUSSEL',
	locataire_cle: 'nom:paul roussel',
	locataire_email: 'paul.roussel@exemple.test',
	locataire_telephone: '06 00 00 00 01',
	date_entree: '2026-03-01',
	date_entree_connue: true,
	date_sortie_prevue: null,
	date_sortie_reelle: null,
	statut: 'actif',
	notes: null,
	cree_le: '2026-03-01T09:00:00',
	mis_a_jour_le: '2026-03-01T09:00:00',
	objets: [],
	lot_nom: 'Logement (lot\u00a0214)',
	statut_libelle: 'En cours',
	bailleur: BAILLERESSE,
	locataire: LOCATAIRE,
};

const BADGE: FicheLot['acces'][number] = {
	id: 42,
	code: 'V-0042',
	statut: 'actif',
	chez_locataire: false,
	locataire_nom: null,
	bail_id: null,
	lot_id: 12,
	perimetre_cible: ['bat:1'],
	perimetre_libelle: 'Bât. 1',
	lot_libelle: 'Logement (lot\u00a0214)',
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
	porteurs: [BAILLERESSE],
	porteur_id: 7,
	porteur_rang: 0,
	porteur_cle: 'compte:1',
	porteur_sans_compte: false,
	prestataire_id: null,
	modifie_le: null,
	modifie_par_nom: null,
	exception_cs: false,
	commentaire: 'Remis en main propre',
	note_occupant: null,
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
	lot_nom: 'Logement (lot\u00a0214)',
	auteur: BAILLERESSE,
	cree_le: '2026-10-02T08:00:00',
	ferme_le: null,
};

export const A_VERIFIER: FicheLot['a_verifier'][number] = {
	code: 'bail_sans_compte',
	gravite: 'information',
	message: 'Le locataire du bail en cours n’a pas de compte.',
	lots: ['214'],
	objets: [],
};

export const FICHE_PERSONNE: FichePersonne = {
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
			occupants: [LOCATAIRE, CONJOINTE],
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
	commandes: [
		{
			id: 31,
			type_libelle: 'Vigik',
			quantite: 1,
			lot_nom: 'Logement (lot\u00a0214)',
			cree_le: '2026-12-16T09:00:00',
			etape: 'affectation',
			rang: 2,
			total: 5,
		},
	],
	demande_profil_en_attente: false,
	a_verifier: [A_VERIFIER],
};

/** Le copropriétaire que seul le fichier des lots nomme, son logement loué à Paul. */
const COPRO_DU_FICHIER = personne({
	nom: 'Odile ZELLER',
	lien: 'propriétaire',
	lien_libelle: 'Copropriétaire',
	source: 'fichier',
	fiche_sans_compte: 'fichier-12',
	autres_lots: ['Cave (lot\u00a0330)'],
});

/** La fiche de Paul, sans compte : sur elle, son nom ne renvoie pas à lui-même. */
export const FICHE_SANS_COMPTE: FicheSansCompte = {
	reference: 'bail-3',
	nom_affiche: 'Paul ROUSSEL',
	liens_libelles: ['Locataire'],
	sources: ['bail'],
	courriels: ['paul.roussel@exemple.test'],
	telephones: ['06 00 00 00 01', '06 00 00 00 09'],
	comptes_du_meme_nom: [personne({ id: 9, nom: 'Paul ROUSSEL' })],
	avertissement: null,
	lots: [
		{
			...LOGEMENT,
			type_lien: 'locataire',
			type_lien_libelle: 'Locataire',
			occupants: [{ ...LOCATAIRE, fiche_sans_compte: null }],
			coproprietaires: [COPRO_DU_FICHIER],
		},
	],
	baux: [{ ...BAIL, locataire: { ...LOCATAIRE, fiche_sans_compte: null } }],
	acces: [],
	a_verifier: [A_VERIFIER],
};

export const FICHE_LOT: FicheLot = {
	lot: LOGEMENT,
	personnes: [BAILLERESSE, LOCATAIRE],
	baux: [BAIL],
	mandats: [],
	ventes: [],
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
			liens: ['Logement (lot\u00a0214)', 'Cave (lot\u00a0412)'],
			sans_compte: false,
			fiche_sans_compte: null,
			compte_ouvert: true,
			attend_son_entree: false,
			nb_a_verifier: 1,

			rang_coproprietaire: null,
			coproprietaire: '',
		},
		{
			type: 'lot',
			id: 12,
			titre: 'Paul ROUSSEL',
			sous_titre: 'Sans compte',
			liens: ['Locataire — Logement (lot\u00a0214)'],
			sans_compte: true,
			fiche_sans_compte: 'bail-3',
			compte_ouvert: false,
			attend_son_entree: false,
			nb_a_verifier: 0,

			rang_coproprietaire: null,
			coproprietaire: '',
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
export async function simulerFiches(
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
		if (chemin === '/api/plan/niveaux') return [];
		if (chemin === '/api/admin/fiches/personnes/7') return FICHE_PERSONNE;
		if (chemin === '/api/admin/fiches/lots/12') return FICHE_LOT;
		if (chemin === '/api/admin/fiches/sans-compte/bail-3') return FICHE_SANS_COMPTE;
		return undefined;
	});
	return recherches;
}
