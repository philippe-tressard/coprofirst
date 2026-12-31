//  Traiter une demande de badge ou de télécommande (#4370) — `utils/demandes_acces/schemas.py`,
//  servi par `routers/acces/demandes.py` et `routers/acces/stock.py`.
//
//  Chaque geste rend la demande telle qu'elle est devenue : l'écran la remplace, il ne
//  recalcule ni l'étape suivante, ni ce qu'il reste en stock.
import { api } from './client';
import type { ApercuCanal } from './types';

export type RaisonDemande = 'perte' | 'vol' | 'supplementaire';
export type EtapeDemande = 'ancien' | 'stock' | 'affectation' | 'site' | 'remise' | 'facturation';
export type LieuRemise = 'bal_demandeur' | 'bal_bailleur' | 'main_propre';

export interface DemandeLigne {
	id: number;
	type: string;
	type_libelle: string;
	quantite: number;
	raison: RaisonDemande | null;
	/** Le commentaire du demandeur, que lui et le conseil lisent. */
	commentaire: string | null;
	statut: 'en_attente' | 'acceptee' | 'refusee';
	cree_le: string;
	traite_le: string | null;
	demandeur_nom: string;
	/** Connu par son bail ou le fichier des lots : le site ne lui envoie rien. */
	sans_compte: boolean;
	/** « Appartement 214 (lot 12) » — le nom du lot, comme partout. */
	lot: string;
	batiment_situation: string | null;
	/** L'étape à faire ; `null` quand la demande est close. */
	etape: EtapeDemande | null;
	rang: number;
	total: number;
	/** L'étape à faire est le stock, et il n'en reste aucun de libre. */
	en_attente_de_stock: boolean;
}

export interface EtapeFaite {
	cle: EtapeDemande;
	/** `null` : elle reste à faire. */
	fait_le: string | null;
	fait_par: string | null;
}

/** Un badge que la personne a déjà, ou qui est à son lot. */
export interface BadgeConnu {
	id: number;
	type: string;
	type_libelle: string;
	code: string;
	statut: string;
	statut_libelle: string;
	lot: string | null;
}

/** Tout ce qu'il faut pour traiter une demande, d'une seule lecture. */
export interface DemandeDetail extends DemandeLigne {
	/** `0` : sans compte. */
	user_id: number;
	lot_id: number;
	/** Lu par le conseil seul. */
	commentaire_cs: string | null;
	/** Le conseil l'a saisie au nom du demandeur : quand, et qui ; `null` si c'est le demandeur. */
	saisie_le: string | null;
	saisie_par: string | null;
	motif_refus: string | null;
	traite_par: string | null;
	etapes: EtapeFaite[];
	peut_refuser: boolean;
	/** Sans compte, et sans badge à terminer : l'administrateur peut la supprimer. */
	peut_effacer: boolean;
	badges: BadgeConnu[];
	liste_envoyee_le: string | null;
	liste_verifiee_le: string | null;
	/** Les badges que celui-ci peut remplacer, les perdus d'abord. */
	remplacables: BadgeConnu[];
	/** Ceux qui ont été désactivés pour cette demande. */
	anciens: BadgeConnu[];
	/** Les codes libres, les plus anciens d'abord. */
	disponibles: string[];
	/** « Vigik, bât. 2 » : le stock où elle se sert. */
	stock_libelle: string;
	/** Faux : personne ne l'a compté. */
	stock_compte: boolean;
	codes: string[];
	/** Ce que le badge ouvrira. */
	ouvre: string;
	/** Le nom du site de gestion ; vide s'il n'est pas réglé. */
	site: string;
	/** Son adresse, si elle est réglée : toujours http(s). */
	site_url: string | null;
	locataire: boolean;
	proprietaire_nom: string;
	remettants: { id: number; nom: string }[];
	remis_par_id: number | null;
	remis_par_nom: string | null;
	remis_le: string | null;
	remis_lieu: LieuRemise | null;
	montant_propose_centimes: number | null;
	montant_centimes: number | null;
	/** Qui reçoit le récapitulatif : le demandeur, et son bailleur. */
	recap_a: string[];
	/** Pourquoi le courriel au syndic ne peut pas partir. */
	envoi_impossible: string | null;
}

