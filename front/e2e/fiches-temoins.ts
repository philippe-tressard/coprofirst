/*
 *  La fiche d'une personne et celle d'un lot, telles que `GET /admin/fiches/…` les rend
 *  (#3780) : les témoins de `fiches-conseil.spec.ts`, sortis du spec pour qu'il reste sous
 *  le plafond de modularité. Ils ont le TYPE du client (`#lib/api/fiches`) : un champ que
 *  le serveur ajoute s'ajoute ici, sinon le test éprouve un écran qui n'existe pas (#3446).
 */
import type {
	FicheLot,
	FichePersonne,
	MonLot,
	PersonneLiee,
	ResultatRecherche,
} from '../src/lib/api';

export const LOGEMENT: MonLot = {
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

export const personne = (p: Partial<PersonneLiee> & { nom: string }): PersonneLiee => ({
	id: null,
	lien: null,
	lien_libelle: '',
	courriel: null,
	telephone: null,
	source: null,
	autres_lots: [],
	...p,
});

export const BAILLERESSE = personne({
	id: 7,
	nom: 'Claire MERCIER',
	lien: 'bailleur',
	lien_libelle: 'Copropriétaire bailleur',
	courriel: 'claire.mercier@exemple.test',
	autres_lots: ['Cave 412'],
});
//  Le locataire n'a pas de compte : le bail est tout ce qu'on en sait.
export const LOCATAIRE = personne({
	nom: 'Paul ROUSSEL',
	lien: 'locataire',
	lien_libelle: 'Locataire',
	courriel: 'paul.roussel@exemple.test',
	telephone: '06 00 00 00 01',
	source: 'bail',
});

export const BAIL: FicheLot['baux'][number] = {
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

export const BADGE: FicheLot['acces'][number] = {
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

export const AFFAIRE: FicheLot['affaires'][number] = {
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

export const FICHE_LOT: FicheLot = {
	lot: LOGEMENT,
	personnes: [BAILLERESSE, LOCATAIRE],
	baux: [BAIL],
	mandats: [],
	acces: [BADGE],
	affaires: [AFFAIRE],
	documents: [],
	a_verifier: [A_VERIFIER],
};

export const RECHERCHE: ResultatRecherche = {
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
