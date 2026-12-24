//  Ce qu'il faut pour TRACER une zone du plan (#3931) — PUR. La lecture reçoit de l'API le
//  centre et les seuils (`ZonePlan`) ; l'éditeur les recalcule ici pour une forme en cours de
//  dessin, que l'API n'a pas encore vue.
import type { PointsPlan } from '#lib/api/index.ts';
import { auCentimetre, estDedans, surLeBord, type Point } from './formes.ts';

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

/** Un nom ne passe debout que s'il s'y écrit nettement plus gros. */
const AVANTAGE_DEBOUT = 1.4;

/** Combien de fois la boîte de demi-côtés `lx`, `ly` grandit autour de `centre` avant de toucher
 *  un mur. L'écart est convexe le long d'un mur : son minimum est à un bout ou à une cassure. */
function demiBoiteLibre(points: PointsPlan, [cx, cy]: Point, lx: number, ly: number): number {
	let libre = Infinity;
	points.forEach(([x1, y1], i) => {
		const [x2, y2] = points[(i + 1) % points.length];
		const [ax, ay, dx, dy] = [(x1 - cx) / lx, (y1 - cy) / ly, (x2 - x1) / lx, (y2 - y1) / ly];
		const cassures = [-ax / dx, -ay / dy, (ay - ax) / (dx - dy), (-ax - ay) / (dx + dy)];
		for (const t of [0, 1, ...cassures]) {
			if (t >= 0 && t <= 1)
				libre = Math.min(libre, Math.max(Math.abs(ax + t * dx), Math.abs(ay + t * dy)));
		}
	});
	return libre;
}

/** Deux lignes d'un même nom, en hauteurs de lettre. */
export const INTERLIGNE = 1.15;

/** Les tailles auxquelles le nom, centré là, touche le bord de la forme : couché, puis debout.
 *  Une lettre fait 0,72 de large (une capitale : ASC), et le nom garde un peu d'air autour. */
function taillesPossibles(points: PointsPlan, texte: string[], centre: Point): [number, number] {
	if (!estDedans(centre, points)) return [0, 0];
	const lettres = Math.max(2, ...texte.map((l) => l.length));
	const [longueur, hauteur] = [
		(lettres * 0.72) / 0.85,
		(1 + (texte.length - 1) * INTERLIGNE) / 0.6,
	];
	return [
		demiBoiteLibre(points, centre, longueur / 2, hauteur / 2),
		demiBoiteLibre(points, centre, hauteur / 2, longueur / 2),
	];
}

function centreDeMasse(points: PointsPlan): Point {
	let [double, sx, sy] = [0, 0, 0];
	points.forEach(([x1, y1], i) => {
		const [x2, y2] = points[(i + 1) % points.length];
		const croix = x1 * y2 - x2 * y1;
		double += croix;
		sx += (x1 + x2) * croix;
		sy += (y1 + y2) * croix;
	});
	return double ? [sx / (3 * double), sy / (3 * double)] : points[0];
}

/** Ce qu'une droite traverse de la forme : `axe` 1 pour l'horizontale `y = en`, 0 pour `x = en`. */
function traversees(points: PointsPlan, axe: 0 | 1, en: number): [number, number][] {
	const croisements = points
		.flatMap((a, i) => {
			const b = points[(i + 1) % points.length];
			if (a[axe] > en === b[axe] > en) return [];
			return [a[1 - axe] + ((en - a[axe]) * (b[1 - axe] - a[1 - axe])) / (b[axe] - a[axe])];
		})
		.sort((a, b) => a - b);
	return croisements.flatMap((c, i) =>
		i % 2 ? [] : [[c, croisements[i + 1]] as [number, number]],
	);
}

/** Le centre, et le milieu de chaque traversée entre deux sommets, recentré dans sa pièce. */
function placesPossibles(points: PointsPlan, masse: Point): Point[] {
	const places: Point[] = [masse];
	for (const axe of [1, 0] as const) {
		const rangees = [...new Set(points.map((p) => p[axe]))].sort((a, b) => a - b);
		rangees.slice(1).forEach((v, i) => {
			const en = (rangees[i] + v) / 2;
			for (const [a, b] of traversees(points, axe, en))
				places.push(axe === 1 ? [(a + b) / 2, en] : [en, (a + b) / 2]);
		});
	}
	const milieu = (axe: 0 | 1, en: number, contenant: number): number => {
		const t = traversees(points, axe, en).find(([a, b]) => a <= contenant && contenant <= b);
		return t ? (t[0] + t[1]) / 2 : contenant;
	};
	for (let [x, y] of [...places]) {
		for (let tour = 0; tour < 2; tour++) {
			y = milieu(0, x, y);
			places.push([x, y]);
			x = milieu(1, y, x);
			places.push([x, y]);
		}
	}
	return places;
}

/** Où poser le nom d'une forme : là où il s'écrit le plus gros sans en sortir ; entre des places
 *  qui se valent à un dixième près, la plus proche du centre. La règle d'`aires.point_interieur`,
 *  que l'API applique aux zones enregistrées (#3979). */
export function interieurDe(points: PointsPlan, texte: string): Point {
	const masse = centreDeMasse(points);
	const places = placesPossibles(points, masse).map((c) => {
		const [couche, debout] = taillesPossibles(points, [texte], c);
		return {
			c,
			taille: Math.max(couche, debout / AVANTAGE_DEBOUT),
			//  Deux branches jumelles sont à la même distance : la plus haute, puis celle de gauche.
			rang: [auCentimetre(Math.hypot(c[0] - masse[0], c[1] - masse[1])), auCentimetre(c[1]), c[0]],
		};
	});
	const seuil = Math.max(...places.map((p) => p.taille)) * 0.9;
	if (!seuil) return points[0];
	return places
		.filter((p) => p.taille >= seuil)
		.sort(({ rang: a }, { rang: b }) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2])[0].c;
}

/** « Logement 21 (lot 15) » → le nom, puis le lot de l'acte : les deux lignes qu'un nom de lot
 *  peut prendre (`libelles_lot.nom_du_lot`). Tout autre nom n'en a qu'une. */
function enDeuxLignes(texte: string): string[] {
	const [, nom, acte] = /^([^(]+) (\([^()]+\))$/.exec(texte) ?? [];
	return nom ? [nom, acte] : [texte];
}

/** Le nom posé en `centre`, sans sortir de la forme : sa taille, couché ou debout, sur une ou deux
 *  lignes, selon ce qui se lit mieux. */
export function tailleLibelle(
	points: PointsPlan,
	texte: string,
	centre: Point,
	max: number,
): { taille: number; debout: boolean; lignes: string[] } {
	const poser = (lignes: string[]) => {
		const [couche, debout] = taillesPossibles(points, lignes, centre).map((t) => Math.min(max, t));
		return debout > couche * AVANTAGE_DEBOUT
			? { taille: debout, debout: true, lignes }
			: { taille: couche, debout: false, lignes };
	};
	const [une, deux] = [poser([texte]), poser(enDeuxLignes(texte))];
	return deux.taille > une.taille ? deux : une;
}
