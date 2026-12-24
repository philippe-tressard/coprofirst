//  Le découpage proposé par l'API (#3932, `utils/plan/proposition.py`) : l'ordre des lots que l'on
//  règle, et ce que la proposition change au dessin — PUR.
import type { DecoupagePropose, PointsPlan } from '#lib/api/index.ts';
import { formeNeuve, type Forme } from './formes.ts';

/** Des lots réunis en une zone ; un lot seul est un ensemble d'un lot. */
export type Ensemble = number[];
/** De chaque côté du couloir, dans l'ordre où l'on marche. */
export type Rangees = [Ensemble[], Ensemble[]];

export const rangeesDe = (p: DecoupagePropose): Rangees => [
	p.rangees[0].map((l) => l.lot_ids),
	p.rangees[1].map((l) => l.lot_ids),
];

/** Le dessin avec la proposition : les zones remplacées en moins, les neuves en plus. */
export function appliquer(formes: Forme[], p: DecoupagePropose): Forme[] {
	const retirees = zonesRemplacees(formes, p);
	return [
		...formes.filter((f) => !retirees.includes(f)),
		...p.zones.map((z) => ({
			...formeNeuve('lot', z.points as PointsPlan),
			lot_ids: z.lot_ids,
		})),
	];
}

/** L'API désigne une zone par son rang parmi celles qu'on lui a envoyées. */
export function zonesRemplacees(formes: Forme[], p: DecoupagePropose): Forme[] {
	const zones = formes.filter((f) => f.nature !== 'contour');
	return p.remplacees.flatMap((i) => zones[i] ?? []);
}

/** Avance ou recule un ensemble d'une place dans sa rangée. */
export function deplacer(rangees: Rangees, cote: 0 | 1, i: number, pas: -1 | 1): Rangees {
	const rangee = [...rangees[cote]];
	const j = i + pas;
	if (j < 0 || j >= rangee.length) return rangees;
	[rangee[i], rangee[j]] = [rangee[j], rangee[i]];
	return cote === 0 ? [rangee, rangees[1]] : [rangees[0], rangee];
}

export function retirer(rangees: Rangees, cote: 0 | 1, i: number): Rangees {
	const rangee = rangees[cote].filter((_, k) => k !== i);
	return cote === 0 ? [rangee, rangees[1]] : [rangees[0], rangee];
}

/** Passe un ensemble de l'autre côté du couloir, en face de sa place. */
export function traverser(rangees: Rangees, cote: 0 | 1, i: number): Rangees {
	const autre = [...rangees[cote ? 0 : 1]];
	autre.splice(Math.min(i, autre.length), 0, rangees[cote][i]);
	const reste = retirer(rangees, cote, i)[cote];
	return cote === 0 ? [reste, autre] : [autre, reste];
}

/** Ajoute un lot au bout de la rangée qui en a le moins. */
export function ajouter(rangees: Rangees, lot: number): Rangees {
	return rangees[0].length <= rangees[1].length
		? [[...rangees[0], [lot]], rangees[1]]
		: [rangees[0], [...rangees[1], [lot]]];
}
