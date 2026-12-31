//  Le domaine **Fiches du conseil** (#3780) : la fiche d'une personne ou d'un lot,
//  et la recherche à filtres combinés qui y mène — `routers/admin/fiches*.py`.
//
//  Réservé au conseil syndical et à l'administrateur, sauf `maFiche` : la sienne, à chacun
//  (#4026, `routers/ma_fiche.py`). Les types COMPOSENT ceux des
//  lectures existantes (`MonLot`, `Bail`, `AccesAdmin`, `Delegation`,
//  `ConstatPatrimoine`), comme les schémas du serveur composent les leurs : une
//  fiche ne redéclare ni un lot ni un bail.
import { api, BASE } from './client';
import type { AccesAdmin, PersonneExterieure } from './acces';
import type { Bail } from './bailleur';
import type { EtapeDemande } from './demandes-acces';
import type { ConstatPatrimoine } from './etat-descriptif';
import type { MonLot } from './patrimoine';
import type { Delegation } from './types-administration';
import type { VenteFiche } from './ventes';

/** Quelqu'un que la fiche NOMME — `PersonneLiee`. `id` nul : sans compte, voir `fiche_sans_compte`. */
export interface PersonneLiee {
	id: number | null;
	nom: string;
	/** Le lien au lot, le rôle dans un bail ou un mandat — un code ; son libellé est servi. */
	lien: string | null;
	lien_libelle: string;
	courriel: string | null;
	telephone: string | null;
	/** D'où vient ce qu'on en sait quand elle n'a pas de compte : le bail, ou le fichier des lots. */
	source: 'bail' | 'fichier' | null;
	/** La référence de SA fiche quand elle n'a pas de compte — jamais son nom ; nulle sur la
	 *  fiche même qu'on lit, et pour le locataire d'un bail terminé. */
	fiche_sans_compte: string | null;
	/** Sur la fiche d'un lot : les AUTRES lots de cette personne, nommés. */
	autres_lots: string[];
}

/** Le compte d'une personne — `CompteFiche`, une liste écrite de champs. */
export interface CompteFiche {
	id: number;
	prenom: string;
	nom: string;
	nom_affiche: string;
	email: string;
	telephone: string | null;
	photo_url: string | null;
	societe: string | null;
	fonction: string | null;
	statut: string;
	statut_libelle: string;
	roles: string[];
	roles_libelles: string[];
	actif: boolean;
	email_verifie: boolean;
	fermeture_compte: string | null;
	compte_ferme_le: string | null;
	cree_le: string;
	derniere_connexion: string | null;
	batiment_nom: string | null;
	etage_libelle: string;
	langue: string | null;
	nom_proprietaire: string | null;
	communaute_exclusion: 'definitif' | 'probatoire' | null;
	communaute_exclu_jusqu_au: string | null;
}

/** Un lot de la personne : son lien en clair, qui l'occupe en location (bail en cours, comptes locataires), et —
 *  quand il n'est pas à elle seule — à qui il est, elle comprise. */
export interface LotDeLaPersonne extends MonLot {
	type_lien_libelle: string;
	occupants: PersonneLiee[];
	coproprietaires: PersonneLiee[];
}

/** Un bail situé — `BailFiche` : le lot nommé et ses deux parties. */
export interface BailFiche extends Bail {
	lot_nom: string;
	statut_libelle: string;
	bailleur: PersonneLiee;
	locataire: PersonneLiee;
}

export interface MandatFiche {
	id: number;
	lot_id: number;
	lot_nom: string;
	mandataire: PersonneLiee;
	bailleur: PersonneLiee;
	type_mandat: string;
	date_debut: string;
	date_fin: string | null;
	actif: boolean;
}

export interface DelegationFiche extends Delegation {
	statut_libelle: string;
}

/** Un badge ou une télécommande sur la fiche : la vue du conseil, et son type. */
export interface AccesFiche extends AccesAdmin {
	type_acces: 'vigik' | 'telecommande';
	/** Ses porteurs qui ont un compte — vide : `porteur_nom` dit le reste (stock, fichier…). */
	porteurs: PersonneLiee[];
	type_libelle: string;
	statut_libelle: string;
}

export interface AffaireFiche {
	id: number;
	numero: string;
	titre: string;
	statut: string;
	etat_libelle: string;
	close: boolean;
	lot_id: number | null;
	lot_nom: string | null;
	auteur: PersonneLiee;
	cree_le: string;
	/** Quand le dossier s'est clos — `null` tant qu'il est ouvert. */
	ferme_le: string | null;
}

