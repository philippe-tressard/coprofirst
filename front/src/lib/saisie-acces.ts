/**
 * La SAISIE d'un accès du parc — vierge, reprise d'une ligne, rendue en corps de requête.
 *
 * Sortie de `BadgesCopropriete` le 18/12/2026, quand le badge d'un prestataire y a
 * ajouté son champ : l'écran passait le plafond de modularité, et ces trois gestes
 * forment une notion — ce que le formulaire `FormulaireAcces` lie, et ce qui part au
 * serveur. Le type de la saisie vit ici, une fois, pour l'écran et le formulaire.
 */

import type { AccesAdmin, PersonneExterieureSaisie } from '#lib/api/acces.ts';
import type { Bail } from '#lib/api/bailleur.ts';
import { bailEnCours } from '#lib/bail.ts';
import { personneIncomplete, saisieDePersonne } from '#lib/personne-exterieure.ts';

/** Qui détient l'objet : un lot (ou un résident qui l'a en main), une personne
 *  extérieure à qui le lot l'a confié (#3777), un prestataire — ou personne : il est en
 *  stock (#4370). */
export type Detenteur = 'lot' | 'personne' | 'prestataire' | 'stock';

/** Les trois détenteurs, en pastilles : sous le seuil des listes courtes (`ux-patterns` §0). */
export const DETENTEURS_ACCES = [
	{ val: 'lot', label: 'Un lot ou un résident' },
	{ val: 'personne', label: 'Une personne extérieure' },
	{ val: 'prestataire', label: 'Un prestataire' },
] as const;

/** À la correction seulement (#4370) : un badge en stock se corrige sans lui inventer un
 *  détenteur, et un badge rendu y retourne. On y ENTRE par « + Ajouter au stock ». */
export const DETENTEURS_CORRECTION = [
	...DETENTEURS_ACCES,
	{ val: 'stock', label: 'Personne : il est en stock' },
] as const;

/** Ce qu'un bail dit de son locataire — tout ce que « En main » en lit (#3958). */
export type BailEnMain = Pick<
	Bail,
	'id' | 'lot_id' | 'statut' | 'locataire_id' | 'locataire_nom_affiche'
>;

export interface SaisieAcces {
	type: string;
	code: string;
	porteur_id: number | null;
	/** Le bail dont le LOCATAIRE l'a en main, inscrit ou non — exclusif du porteur (#3958). */
	bail_id: number | null;
	/** En correction : le badge était chez le locataire — le quitter le lui reprend. */
	avaitBail: boolean;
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
		bail_id: null,
		avaitBail: false,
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

/** Les locataires que « En main » propose : ceux du lot choisi, ou de tous les baux en cours
 *  sans lot choisi. Celui qui a déjà le badge y reste, même d'un autre lot. */
export const locatairesProposes = (
	saisie: Pick<SaisieAcces, 'lot_id' | 'bail_id'>,
	baux: BailEnMain[],
) =>
	baux.filter(
		(b) =>
			b.id === saisie.bail_id ||
			(bailEnCours(b) &&
				!!b.locataire_nom_affiche &&
				(!saisie.lot_id || b.lot_id === saisie.lot_id)),
	);

/** Ce locataire l'a en main ; sans lot choisi, son lot devient celui du badge. */
export const confierAuLocataire = (saisie: SaisieAcces, bail: BailEnMain): SaisieAcces => ({
	...saisie,
	bail_id: bail.id,
	porteur_id: null,
	lot_id: saisie.lot_id ?? bail.lot_id,
});

/** Le lot vient de changer : le locataire de l'ancien lot n'a plus le badge, et un compte
 *  locataire du nouveau l'a par son bail. */
export function suivreLeLot(saisie: SaisieAcces, baux: BailEnMain[]): SaisieAcces {
	const bail = baux.find((b) => b.id === saisie.bail_id);
	const suivie =
		bail && saisie.lot_id && bail.lot_id !== saisie.lot_id ? { ...saisie, bail_id: null } : saisie;
	const sien =
		suivie.lot_id && suivie.porteur_id
			? locatairesProposes(suivie, baux).find((b) => b.locataire_id === suivie.porteur_id)
			: undefined;
	return sien ? confierAuLocataire(suivie, sien) : suivie;
}

/** Le bail du locataire qui a déjà ce badge : le sien, ou — remis sans bail (l'import, la
 *  déclaration) — celui du lot, si le badge n'est pas au nom d'un autre compte. */
function bailDuBadge(a: AccesAdmin, baux: BailEnMain[]): number | null {
	if (a.bail_id) return a.bail_id;
	if (!a.lot_id || (!a.chez_locataire && !a.porteur_id)) return null;
	const duLot = locatairesProposes({ lot_id: a.lot_id, bail_id: null }, baux);
	const sien = duLot.find((b) =>
		a.porteur_id ? b.locataire_id === a.porteur_id : a.chez_locataire,
	);
	return sien?.id ?? null;
}

/** La saisie d'une ligne du parc, pour la corriger. */
export function saisieDepuis(
	a: AccesAdmin & { type: string },
	baux: BailEnMain[] = [],
): SaisieAcces {
	const bail_id = bailDuBadge(a, baux);
	return {
		type: a.type,
		code: a.code,
		porteur_id: bail_id ? null : (a.porteur_id ?? null),
		bail_id,
		avaitBail: !!a.bail_id || (!!bail_id && a.chez_locataire),
		lot_id: a.lot_id ?? null,
		prestataire_id: a.prestataire_id ?? null,
		detenteur: a.prestataire_id
			? 'prestataire'
			: a.personne_exterieure
				? 'personne'
				: !a.lot_id && !a.porteur_id && !bail_id
					? 'stock'
					: 'lot',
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
	const enStock = saisie.detenteur === 'stock';
	const bail = parPrestataire || parPersonne || enStock ? null : saisie.bail_id;
	return {
		code: saisie.code.trim(),
		//  « Personne de connu » se dit `0` en correction : vide, le serveur ne changerait rien.
		porteur_id: enStock
			? delie
			: parPrestataire || parPersonne || bail
				? null
				: (saisie.porteur_id ?? delie),
		bail_id: bail ?? (edition && saisie.avaitBail ? 0 : null),
		personne_exterieure: parPersonne ? saisie.personne : null,
		sans_personne_exterieure: edition && saisie.avaitPersonne && !parPersonne,
		lot_id: parPrestataire || enStock ? delie : (saisie.lot_id ?? delie),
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
	if (saisie.detenteur === 'stock') return false;
	if (saisie.detenteur === 'prestataire') return !saisie.prestataire_id;
	if (saisie.detenteur === 'personne') return !saisie.lot_id || personneIncomplete(saisie.personne);
	return !saisie.lot_id && !saisie.porteur_id;
}
