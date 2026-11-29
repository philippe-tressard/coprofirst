//  Les TV de la personne connectée (#3182) — `routers/televisions.py`.
//  Le profil confirme le code court qu'affiche sa TV, liste ses TV et les retire.
//  La TV elle-même (app Apple TV) génère son client du contrat publié : elle demande
//  son code, relève son jeton (portée « tv ») et lit ce que le compte voit.
import { api } from './client';

/**  Une TV de la personne — jamais son jeton. */
export interface Television {
	id: number;
	nom: string;
	cree_le: string;
	/**  La dernière lecture — `null` tant qu'elle n'a rien lu. */
	vu_le: string | null;
	/**  Sans lecture d'ici là, elle se retire seule. */
	expire_le: string;
}

export interface TelevisionConfirmee {
	nom: string;
}

export const televisions = {
	lister: () => api.get<Television[]>('/televisions'),
	/**  Le code court que la TV affiche, et le nom qu'on lui donne. */
	appairer: (corps: { code_court: string; nom: string }) =>
		api.post<TelevisionConfirmee>('/televisions', corps),
	retirer: (id: number) => api.delete(`/televisions/${id}`),
};
