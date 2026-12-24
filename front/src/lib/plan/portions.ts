//  Ce qu'on montre d'un niveau pour situer des lots (#4019) — PUR. Un sous-sol commun court sous
//  toute la résidence : une place s'y lit sur la portion de son bâtiment, que l'API calcule
//  (`utils/plan/portions`) ; l'étage d'un seul bâtiment se montre tel quel.
import type { NiveauATracer } from '#lib/api/index.ts';
import { interieurDe } from './trace.ts';

/** Le niveau, ou une vue par bâtiment qui dessert un de ces lots. */
export const portionsDesLots = <N extends NiveauATracer>(niveau: N, lots: Set<number>): N[] => {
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

/** Les pièces de ces lots ne nomment qu'eux (#4022) : la fiche d'une personne allumait un local de
 *  cinq caves et le disait à elle seule, sous cinq numéros. La forme reste entière — c'est ce qui
 *  est dessiné —, et `partagee` dit que l'emplacement exact n'y est pas. Dans « Mes lots », l'API
 *  a déjà tu les voisins (`utils/plan/mes_niveaux`). */
export const nommerSeuls = <N extends NiveauATracer>(niveau: N, lots: Set<number>): N => ({
	...niveau,
	zones: niveau.zones.map((z) => {
		const siens = z.lots.filter((l) => lots.has(l.id));
		if (!siens.length || siens.length === z.lots.length) return z;
		const numeros = new Set(z.lots.map((l) => l.numero));
		//  Un balcon ou une terrasse porte son propre nom, jamais des numéros.
		const libelle = z.libelle.split(' · ').every((n) => numeros.has(n))
			? siens.map((l) => l.numero).join(' · ')
			: z.libelle;
		return { ...z, lots: siens, libelle, centre: interieurDe(z.points, libelle), partagee: true };
	}),
});
