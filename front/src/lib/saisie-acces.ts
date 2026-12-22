/**
 * La SAISIE d'un accès du parc — vierge, reprise d'une ligne, rendue en corps de requête.
 *
 * Sortie de `BadgesCopropriete` le 18/12/2026, quand le badge d'un prestataire y a
 * ajouté son champ : l'écran passait le plafond de modularité, et ces trois gestes
 * forment une notion — ce que le formulaire `FormulaireAcces` lie, et ce qui part au
 * serveur. Le type de la saisie vit ici, une fois, pour l'écran et le formulaire.
 */

import type { AccesAdmin, PersonneExterieureSaisie } from '#lib/api/acces.ts';
import { personneIncomplete, saisieDePersonne } from '#lib/personne-exterieure.ts';

/** Qui détient l'objet : un lot (ou un résident qui l'a en main), une personne
 *  extérieure à qui le lot l'a confié (#3777), ou un prestataire. */
export type Detenteur = 'lot' | 'personne' | 'prestataire';

/** Les trois détenteurs, en pastilles : sous le seuil des listes courtes (`ux-patterns` §0). */
export const DETENTEURS_ACCES = [
	{ val: 'lot', label: 'Un lot ou un résident' },
	{ val: 'personne', label: 'Une personne extérieure' },
	{ val: 'prestataire', label: 'Un prestataire' },
] as const;

export interface SaisieAcces {
	type: string;
	code: string;
	porteur_id: number | null;
	lot_id: number | null;
	/** Le prestataire qui le détient — exclusif du lot et du porteur (18/12/2026). */
	prestataire_id: number | null;
	/** Le choix de l'écran ; le serveur, lui, le lit sur `prestataire_id` et
	 *  `personne_exterieure`. */
	detenteur: Detenteur;
	/** La personne extérieure à qui le badge du lot est confié (#3777). */
	personne: PersonneExterieureSaisie;
	/** En correction : le badge en avait une — la quitter la reprend. */
	avaitPersonne: boolean;
	/** Vide = « on ne sait pas », jamais « toute la copropriété ». */
	perimetre_cible: string[];
	statut: string;
	ticket_numero: string;
	exception_cs: boolean;
	commentaire: string;
	/** Ce que le conseil dit à l'occupant — lu dans « Mes lots & accès » (21/12/2026). */
	note_occupant: string;
}

export function saisieVierge(): SaisieAcces {
	return {
		type: 'vigik',
		code: '',
		porteur_id: null,
		lot_id: null,
		prestataire_id: null,
		detenteur: 'lot',
		personne: saisieDePersonne(null),
		avaitPersonne: false,
		perimetre_cible: [],
		statut: 'actif',
		ticket_numero: '',
		exception_cs: false,
		commentaire: '',
		note_occupant: '',
	};
}

/** La saisie d'une ligne du parc, pour la corriger. */
export function saisieDepuis(a: AccesAdmin & { type: string }): SaisieAcces {
	return {
		type: a.type,
		code: a.code,
		porteur_id: a.porteur_id ?? null,
		lot_id: a.lot_id ?? null,
		prestataire_id: a.prestataire_id ?? null,
		detenteur: a.prestataire_id ? 'prestataire' : a.personne_exterieure ? 'personne' : 'lot',
		personne: saisieDePersonne(a.personne_exterieure),
		avaitPersonne: !!a.personne_exterieure,
		perimetre_cible: [...(a.perimetre_cible ?? [])],
		statut: String(a.statut),
		ticket_numero: '',
		exception_cs: a.exception_cs,
		commentaire: a.commentaire ?? '',
		note_occupant: a.note_occupant ?? '',
	};
}

/**  Le corps envoyé au serveur. En correction, `0` DÉLIE (le lot, le prestataire) ; à
 *   la création, « aucun » s'envoie vide. Le détenteur écarte les autres : un badge de
 *   prestataire part sans lot ni porteur, un badge de lot délie le prestataire, et la
 *   personne extérieure a le badge en main à la place d'un compte. */
export function corpsDeSaisie(saisie: SaisieAcces, edition: boolean) {
	const delie = edition ? 0 : null;
	const parPrestataire = saisie.detenteur === 'prestataire';
	const parPersonne = saisie.detenteur === 'personne';
	return {
		code: saisie.code.trim(),
		porteur_id: parPrestataire || parPersonne ? null : saisie.porteur_id,
		personne_exterieure: parPersonne ? saisie.personne : null,
		sans_personne_exterieure: edition && saisie.avaitPersonne && !parPersonne,
		lot_id: parPrestataire ? delie : (saisie.lot_id ?? delie),
		prestataire_id: parPrestataire ? saisie.prestataire_id : delie,
		perimetre_cible: saisie.perimetre_cible,
		statut: saisie.statut,
		ticket_numero: saisie.ticket_numero.trim() || null,
		exception_cs: saisie.exception_cs,
		commentaire: saisie.commentaire.trim(), // vide : efface en correction
		note_occupant: saisie.note_occupant.trim(), // de même
	};
}

/** La saisie est-elle incomplète ? Un code, et un détenteur selon le choix. */
export function saisieIncomplete(saisie: SaisieAcces): boolean {
	if (!saisie.code.trim()) return true;
	if (saisie.detenteur === 'prestataire') return !saisie.prestataire_id;
	if (saisie.detenteur === 'personne') return !saisie.lot_id || personneIncomplete(saisie.personne);
	return !saisie.lot_id && !saisie.porteur_id;
}
