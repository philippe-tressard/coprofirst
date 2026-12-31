//  « Matériel & clés » de l'Espace CS (#4362) — `ObjetRead` et `DetentionRead`
//  (`api/app/utils/materiel/schemas.py`), servis par `routers/materiel.py`.
//
//  Chaque geste rend la fiche telle qu'elle est devenue : l'écran la remplace, il ne
//  recalcule ni ce qu'il reste, ni ce qui est en retard.
import { api, BASE } from './client';
import type { PersonneExterieureSaisie } from './acces';

export type NatureObjet = 'cle' | 'materiel' | 'consommable';
/** `epuise` : un consommable dont il ne reste rien. */
export type EtatObjet = 'epuise' | 'introuvable' | 'en_panne' | 'sorti' | 'disponible';

/** Un exemplaire hors de sa place, ou revenu : qui l'a eu, depuis quand, jusqu'à quand. */
export interface Detention {
	id: number;
	/** `inconnu` : le compte a été supprimé, ou le nom effacé par la conservation. */
	genre: 'compte' | 'prestataire' | 'exterieur' | 'inconnu';
	nom: string;
	fonction: string | null;
	telephone: string | null;
	courriel: string | null;
	/** C'est le lecteur : l'écran lui dit « Je rends ». */
	moi: boolean;
	pris_le: string;
	/** Un jour civil ; `null` : garde permanente, sans rappel. */
	retour_prevu: string | null;
	en_retard: boolean;
	rendu_le: string | null;
	perdu: boolean;
	saisi_par_nom: string | null;
	rendu_par_nom: string | null;
}

/** Une clé, un matériel ou un stock de consommables de la copropriété. */
export interface ObjetCommun {
	id: number;
	nature: NatureObjet;
	/** Ce qui est écrit sur l'étiquette : « C-04 ». */
	repere: string;
	libelle: string;
	/** D'un consommable : ce qu'il en reste, zéro compris. */
	quantite: number;
	perdus: number;
	/** Les exemplaires à leur place : ni sortis, ni perdus. */
	disponibles: number;
	etat: EtatObjet;
	/** Personne ne l'a eu sous les yeux depuis un an. */
	a_verifier: boolean;
	/** Ce que la clé ouvre — des CODES ; le lieu en clair est `ouvre_libelle`. */
	perimetre_cible: string[];
	/** SERVI ; vide quand on ne sait pas ce que la clé ouvre. */
	ouvre_libelle: string;
	rangement: string;
	/** Le périmètre où il se range — des CODES ; le lieu en clair est `rangement_lieu`. */
	rangement_perimetre: string[];
	/** SERVI ; vide quand le périmètre du rangement n'est pas précisé. */
	rangement_lieu: string;
	en_panne: boolean;
	note: string | null;
	photos_urls: string[];
	vu_le: string | null;
	vu_par_nom: string | null;
	archivee: boolean;
	cree_le: string;
	/** Les exemplaires dehors, le plus ancien d'abord. */
	sorties: Detention[];
	/** Le dernier exemplaire revenu ou perdu. */
	derniere: Detention | null;
}

/** Ce qu'on corrige d'une fiche ; la nature ne change pas. */
export interface ObjetModifie {
	libelle: string;
	rangement: string;
	rangement_perimetre: string[];
	/** `null` à la création : le prochain de la série. */
	repere: string | null;
	quantite: number;
	perimetre_cible: string[];
	note: string | null;
}

export interface ObjetCree extends ObjetModifie {
	nature: NatureObjet;
	photos: string[];
}

/** « Je prends ». Sans rien dire : un exemplaire de sa place, attendu sous sept jours. */
export interface SortieObjet {
	retour_prevu?: string | null;
	sans_retour?: boolean;
	/** De main en main : l'exemplaire que quelqu'un d'autre avait. */
	detention_id?: number | null;
}

/** « Confier à… » : un compte, une entreprise du carnet OU une personne sans compte. */
export interface RemiseObjet extends SortieObjet {
	utilisateur_id?: number | null;
	prestataire_id?: number | null;
	personne_exterieure?: PersonneExterieureSaisie | null;
}

export const materiel = {
	list: () => api.get<ObjetCommun[]>('/materiel'),
	archives: () => api.get<ObjetCommun[]>('/materiel/archives'),
	historique: (id: number) => api.get<Detention[]>(`/materiel/${id}/historique`),
	create: (corps: ObjetCree) => api.post<ObjetCommun>('/materiel', corps),
	update: (id: number, corps: Partial<ObjetModifie> & { en_panne?: boolean }) =>
		api.patch<ObjetCommun>(`/materiel/${id}`, corps),
	retoucherPhotos: (id: number, geste: { ajouter?: string[]; retirer?: string[] }) =>
		api.post<ObjetCommun>(`/materiel/${id}/photos`, geste),
	archiver: (id: number, archivee: boolean) =>
		api.patch<void>(`/materiel/${id}/archivage`, { archivee }),
	remove: (id: number) => api.delete<void>(`/materiel/${id}`),
	prendre: (id: number, corps: SortieObjet = {}) =>
		api.post<ObjetCommun>(`/materiel/${id}/prendre`, corps),
	confier: (id: number, corps: RemiseObjet) =>
		api.post<ObjetCommun>(`/materiel/${id}/confier`, corps),
	rendre: (detentionId: number) => api.post<ObjetCommun>(`/materiel/prets/${detentionId}/rendre`),
	changerRetour: (detentionId: number, retour_prevu: string | null) =>
		api.patch<ObjetCommun>(`/materiel/prets/${detentionId}`, { retour_prevu }),
	/** « J'en prends » : un de moins au stock d'un consommable. */
	consommer: (id: number) => api.post<ObjetCommun>(`/materiel/${id}/consommer`),
	/** `nombre` : ce qu'on AJOUTE au stock, pas le nouveau total. */
	reapprovisionner: (id: number, nombre: number) =>
		api.post<ObjetCommun>(`/materiel/${id}/reapprovisionner`, { nombre }),
	vu: (id: number) => api.post<ObjetCommun>(`/materiel/${id}/vu`),
	perdre: (id: number, detention_id: number | null = null) =>
		api.post<ObjetCommun>(`/materiel/${id}/perdre`, { detention_id }),
	retrouver: (id: number) => api.post<ObjetCommun>(`/materiel/${id}/retrouver`),
	/** Les étiquettes à découper : celles d'une fiche, d'une nature, ou toutes. */
	urlEtiquettes: (choix: { objetId?: number; nature?: string } = {}) => {
		const params = new URLSearchParams();
		if (choix.objetId) params.set('objet_id', String(choix.objetId));
		if (choix.nature) params.set('nature', choix.nature);
		const suite = params.toString();
		return `${BASE}/materiel/etiquettes.pdf${suite ? `?${suite}` : ''}`;
	},
};