export interface DocumentFiche {
	id: number;
	titre: string;
	publie_le: string;
}

export interface CommandeFiche {
	id: number;
	type_libelle: string;
	quantite: number;
	lot_nom: string;
	cree_le: string;
	/** L'étape à faire (#4370), son rang et leur nombre : « étape 2 sur 6 ». */
	etape: EtapeDemande | null;
	rang: number;
	total: number;
}

/** Un sondage voté, une idée ou une annonce : son titre, sa date, le lien SERVI qui l'ouvre. */
export interface ElementParticipation {
	id: number;
	titre: string;
	/** Le dernier vote pour un sondage ; la publication pour une idée ou une annonce. */
	date: string;
	lien: string;
}

/** Ce que la personne a voté ou publié — jamais le sens d'un vote, que le serveur ne lit pas. */
export interface Participation {
	sondages_votes: number;
	idees: number;
	annonces: number;
	sondages: ElementParticipation[];
	liste_idees: ElementParticipation[];
	liste_annonces: ElementParticipation[];
}

export interface FichePersonne {
	compte: CompteFiche;
	lots: LotDeLaPersonne[];
	baux: BailFiche[];
	mandats: MandatFiche[];
	delegations: DelegationFiche[];
	acces: AccesFiche[];
	affaires: AffaireFiche[];
	participation: Participation;
	commandes: CommandeFiche[];
	demande_profil_en_attente: boolean;
	a_verifier: ConstatPatrimoine[];
}

/** Quelqu'un d'autre sur MA fiche : son nom, et rien de plus — `PersonneNommee` (#4026). */
export type PersonneNommee = Pick<PersonneLiee, 'nom'>;

export type LotDeMaFiche = Pick<
	LotDeLaPersonne,
	| 'id'
	| 'nom_du_lot'
	| 'libelle_type_complet'
	| 'batiment_situation'
	| 'etage_libelle_complet'
	| 'type_lien'
	| 'type_lien_libelle'
> & { occupants: PersonneNommee[]; coproprietaires: PersonneNommee[] };

export type BailDeMaFiche = Pick<
	BailFiche,
	| 'id'
	| 'lot_id'
	| 'lot_nom'
	| 'statut'
	| 'statut_libelle'
	| 'date_entree'
	| 'date_entree_connue'
	| 'date_sortie_prevue'
	| 'date_sortie_reelle'
	/** Au bailleur seul — `null` pour le locataire. */
	| 'notes'
> & {
	bailleur: PersonneNommee;
	locataire: PersonneNommee;
	objets: Omit<BailFiche['objets'][number], 'notes'>[];
};

export type MandatDeMaFiche = Pick<
	MandatFiche,
	'id' | 'lot_id' | 'lot_nom' | 'date_debut' | 'date_fin' | 'actif'
> & { mandataire: PersonneNommee; bailleur: PersonneNommee };

export type DelegationDeMaFiche = Pick<
	DelegationFiche,
	'id' | 'mandant_nom' | 'aidant_nom' | 'date_debut' | 'date_fin' | 'statut_libelle'
>;

export type AccesDeMaFiche = Pick<
	AccesFiche,
	| 'id'
	| 'code'
	| 'type_acces'
	| 'type_libelle'
	| 'lot_id'
	| 'lot_libelle'
	| 'statut'
	| 'statut_libelle'
	| 'perimetre_libelle'
	| 'porteur_nom'
	| 'chez_locataire'
	| 'locataire_nom'
	| 'note_occupant'
> & {
	porteurs: PersonneNommee[];
	personne_exterieure: Pick<PersonneExterieure, 'fonction' | 'nom'> | null;
};

export type AffaireDeMaFiche = Pick<
	AffaireFiche,
	'id' | 'numero' | 'titre' | 'etat_libelle' | 'close' | 'lot_nom' | 'cree_le' | 'ferme_le'
> & { auteur: PersonneNommee };

/** La fiche qu'une personne lit d'elle-même — `MaFiche` : sans « À vérifier », sans ce que le
 *  conseil se dit, sans les coordonnées des autres. */
export interface MaFiche extends Pick<
	FichePersonne,
	'compte' | 'participation' | 'commandes' | 'demande_profil_en_attente'
