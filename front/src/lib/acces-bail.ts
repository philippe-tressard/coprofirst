/*
 *  **Les routes des badges d'un bail, selon qui les confie** (#3934).
 *
 *  La modale des accès (`ModaleAccesBail`) et « 🪄 Auto » servent le bailleur ET le
 *  conseil : seules les routes changent. Ces deux tables les lui passent ; elles vivent
 *  hors de `lib/api/`, où une méthode passée par référence n'est pas un appel
 *  (`check-client-appele.mjs`).
 */
import { writable, type Readable } from 'svelte/store';
import {
	bailleur,
	type AccesBail,
	type Bail,
	type BadgesChoisis,
	type ClientAccesBail,
} from '#lib/api/index.ts';

/**  Les badges d'un bail vus par son bailleur : les siens, sur tous ses lots. */
export const accesDuBailleur: ClientAccesBail = {
	parBail: bailleur.accesDesBaux,
	lire: bailleur.accesBail,
	remettre: bailleur.transfererAcces,
	rendre: bailleur.recupererAcces,
	historique: bailleur.historiqueAcces,
};

/**  Les badges d'un bail vus par le conseil : ceux du lot du bail, plus ceux que le bail a
 *  déjà reçus d'un autre lot. */
export const accesDuConseil: ClientAccesBail = {
	parBail: bailleur.accesDesBauxDuConseil,
	lire: bailleur.accesDuLot,
	remettre: bailleur.remettreAccesDuLot,
	rendre: bailleur.rendreAccesDuLot,
	historique: bailleur.historiqueAccesDuLot,
};

/**  Qui regarde peut remettre et reprendre les badges de ce bail : le conseil tant qu'aucun
 *   copropriétaire n'est inscrit sur le lot (servi, arbitrage n° 98), le bailleur sur les siens. */
export function peutConfier(bail: Bail, conseil: boolean): boolean {
	if (bail.statut === 'termine') return false;
	return conseil ? !!bail.acces_par_le_conseil : bail.bailleur_id !== null;
}

/**  Ce qu'il faut d'un bail pour juger de ses badges. */
export type BailDesBadges = Pick<Bail, 'id' | 'lot_id'>;

/**  Ce badge est-il en main du locataire par CE bail, ou « chez le locataire » de SON lot sans
 *   qu'un bail l'ait remis (l'import, la déclaration du locataire, #3955) ? Il se rend, seul
 *   ou par « Tout récupérer » : c'est l'ensemble que la route reprend (#3962). */
export function seRend(
	acces: { chez_locataire: boolean; bail_id: number | null; lot_id: number | null },
	bail: BailDesBadges,
): boolean {
	if (!acces.chez_locataire) return false;
	return acces.bail_id === null ? acces.lot_id === bail.lot_id : acces.bail_id === bail.id;
}

/**  Ce badge peut-il partir avec ce bail ? Le serveur le dit ; celui que le bail a déjà
 *   confié ne se remet pas deux fois. */
export function seRemet(acces: AccesBail, bailId: number): boolean {
	return acces.eligible_transfert && !(acces.chez_locataire && acces.bail_id === bailId);
}

/**  Un badge, tel que les routes l'attendent. */
export function unSeul(acces: AccesBail): BadgesChoisis {
	return acces.type === 'vigik'
		? { vigik_ids: [acces.id], tc_ids: [] }
		: { vigik_ids: [], tc_ids: [acces.id] };
}

/**  Les badges de tous les baux : `null` tant qu'ils ne sont pas lus. */
export interface BadgesDesBaux {
	parBail: Map<number, AccesBail[]> | null;
	/**  Vrai : la lecture a échoué — jamais rendu comme « aucun badge ». */
	echec: boolean;
}

/**  La lecture groupée des badges, et sa relecture : la dernière demandée l'emporte. */
export function badgesDesBaux(): Readable<BadgesDesBaux> & {
	relire: (client: ClientAccesBail) => Promise<void>;
} {
	const { subscribe, set } = writable<BadgesDesBaux>({ parBail: null, echec: false });
	let rang = 0;
	return {
		subscribe,
		relire: async (client) => {
			const mien = ++rang;
			try {
				const lus = await client.parBail();
				if (mien === rang)
					set({ parBail: new Map(lus.map((l) => [l.bail_id, l.acces])), echec: false });
			} catch {
				if (mien === rang) set({ parBail: null, echec: true });
			}
		},
	};
}
