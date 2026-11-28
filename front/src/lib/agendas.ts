/**
 * Les agendas où ajouter une affaire datée (#3164) — lequel par défaut, et les autres.
 *
 * Arbitré le 28/11/2026 (maquette H) : par défaut l'agenda de l'APPAREIL, les autres au
 * choix. Ce qui part est décidé par le serveur (`utils/rendez_vous`) : ce module ne
 * choisit qu'une adresse.
 *
 * - **Apple** (iPhone, iPad, Mac) : le fichier `.ics`, que Safari ouvre dans Calendrier
 *   (constaté sur le simulateur iPhone le 28/11/2026 : titre, lieu, heure de Paris,
 *   notes, lien, « Ajouter »).
 * - **Android** : Google Agenda, par sa page de saisie — un `.ics` téléchargé n'y ouvre
 *   pas toujours l'agenda.
 * - **Ailleurs** (Windows, Linux) : le fichier `.ics`, que le navigateur TÉLÉCHARGE et que
 *   l'agenda du poste ouvre. Le libellé ne promet donc pas Outlook.
 *
 * Fonctions PURES, qui reçoivent ce qu'elles lisent (`appareil.ts`, même forme).
 */
import { estAppareilApple, type LectureNavigateur } from '#lib/appareil.ts';
import type { AgendaAffaire } from '#lib/api/index.ts';

export type CleAgenda = 'ics' | keyof AgendaAffaire['liens'];

export interface Agenda {
	cle: CleAgenda;
	libelle: string;
	/** Ce qui précise l'entrée : l'appareil, ou ce qu'est un fichier .ics. */
	sous?: string;
}

/** Tous les agendas proposés, dans l'ordre de la liste « Autre agenda… ». */
export const AGENDAS: readonly Agenda[] = [
	{ cle: 'google', libelle: 'Google Agenda' },
	{ cle: 'outlook', libelle: 'Outlook.com' },
	{ cle: 'microsoft365', libelle: 'Outlook — Microsoft 365' },
	{ cle: 'yahoo', libelle: 'Yahoo Agenda' },
	{ cle: 'ics', libelle: 'Fichier .ics', sous: 'tout autre agenda' },
];

/** L'agenda de l'appareil qui ouvre le site. */
export function agendaParDefaut(nav: LectureNavigateur): Agenda {
	if (estAppareilApple(nav)) {
		const sous = /iPad/.test(nav.userAgent) || /Macintosh/.test(nav.userAgent) ? 'iPad' : 'iPhone';
		return { cle: 'ics', libelle: 'Calendrier', sous };
	}
	//  Safari seul ouvre le fichier dans Calendrier ; Chrome et Firefox le TÉLÉCHARGENT,
	//  comme sous Windows : le libellé ne promet alors rien de plus.
	if (/Macintosh/.test(nav.userAgent) && estSafari(nav.userAgent))
		return { cle: 'ics', libelle: 'Calendrier', sous: 'Mac' };
	if (/Android/.test(nav.userAgent))
		return { cle: 'google', libelle: 'Google Agenda', sous: 'ce téléphone' };
	return { cle: 'ics', libelle: 'mon agenda', sous: 'fichier .ics' };
}

function estSafari(agent: string): boolean {
	return /Safari\//.test(agent) && !/Chrome|Chromium|CriOS|Firefox|FxiOS|Edg\//.test(agent);
}

/**  Comment ouvrir l'adresse : le fichier dans la page — `rel="external"`, sinon le
 *   routeur de SvelteKit prendrait ce lien de même origine pour une page du site —,
 *   un agenda en ligne dans un nouvel onglet. */
export function attributsLien(cle: CleAgenda): { target: string | null; rel: string } {
	return cle === 'ics'
		? { target: null, rel: 'external' }
		: { target: '_blank', rel: 'noopener noreferrer' };
}

/** Les autres : tous, moins celui qui sert déjà par défaut. */
export function autresAgendas(defaut: Agenda): Agenda[] {
	return AGENDAS.filter((a) => a.cle !== defaut.cle);
}

/** L'adresse à ouvrir — `null` tant que les liens en ligne ne sont pas arrivés. */
export function adresseAgenda(
	cle: CleAgenda,
	ics: string,
	agenda: AgendaAffaire | null,
): string | null {
	return cle === 'ics' ? ics : (agenda?.liens[cle] ?? null);
}