export interface RemiseBadge {
	remis_par_id: number | null;
	remis_par_nom: string | null;
	le: string;
	lieu: LieuRemise;
}

export interface LigneStock {
	type: string;
	batiment_id: number | null;
	libelle: string;
	nombre: number;
	/** Faux : personne ne l'a compté, le nombre ne dit rien. */
	compte: boolean;
	/** Des Vigik en réserve sans bâtiment : à corriger dans la liste des badges. */
	sans_batiment: boolean;
	en_attente: number;
	bas: boolean;
}

export interface StockBadges {
	lignes: LigneStock[];
	total_vigik: number;
	a_initialiser: boolean;
	dernier_envoi_le: string | null;
}

export type MotifEcart = 'double' | 'autre_case' | 'en_stock' | 'attribue' | 'hors_service';

export interface EntreeStock {
	type: string;
	batiment_id: number | null;
	/** Un code par ligne. */
	codes: string;
}

export interface EntreeStockLue {
	type: string;
	batiment_id: number | null;
	nouveaux: string[];
	/** `precision` : la case où il est déjà écrit, la personne qui le détient, ou « perdu ». */
	ecartes: { code: string; motif: MotifEcart; precision: string }[];
}

export interface StockAjoute {
	entrees: EntreeStockLue[];
	/** `null` quand on n'a fait que vérifier. */
	stock: StockBadges | null;
}

export interface ReglagesBadges {
	prix_vigik_centimes: number | null;
	prix_telecommande_centimes: number | null;
	site_vigik: string;
	site_telecommande: string;
	stock_vigik: 'par_batiment' | 'commun';
	seuil: number;
}

/** Une de MES demandes — `CommandeSuivie` (`utils/demandes_acces/suivi.py`). */
export interface DemandeSuivie {
	id: number;
	type: string;
	type_libelle: string;
	lot: string;
	quantite: number;
	/** Mon commentaire, que le conseil lit. */
	motif: string | null;
	raison: RaisonDemande | null;
	cree_le: string;
	suivi: 'recue' | 'en_preparation' | 'remise' | 'terminee' | 'refusee';
	suivi_libelle: string;
	codes: string[];
	/** « Dans votre boîte aux lettres le…, par… » ; vide tant que rien n'est remis. */
	remise: string;
	motif_refus: string | null;
	/** Le conseil me demande de relire la liste de mes badges. */
	a_verifier: boolean;
	/** Le conseil l'a enregistrée en mon nom. */
	saisie_par_conseil: boolean;
}

/** Ce qu'une demande coûtera, et à qui. */
export interface ConditionsDemande {
	prix: { type: string; prix_centimes: number | null }[];
	facture_au_bailleur: boolean;
}

/** Le corps commun d'une demande, quel que soit celui qui la saisit. */
export interface CorpsDemande {
	lot_id: number;
	type: string;
	quantite: number;
	raison: RaisonDemande;
}

export interface NouvelleDemande extends CorpsDemande {
	motif: string | null;
}

/** Celle que le conseil saisit au nom d'un résident : son compte, ou sa fiche s'il n'en a pas. */
export type DemandeSaisie = CorpsDemande & {
	/** Lu par le conseil seul. */
	commentaire_cs: string | null;
} & ({ user_id: number } | { fiche_sans_compte: string });

/** Pour qui le conseil saisit : ses lots, et ce qu'un badge coûtera. */
export interface Demandeur {
	prix: ConditionsDemande['prix'];
	lots: {
		id: number;
		nom_du_lot: string;
		batiment_situation: string | null;
		facture_au_bailleur: boolean;
	}[];
}

const geste = (adresse: string, corps: unknown = {}) => api.post<DemandeDetail>(adresse, corps);

