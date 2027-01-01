//  Le domaine **Locataires d'un même lot** (#4323) : le second qui se déclare, et ceux qui s'y sont
//  suivis — `routers/admin/locataires.py`. L'hypothèse et les lots en cause viennent du serveur.
import { api } from './client';

export type HypotheseLocataire = 'meme_foyer' | 'remplacement' | 'a_confirmer';

export interface LocataireDuLot {
	/** Ce qui le désigne dans les gestes. */
	ref: string;
	nom_affiche: string;
	arrive_le: string | null;
	/** Vide : il n'a pas de compte. */
	inscrit_le: string | null;
	a_valider: boolean;
	/** Ceux que son départ libère. */
	lots: string[];
}

export interface SecondLocataire {
	ancien: LocataireDuLot;
	nouveau: LocataireDuLot;
	hypothese: HypotheseLocataire;
	lots: string[];
	proprietaire: string | null;
	rattache: boolean;
	/** Valider le compte du second, qui attend, lui donne-t-il le logement ? */
	rattache_a_la_validation: boolean;
	/** Faux : un même foyer reconnu, rien n'est attendu. */
	a_decider: boolean;
	decide_le: string | null;
	decide_par: string | null;
}

export interface LocataireSuccessif {
	nom_affiche: string;
	depuis: string | null;
	jusqu_au: string | null;
	en_place: boolean;
}

export interface LocatairesDuLot {
	lot_id: number;
	lot_nom: string;
	locataires: LocataireSuccessif[];
}

const deux = (cas: SecondLocataire) => ({ ancien: cas.ancien.ref, nouveau: cas.nouveau.ref });

/** Chaque geste rend la liste à jour. */
export const locataires = {
	seconds: () => api.get<SecondLocataire[]>('/admin/seconds-locataires'),
	memeFoyer: (cas: SecondLocataire) =>
		api.post<SecondLocataire[]>('/admin/seconds-locataires/meme-foyer', deux(cas)),
	depart: (cas: SecondLocataire, parti: string, date_sortie: string) =>
		api.post<SecondLocataire[]>('/admin/seconds-locataires/depart', {
			...deux(cas),
			parti,
			date_sortie: date_sortie || null,
		}),
	successifs: () => api.get<LocatairesDuLot[]>('/admin/locataires-successifs'),
};
