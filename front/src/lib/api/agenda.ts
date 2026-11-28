//  L'AGENDA d'une affaire datée (#3164) — son rendez-vous, et les pages de saisie des
//  agendas en ligne. Ce qui part est décidé par le serveur (`utils/rendez_vous`) ;
//  le menu « Partager » (`MenuPartage`) ne fait qu'ouvrir une adresse.
//
//  Module à part (#3164) : `index.ts` et `types.ts` touchaient leur plafond de
//  500 lignes, et l'agenda est une notion qui a sa route, son fichier et son type.
import { api, BASE } from './client';

/**  `GET /tickets/{id}/agenda` (`utils/rendez_vous.AgendaServi`) : dates en UTC
 *   naïf, comme en base ; description vide pour une affaire réservée au conseil. */
export interface AgendaAffaire {
	titre: string;
	debut: string;
	fin: string;
	lieu: string;
	description: string;
	lien: string;
	liens: { google: string; outlook: string; microsoft365: string; yahoo: string };
}

export const agenda = {
	/** 📅 Le rendez-vous et ses liens en ligne. */
	get: (id: number) => api.get<AgendaAffaire>(`/tickets/${id}/agenda`),
	/** 📅 Le fichier `.ics` : une NAVIGATION (Safari l'ouvre dans Calendrier), pas un appel. */
	icsUrl: (id: number) => `${BASE}/tickets/${id}/agenda.ics`,
};
