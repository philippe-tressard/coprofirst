//  Le domaine **Ventes de lots** (#4129) : le conseil enregistre une vente depuis la fiche du
//  lot, et l'annule — `routers/admin/ventes.py`. Le récapitulatif arrive en phrases, dans la
//  langue du lecteur : l'écran ne redit aucune règle, il montre ce que le serveur fera.
import { api } from './client';

/** Un compte choisi, ou un nom. Une société n'a pas de prénom. */
export interface AcheteurSaisi {
	compte_id: number | null;
	nom: string | null;
	prenom: string | null;
}

/** Ce que devient un vendeur qui n'a plus de lot. */
export type DevenirVendeur = 'parti' | 'locataire' | 'garde';

export interface SaisieVente {
	lot_ids: number[];
	date_vente: string;
	vendeur_ids: number[];
	acheteurs: AcheteurSaisi[];
	/** Le rang, dans `acheteurs`, de celui qui reprend les baux. */
	bailleur: number | null;
	devenirs: { compte_id: number; devenir: DevenirVendeur }[];
	badges: { type_acces: 'vigik' | 'telecommande'; objet_id: number; rendu: boolean }[];
	/** `fin` : ce compte gérait ou aidait pour le vendeur, son accès s'arrête. */
	acces: { lien_id: number; fin: boolean }[];
}

export interface CoproprietaireDuLot {
	compte_id: number;
	nom: string;
	pour_autrui: boolean;
}

/** Un lot que la même vente peut emporter, et qui le possède. */
export interface LotAVendre {
	id: number;
	nom_du_lot: string;
	/** `pour_autrui` : un aidant ou un gestionnaire, qui ne vend que si le conseil le coche. */
	coproprietaires: CoproprietaireDuLot[];
}

/** Ce que la vente va faire. `pret` : tout est répondu, et rien ne l'empêche. */
export interface ApercuVente {
	blocages: string[];
	avertissements: string[];
	vendeurs: {
		compte_id: number;
		nom: string;
		autres_lots: string[];
		sans_lot: boolean;
		devenir: DevenirVendeur;
	}[];
	demander_bailleur: boolean;
	/** Des badges du vendeur qui ne sont pas ceux des lots vendus : les a-t-il rendus ? */
	badges_ailleurs: {
		type_acces: 'vigik' | 'telecommande';
		objet_id: number;
		libelle: string;
		vendeur: string;
		rendu: boolean | null;
	}[];
	/** Des comptes qui gèrent ou aident sur un lot vendu : pour le vendeur ? */
	acces_a_dire: { lien_id: number; nom: string; lot: string; fin: boolean | null }[];
	changements: string[];
	inchange: string[];
	a_reprendre: string[];
	prevenus: string[];
	pret: boolean;
	/** Renvoyée à l'enregistrement : si le lot a changé depuis, rien n'est écrit. */
	empreinte: string;
}

/** Une vente, sur la fiche d'un lot. Les noms s'effacent au bout de deux ans. */
/** Noté par son nom, tel qu'affiché et tel que saisi. */
export interface AcheteurSansCompte {
	id: number;
	nom: string;
	nom_note: string;
	prenom_note: string | null;
}

export interface VenteFiche {
	id: number;
	date_vente: string;
	lots: string[];
	vendeurs: string[];
	acheteurs: string[];
	a_reprendre: string[];
	annulable: boolean;
	motif: string | null;
	/** Les acheteurs notés par leur nom, dont le compte n'est pas reconnu. */
	sans_compte: AcheteurSansCompte[];
	/** Ce que le conseil leur remet. `null` avec `sans_compte` : l'adresse de contact manque. */
	a_remettre: { fr: string; en: string } | null;
}

export const ventes = {
	/** Ce lot, puis les autres lots de ses copropriétaires. */
	lots: (lotId: number) => api.get<LotAVendre[]>(`/admin/ventes/lots/${lotId}`),
	/** Tout ce que la vente changerait — n'écrit rien. */
	apercu: (saisie: SaisieVente) => api.post<ApercuVente>('/admin/ventes/apercu', saisie),
	enregistrer: (saisie: SaisieVente, empreinte: string) =>
		api.post<{ id: number }>('/admin/ventes', { ...saisie, empreinte }),
	/** Ce compte est l'acheteur noté : il reçoit ses lots, le nom s'efface. */
	confirmerAcheteur: (id: number, partieId: number, compteId: number) =>
		api.post<void>(`/admin/ventes/${id}/acheteurs/${partieId}`, { compte_id: compteId }),
	/** Son nom, corrigé ou effacé (`null`) à sa demande. */
	corrigerNomAcheteur: (
		id: number,
		partieId: number,
		nom: { nom: string | null; prenom: string | null },
	) => api.patch<void>(`/admin/ventes/${id}/acheteurs/${partieId}`, nom),
	annuler: (id: number) => api.post<void>(`/admin/ventes/${id}/annuler`, {}),
};