> {
	lots: LotDeMaFiche[];
	baux: BailDeMaFiche[];
	mandats: MandatDeMaFiche[];
	delegations: DelegationDeMaFiche[];
	acces: AccesDeMaFiche[];
	affaires: AffaireDeMaFiche[];
}

/** Une personne SANS compte : ce que ses baux et le fichier des lots en disent. */
export interface FicheSansCompte {
	reference: string;
	nom_affiche: string;
	liens_libelles: string[];
	sources: ('bail' | 'fichier')[];
	/** Toutes celles de ses baux en cours : deux homonymes partagent la fiche. */
	courriels: string[];
	telephones: string[];
	/** La même personne, ou un homonyme : le nom seul ne le prouve pas. */
	comptes_du_meme_nom: PersonneLiee[];
	avertissement: string | null;
	lots: LotDeLaPersonne[];
	baux: BailFiche[];
	acces: AccesFiche[];
	a_verifier: ConstatPatrimoine[];
}

export interface FicheLot {
	lot: MonLot;
	personnes: PersonneLiee[];
	baux: BailFiche[];
	mandats: MandatFiche[];
	ventes: VenteFiche[];
	acces: AccesFiche[];
	affaires: AffaireFiche[];
	documents: DocumentFiche[];
	a_verifier: ConstatPatrimoine[];
}

/** Une ligne de la recherche. Une personne SANS compte mène à `fiche_sans_compte`. */
export interface LigneRecherche {
	type: 'personne' | 'lot';
	id: number;
	titre: string;
	sous_titre: string;
	liens: string[];
	sans_compte: boolean;
	fiche_sans_compte: string | null;
	/** Une personne : son compte est ouvert — ni fermé, ni en attente, ni technique. */
	compte_ouvert: boolean;
	/** Sans compte : ses lots attendent le départ du locataire précédent — pas encore de badge. */
	attend_son_entree: boolean;
	nb_a_verifier: number;
	/** Un lot : le rang de son copropriétaire, par nom puis prénom — `null` sans copropriétaire
	 *  connu. On trie sur ce nombre, jamais sur le nom (#3883). */
	rang_coproprietaire: number | null;
	/** Ce copropriétaire tel que `liens` l'écrit ; vide sans copropriétaire connu. */
	coproprietaire: string;
}

export interface ChoixFiltre {
	valeur: string;
	libelle: string;
}

export interface ResultatRecherche {
	lignes: LigneRecherche[];
	filtres: { batiments: ChoixFiltre[]; etages: ChoixFiltre[]; natures: ChoixFiltre[] };
}

/** Ce que la recherche filtre — les noms des paramètres de la route, et de l'adresse. */
export interface CriteresFiches {
	objet: 'personnes' | 'lots';
	batiment?: string;
	etage?: string;
	nature?: string;
	lien?: string;
	bail?: string;
	badge?: string;
	a_verifier?: string;
}

function requete(criteres: CriteresFiches): string {
	const params = new URLSearchParams();
	for (const [cle, valeur] of Object.entries(criteres)) {
		if (valeur) params.set(cle, valeur);
	}
	return params.toString();
}

export const fiches = {
	rechercher: (criteres: CriteresFiches) =>
		api.get<ResultatRecherche>(`/admin/fiches/recherche?${requete(criteres)}`),
	personne: (id: number) => api.get<FichePersonne>(`/admin/fiches/personnes/${id}`),
	sansCompte: (reference: string) =>
		api.get<FicheSansCompte>(`/admin/fiches/sans-compte/${reference}`),
	lot: (id: number) => api.get<FicheLot>(`/admin/fiches/lots/${id}`),
	/** La sienne : le serveur la choisit par la session, l'appel ne désigne personne. */
	maFiche: () => api.get<MaFiche>('/ma-fiche'),
	//  🔗 Des ADRESSES : le lien les garde, et son clic passe par `#lib/ouverture-pdf`,
	//  qui montre l'attente puis ouvre le PDF (#4099).
	urlPdfPersonne: (id: number) => `${BASE}/admin/fiches/personnes/${id}/pdf`,
	urlPdfSansCompte: (reference: string) => `${BASE}/admin/fiches/sans-compte/${reference}/pdf`,
	urlPdfLot: (id: number) => `${BASE}/admin/fiches/lots/${id}/pdf`,
	urlPdfMaFiche: () => `${BASE}/ma-fiche/pdf`,
};
