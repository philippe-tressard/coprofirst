//  Le domaine **Départs** (#4132) : les comptes que rien ne rattache plus à la copropriété —
//  `routers/admin/departs.py`. La règle, le délai et les dates viennent du serveur.
import { api } from './client';

export type EtatDepart =
	'a_prevenir' | 'prevenu' | 'non_prevenu' | 'garde' | 'ferme' | 'sans_depart';

export interface Depart {
	compte_id: number;
	nom_affiche: string;
	etat: EtatDepart;
	/** Vide : aucun départ enregistré. Ce compte ne se ferme jamais d'office. */
	depart_le: string | null;
	prevenu_le: string | null;
	ferme_prevu_le: string | null;
	ferme_le: string | null;
	motif: string | null;
	decide_par: string | null;
}

/** Chaque geste rend la liste à jour. */
export const departs = {
	lister: () => api.get<Depart[]>('/admin/departs'),
	garder: (id: number, motif: string) => api.put<Depart[]>(`/admin/departs/${id}/garde`, { motif }),
	nePlusGarder: (id: number) => api.delete<Depart[]>(`/admin/departs/${id}/garde`),
	fermer: (id: number, motif: string) =>
		api.post<Depart[]>(`/admin/departs/${id}/fermer`, { motif }),
};
