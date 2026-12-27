/**
 * Admin › Copropriété › Lots — constats, re-dérivation, périmètres posés à la main
 * (`routers/lots_admin.py`, #2216). La liste des lots est `lots.tous()`, qui rend
 * déjà leur désignation : ce client n'en rend pas une seconde.
 */
import { api } from './client';
import type { ConstatPatrimoine } from './etat-descriptif';

export type RelationLotPerimetre = 'situe_dans' | 'desservi_par';

/** Une clé de charges et ce que le conseil en règle — `CleRead` (`routers/lots_admin.py`, #2252). */
export interface CleDeChargesReglee {
	id: number;
	code: string;
	libelle: string;
	denominateur: number;
	description: string | null;
	/** Faux : le syndic ne l'appelle pas en ce moment. */
	appelee: boolean;
	/** Son libellé sur l'appel de fonds. */
	libelle_syndic: string | null;
}

export const lotsAdmin = {
	constats: () => api.get<ConstatPatrimoine[]>('/lots/admin/constats'),
	rederiver: () => api.post<{ modifies: number }>('/lots/admin/rederiver', {}),
	poserPerimetre: (lotId: number, perimetreId: number, relation: RelationLotPerimetre) =>
		api.post<{ ok: boolean }>(`/lots/admin/${lotId}/perimetres`, {
			perimetre_id: perimetreId,
			relation,
		}),
	retirerPerimetre: (lotId: number, perimetreId: number, relation: RelationLotPerimetre) =>
		api.delete(`/lots/admin/${lotId}/perimetres/${perimetreId}/${relation}`),
	/** La porte ou la place d'un lot, corrigée à la main (#3860) ; vide l'efface. */
	corrigerPorte: (lotId: number, numeroUsage: string) =>
		api.patch<{ numero_usage: string | null; nom_du_lot: string }>(`/lots/admin/${lotId}/porte`, {
			numero_usage: numeroUsage,
		}),
	/** L'étage d'un lot, corrigé à la main (#4217) : 0 = rez-de-chaussée, `null` l'efface. */
	corrigerEtage: (lotId: number, etage: number | null) =>
		api.patch<{ etage: number | null; etage_libelle: string; etage_libelle_complet: string }>(
			`/lots/admin/${lotId}/etage`,
			{ etage },
		),
	/** Le nom que les résidents emploient (#3959) ; vide l'efface. Rend le nom recomposé. */
	nommer: (lotId: number, nomCourant: string) =>
		api.patch<{ nom_courant: string | null; nom_du_lot: string }>(
			`/lots/admin/${lotId}/nom-courant`,
			{ nom_courant: nomCourant },
		),
	cles: () => api.get<CleDeChargesReglee[]>('/lots/admin/cles'),
	reglerCle: (
		id: number,
		champs: Partial<Pick<CleDeChargesReglee, 'appelee' | 'libelle_syndic'>>,
	) => api.patch<CleDeChargesReglee>(`/lots/admin/cles/${id}`, champs),
};
