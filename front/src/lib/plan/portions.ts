//  Ce qu'on montre d'un niveau pour situer des lots (#4019) — PUR. Un sous-sol commun court sous
//  toute la résidence : une place s'y lit sur la portion de son bâtiment, que l'API calcule
//  (`utils/plan/portions`) ; l'étage d'un seul bâtiment se montre tel quel.
import type { NiveauATracer } from '#lib/api/index.ts';

/** Le niveau, ou une vue par bâtiment au droit duquel un de ces lots est dessiné. */
export const auDroitDesLots = <N extends NiveauATracer>(niveau: N, lots: Set<number>): N[] => {
	const portions = niveau.portions.filter((p) => p.lots.some((id) => lots.has(id)));
	if (!portions.length) return [niveau];
	return portions.map(({ batiment_id, batiment, cadre, lots: siens }) => ({
		...niveau,
		batiment_id,
		batiment,
		cadre,
		lots: siens,
	}));
};
