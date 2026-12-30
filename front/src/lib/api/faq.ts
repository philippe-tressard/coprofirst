//  La FAQ — ce que le serveur RENVOIE (`routers/faq.py`), et le client qui l'appelle. Sorti
//  d'`index.ts`, qui touchait les 500 lignes (#4362).
import { api } from './client';

/**  Une entrée de la FAQ — `FaqItemRead` (`routers/faq.py`). */
export interface EntreeFaq {
	id: number;
	categorie: string;
	question: string;
	reponse: string;
	/** La réponse telle qu'elle s'écrit, `{prix_vigik}` compris (#4370) — au conseil seul. */
	reponse_source?: string | null;
	ordre: number;
	/** Toujours vrai dans `list` ; `listAll` (CS/admin) rend aussi les inactives. */
	actif: boolean;
	cree_le: string;
	mis_a_jour_le: string;
	/** Le libellé affiché de la catégorie — `faq_categories.libelle_categorie_faq` (#2506). */
	categorie_libelle: string;
}

/**  `GET /faq/gestes` — ce que CE lecteur peut faire de la FAQ (`GestesFaq`, #2654). */
export interface GestesFaq {
	peut_rediger: boolean;
}

export const faq = {
	list: () => api.get<EntreeFaq[]>('/faq'),
	listAll: () => api.get<EntreeFaq[]>('/faq/all'),
	gestes: () => api.get<GestesFaq>('/faq/gestes'),
	categories: () => api.get<string[]>('/faq/categories'),
	create: (data: unknown) => api.post<EntreeFaq>('/faq', data),
	update: (id: number, data: unknown) => api.patch<EntreeFaq>(`/faq/${id}`, data),
	reorder: (data: { id: number; ordre: number }[]) => api.patch<void>('/faq/reorder', data),
	renameCategory: (old_name: string, new_name: string) =>
		api.patch<{ count: number; new_name: string }>('/faq/categories/rename', {
			old_name,
			new_name,
		}),
	delete: (id: number) => api.delete(`/faq/${id}`),
};
