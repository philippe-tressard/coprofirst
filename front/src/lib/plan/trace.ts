//  Ce qu'il faut pour TRACER une zone du plan (#3931) — PUR. La lecture reçoit de l'API le
//  centre et les seuils (`ZonePlan`) ; l'éditeur les recalcule ici pour une forme en cours de
//  dessin, que l'API n'a pas encore vue.
import type { PointsPlan } from '#lib/api/index.ts';
import { boiteDe, estDedans, surLeBord, type Point } from './formes.ts';

export const tracer = (points: PointsPlan): string => points.map(([x, y]) => `${x},${y}`).join(' ');

/** La largeur d'une porte sur le plan, comme `aires.seuil_de_porte`. */
const LARGEUR_PORTE = 0.9;

export function seuilDe(porte: Point, points: PointsPlan): PointsPlan {
	const { point, mur } = surLeBord(porte, points);
	const [dx, dy] = [(mur[0] * LARGEUR_PORTE) / 2, (mur[1] * LARGEUR_PORTE) / 2];
	return [
		[point[0] - dx, point[1] - dy],
		[point[0] + dx, point[1] + dy],
	];
}

/** Un point DANS la forme pour y poser son libellé : le milieu de la boîte s'il y tombe, sinon
 *  le milieu de la plus large traversée horizontale (un « L », un « U »). */
export function interieurDe(points: PointsPlan): Point {
	const [x1, y1, x2, y2] = boiteDe(points);
	const milieu: Point = [(x1 + x2) / 2, (y1 + y2) / 2];
	if (estDedans(milieu, points)) return milieu;
	let meilleur: { centre: Point; largeur: number } = { centre: milieu, largeur: 0 };
	for (let i = 1; i < 12; i++) {
		const y = y1 + ((y2 - y1) * i) / 12;
		const xs = points
			.flatMap(([ax, ay], k) => {
				const [bx, by] = points[(k + 1) % points.length];
				return ay > y === by > y ? [] : [ax + ((y - ay) * (bx - ax)) / (by - ay)];
			})
			.sort((a, b) => a - b);
		for (let k = 0; k + 1 < xs.length; k += 2) {
			const largeur = xs[k + 1] - xs[k];
			if (largeur > meilleur.largeur) meilleur = { centre: [(xs[k] + xs[k + 1]) / 2, y], largeur };
		}
	}
	return meilleur.centre;
}

/** La taille d'un libellé qui tient dans la forme, couché ou debout selon ce qui se lit mieux. */
export function tailleLibelle(
	points: PointsPlan,
	texte: string,
	max: number,
): { taille: number; debout: boolean } {
	const [x1, y1, x2, y2] = boiteDe(points);
	const longueur = Math.max(2, texte.length) * 0.62;
	const tenir = (l: number, h: number) => Math.min(max, h * 0.6, (l * 0.9) / longueur);
	const couche = tenir(x2 - x1, y2 - y1);
	const debout = tenir(y2 - y1, x2 - x1);
	return debout > couche * 1.4
		? { taille: debout, debout: true }
		: { taille: couche, debout: false };
}
