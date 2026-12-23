/*
 *  **Les routes des badges d'un bail, selon qui les confie** (#3934).
 *
 *  La modale des accès (`ModaleAccesBail`) et « 🪄 Auto » servent le bailleur ET le
 *  conseil : seules les routes changent. Ces deux tables les lui passent ; elles vivent
 *  hors de `lib/api/`, où une méthode passée par référence n'est pas un appel
 *  (`check-client-appele.mjs`).
 */
import { bailleur, type ClientAccesBail } from '#lib/api/index.ts';

/**  Les badges d'un bail vus par son bailleur : les siens, sur tous ses lots. */
export const accesDuBailleur: ClientAccesBail = {
	lire: bailleur.accesBail,
	remettre: bailleur.transfererAcces,
	rendre: bailleur.recupererAcces,
	historique: bailleur.historiqueAcces,
};

/**  Les badges d'un bail vus par le conseil : ceux du lot du bail, plus ceux que le bail a
 *  déjà reçus d'un autre lot. */
export const accesDuConseil: ClientAccesBail = {
	lire: bailleur.accesDuLot,
	remettre: bailleur.remettreAccesDuLot,
	rendre: bailleur.rendreAccesDuLot,
	historique: bailleur.historiqueAccesDuLot,
};