/** Le montant de l'aperçu, quand il est connu. */
const montantEnRequete = (centimes: number | null) =>
	centimes === null ? '' : `?montant_centimes=${centimes}`;

export const demandesAcces = {
	list: (etat: 'ouvertes' | 'closes' = 'ouvertes') =>
		api.get<DemandeLigne[]>(`/acces/demandes?etat=${etat}`),
	get: (id: number) => api.get<DemandeDetail>(`/acces/demandes/${id}`),
	demandeur: (compteId: number) => api.get<Demandeur>(`/acces/demandes/demandeurs/${compteId}`),
	/** `reference` : `fiche_sans_compte` de la recherche. */
	demandeurSansCompte: (reference: string) =>
		api.get<Demandeur>(`/acces/demandes/demandeurs-sans-compte/${reference}`),
	saisir: (demande: DemandeSaisie) => api.post<DemandeDetail>('/acces/demandes', demande),
	/** Vide : ils ne sont pas dans la liste. */
	desactiverAnciens: (id: number, objetIds: number[]) =>
		geste(`/acces/demandes/${id}/ancien`, { objet_ids: objetIds, desactive: true }),
	prendre: (id: number, codes: string[]) => geste(`/acces/demandes/${id}/codes`, { codes }),
	affecter: (id: number) => geste(`/acces/demandes/${id}/affectation`),
	programmer: (id: number) => geste(`/acces/demandes/${id}/site`),
	remettre: (id: number, remise: RemiseBadge) => geste(`/acces/demandes/${id}/remise`, remise),
	facturer: (id: number, montantCentimes: number | null, sansEnvoi: boolean) =>
		geste(`/acces/demandes/${id}/facturation`, {
			montant_centimes: montantCentimes,
			sans_envoi: sansEnvoi,
		}),
	apercuFacturation: (id: number, montantCentimes: number) =>
		api.get<ApercuCanal>(
			`/acces/demandes/${id}/facturation/apercu${montantEnRequete(montantCentimes)}`,
		),
	apercuRecap: (id: number, montantCentimes: number | null) =>
		api.get<ApercuCanal>(`/acces/demandes/${id}/recap/apercu${montantEnRequete(montantCentimes)}`),
	/** Une personne sans compte demande l'effacement de ses données. */
	supprimer: (id: number) => api.delete(`/acces/demandes/${id}`),
	refuser: (id: number, motif: string | null) => geste(`/acces/demandes/${id}/refus`, { motif }),
	envoyerSaListe: (id: number) => geste(`/acces/demandes/${id}/liste`),
	commenter: (id: number, commentaire: string | null) =>
		api.put<DemandeDetail>(`/acces/demandes/${id}/commentaire`, { commentaire }),
};

export const stockBadges = {
	get: () => api.get<StockBadges>('/acces/stock'),
	/** `verifier` : dire ce qui serait laissé de côté, sans rien enregistrer. */
	ajouter: (entrees: EntreeStock[], verifier: boolean) =>
		api.post<StockAjoute>('/acces/stock', { entrees, verifier }),
	apercu: () => api.get<ApercuCanal>('/acces/stock/apercu'),
	envoyer: () => api.post<StockBadges>('/acces/stock/envoi', {}),
	reglages: () => api.get<ReglagesBadges>('/acces/reglages'),
	regler: (reglages: ReglagesBadges) => api.put<ReglagesBadges>('/acces/reglages', reglages),
};

/** Côté résident : demander, suivre, et relire sa liste. */
export const mesDemandesAcces = {
	list: () => api.get<DemandeSuivie[]>('/acces/mes-commandes'),
	conditions: (lotId: number) =>
		api.get<ConditionsDemande>(`/acces/commandes/conditions?lot_id=${lotId}`),
	creer: (demande: NouvelleDemande) => api.post<{ id: number }>('/acces/commandes', demande),
	listeVerifiee: (id: number) =>
		api.post<DemandeSuivie>(`/acces/mes-commandes/${id}/liste-verifiee`, {}),
};
