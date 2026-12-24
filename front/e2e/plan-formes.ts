/*  Les formes inventées des tests du plan des lots (#3931, #3990). */
import type { PointsPlan } from '../src/lib/api';

/** Un rectangle, coins dans l'ordre du tracé. */
export const rect = (x: number, y: number, l: number, h: number): PointsPlan => [
	[x, y],
	[x + l, y],
	[x + l, y + h],
	[x, y + h],
];
