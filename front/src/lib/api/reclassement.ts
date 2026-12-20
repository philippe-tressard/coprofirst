//  Le RECLASSEMENT d'un dossier Bug en dossier de la copropriété (#3733, spec §6) : la
//  proposition de l'éditeur, servie à l'auteur seul, et sa décision. La règle vit au
//  serveur (`utils/remontees_bug/reclassement`) ; l'écran ne fait que la montrer.
//
//  Module à part, comme l'agenda (#3164) : `index.ts` et `types.ts` touchent leur
//  plafond de 500 lignes, et le reclassement a sa route et son type.
import { api } from './client';
import type { Lecture } from './lectures';
import type { Ticket } from './types';

/**  `GET /tickets/{id}/reclassement` : la catégorie proposée, son libellé dans la langue
 *   du lecteur, et la pastille de qui lira le dossier reclassé. */
export interface PropositionReclassement {
	categorie: string;
	libelle: string;
	lecture: Lecture;
}

export const reclassement = {
	/** La proposition à trancher — `null` hors de l'auteur, ou s'il n'y en a pas. */
	get: (id: number) => api.get<PropositionReclassement | null>(`/tickets/${id}/reclassement`),
	/** Accepter reclasse le dossier ; refuser le garde privé et le clôt. Rend le dossier. */
	decider: (id: number, accepter: boolean) =>
		api.post<Ticket>(`/tickets/${id}/reclassement`, { accepter }),
};
