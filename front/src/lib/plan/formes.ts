//  Les formes de l'éditeur du plan (#3931) — PUR. Des mètres dans le repère du niveau : x à
//  droite, y en bas, tels que l'API les sert et les reçoit (`utils/plan/atelier.py`).
import type {
	AngleSigne,
	NatureSigne,
	NatureZone,
	NiveauPlan,
	NiveauSaisi,
	PointsPlan,
} from '#lib/api/index.ts';

export type Point = [number, number];
/** `[x1, y1, x2, y2]` */
export type Boite = [number, number, number, number];

/** Une zone, un morceau du contour du niveau, ou un signe — une forme d'un seul point, qui se
 *  choisit, se déplace, se retire et s'annule comme les autres. */
export interface Forme {
	/** Propre à l'éditeur : elle suit la forme d'un geste à l'autre, enregistrée ou non. */
	cle: number;
	/** L'identifiant de la zone en base ; nul tant qu'elle n'est pas enregistrée. */
	id: number | null;
	nature: NatureZone | 'contour' | 'signe';
	/** Ce que montre un signe, et vers où. */
	signe: NatureSigne | null;
	angle: AngleSigne;
	/** Le nom d'un local technique. */
	nom: string;
	points: PointsPlan;
	portes: PointsPlan;
	colonne: number | null;
	circulation_perimetre_id: number | null;
	lot_ids: number[];
}

/** Le pas de la grille : 10 cm. */
export const PAS = 0.1;
/** Un côté plus court que cela n'est pas une pièce. */
export const COTE_MIN = 0.3;
const PRESQUE = 0.005;

export const auCentimetre = (v: number): number => Math.round(v * 100) / 100;
export const surLaGrille = (v: number): number => auCentimetre(Math.round(v / PAS) * PAS);

let derniere = 0;
export const cleNeuve = (): number => ++derniere;

export function formeNeuve(nature: Forme['nature'], points: PointsPlan): Forme {
	return {
		cle: cleNeuve(),
		id: null,
		nature,
		signe: null,
		angle: 0,
		nom: '',
		points,
		portes: [],
		colonne: null,
		circulation_perimetre_id: null,
		lot_ids: [],
	};
}

export const signeNeuf = (signe: NatureSigne, point: Point, angle: AngleSigne = 0): Forme => ({
	...formeNeuve('signe', [[auCentimetre(point[0]), auCentimetre(point[1])]]),
	signe,
	angle,
});

/** Une zone du niveau : ni son contour, ni un signe. */
export const estZone = (f: Forme): boolean => f.nature !== 'contour' && f.nature !== 'signe';

export function formesDuNiveau(niveau: NiveauPlan): Forme[] {
	return [
		...niveau.contours.map((c) => formeNeuve('contour', c)),
		...niveau.zones.map((z) => ({
			...formeNeuve(z.nature, z.points),
			id: z.id,
			nom: z.nom,
			portes: z.portes,
			colonne: z.colonne,
			circulation_perimetre_id: z.circulation_perimetre_id,
			lot_ids: z.lots.map((l) => l.id),
		})),
		...niveau.signes.map((s) => signeNeuf(s.nature, s.point, s.angle)),
	];
}

/** Ce que l'éditeur envoie : les zones dans l'ordre où elles sont dessinées. */
export function niveauSaisi(
	formes: Forme[],
	revision: number,
	orientations: NiveauSaisi['orientations'],
): NiveauSaisi {
	return {
		revision,
		orientations,
		contours: formes.filter((f) => f.nature === 'contour').map((f) => f.points),
		zones: formes.flatMap((f) =>
			f.nature === 'contour' || f.nature === 'signe'
				? []
				: [
						{
							nature: f.nature,
							nom: f.nom,
							points: f.points,
							portes: f.portes,
							colonne: f.colonne,
							circulation_perimetre_id: f.circulation_perimetre_id,
							lot_ids: f.lot_ids,
						},
					],
		),
		signes: formes.flatMap((f) =>
			f.signe ? [{ nature: f.signe, point: f.points[0], angle: f.angle }] : [],
		),
	};
}

export function boiteDe(points: PointsPlan): Boite {
	const xs = points.map((p) => p[0]);
	const ys = points.map((p) => p[1]);
	return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

export const rectangle = ([x1, y1, x2, y2]: Boite): PointsPlan => [
	[auCentimetre(Math.min(x1, x2)), auCentimetre(Math.min(y1, y2))],
	[auCentimetre(Math.max(x1, x2)), auCentimetre(Math.min(y1, y2))],
	[auCentimetre(Math.max(x1, x2)), auCentimetre(Math.max(y1, y2))],
	[auCentimetre(Math.min(x1, x2)), auCentimetre(Math.max(y1, y2))],
];

export function estRectangle(points: PointsPlan): boolean {
	if (points.length !== 4) return false;
	const [x1, y1, x2, y2] = boiteDe(points);
	return points.every(
		([x, y]) =>
			(Math.abs(x - x1) < PRESQUE || Math.abs(x - x2) < PRESQUE) &&
			(Math.abs(y - y1) < PRESQUE || Math.abs(y - y2) < PRESQUE),
	);
}

export function aireDe(points: PointsPlan): number {
	const somme = points.reduce((s, [x, y], i) => {
		const [x2, y2] = points[(i + 1) % points.length];
		return s + x * y2 - x2 * y;
	}, 0);
	return Math.abs(somme / 2);
}

export function estDedans([x, y]: Point, points: PointsPlan): boolean {
	let dedans = false;
	points.forEach(([x1, y1], i) => {
		const [x2, y2] = points[(i + 1) % points.length];
		if (y1 > y !== y2 > y && x < ((x2 - x1) * (y - y1)) / (y2 - y1) + x1) dedans = !dedans;
	});
	return dedans;
}

export interface Reperes {
	x: number[];
	y: number[];
}

/** Les droites auxquelles on s'aimante : les sommets des autres zones et du contour. */
export function reperesDe(formes: Forme[], sauf: number | null): Reperes {
	const murs = formes.filter((f) => f.cle !== sauf && f.nature !== 'signe');
	const points = murs.flatMap((f) => f.points);
	return { x: points.map((p) => p[0]), y: points.map((p) => p[1]) };
}

/** Aimante une coordonnée à une droite proche (`tolerance`, en mètres), sinon à la grille. */
export function aimanter(v: number, droites: number[], tolerance: number): number {
	let choisie: number | null = null;
	for (const d of droites) {
		if (Math.abs(d - v) > tolerance) continue;
		if (choisie === null || Math.abs(d - v) < Math.abs(choisie - v)) choisie = d;
	}
	return choisie ?? surLaGrille(v);
}

/** Le décalage qui pose un des deux bords sur une droite — le plus petit des deux. */
export function decalageAimante(
	bords: [number, number],
	delta: number,
	droites: number[],
	tolerance: number,
): number {
	const candidats = bords.map((b) => aimanter(b + delta, droites, tolerance) - b);
	return Math.abs(candidats[0] - delta) <= Math.abs(candidats[1] - delta)
		? candidats[0]
		: candidats[1];
}

const versPoints = (points: PointsPlan, f: (p: Point) => Point): PointsPlan =>
	points.map((p) => {
		const [x, y] = f(p);
		return [auCentimetre(x), auCentimetre(y)];
	});

/** Transforme la forme et ses portes ensemble : une porte suit son mur. */
const transformer = (forme: Forme, f: (p: Point) => Point): Forme => ({
	...forme,
	points: versPoints(forme.points, f),
	portes: versPoints(forme.portes, f),
});

export const deplacerForme = (forme: Forme, dx: number, dy: number): Forme =>
	transformer(forme, ([x, y]) => [x + dx, y + dy]);

/** Étire la forme pour qu'elle remplisse `cible`. */
export function etirer(forme: Forme, cible: Boite): Forme {
	const [x1, y1, x2, y2] = boiteDe(forme.points);
	const [cx1, cy1, cx2, cy2] = [
		Math.min(cible[0], cible[2]),
		Math.min(cible[1], cible[3]),
		Math.max(cible[0], cible[2]),
		Math.max(cible[1], cible[3]),
	];
	if (cx2 - cx1 < COTE_MIN || cy2 - cy1 < COTE_MIN) return forme;
	const kx = (cx2 - cx1) / (x2 - x1);
	const ky = (cy2 - cy1) / (y2 - y1);
	return transformer(forme, ([x, y]) => [cx1 + (x - x1) * kx, cy1 + (y - y1) * ky]);
}

/** Déplace un sommet ; refusé s'il aplatit la forme. */
export function bougerSommet(forme: Forme, i: number, vers: Point): Forme {
	const points = versPoints(forme.points, (p) => p);
	points[i] = [auCentimetre(vers[0]), auCentimetre(vers[1])];
	return aireDe(points) < COTE_MIN * COTE_MIN ? forme : { ...forme, points };
}

/** Ce qui reste d'un polygone d'un côté d'une droite (Sutherland–Hodgman). */
function moitie(points: PointsPlan, axe: 0 | 1, limite: number, avant: boolean): PointsPlan {
	const garde = (p: Point) => (avant ? p[axe] <= limite : p[axe] >= limite);
	const sortie: PointsPlan = [];
	points.forEach((a, i) => {
		const b = points[(i + 1) % points.length];
		if (garde(a)) sortie.push(a);
		if (garde(a) !== garde(b)) {
			const t = (limite - a[axe]) / (b[axe] - a[axe]);
			const autre = auCentimetre(a[1 - axe] + t * (b[1 - axe] - a[1 - axe]));
			sortie.push(axe === 0 ? [limite, autre] : [autre, limite]);
		}
	});
	return sortie.filter((p, i) => {
		const q = sortie[(i + 1) % sortie.length];
		return Math.abs(p[0] - q[0]) > PRESQUE || Math.abs(p[1] - q[1]) > PRESQUE;
	});
}

/** Coupe la forme en deux le long de `x = limite` (axe 0) ou `y = limite` (axe 1). La première
 *  moitié garde les lots ; la seconde naît sans : c'est un autre lot qu'on découpe. */
export function decouper(forme: Forme, axe: 0 | 1, limite: number): [Forme, Forme] | null {
	const deux = [true, false].map((avant) => moitie(forme.points, axe, limite, avant));
	if (deux.some((p) => p.length < 3 || aireDe(p) < COTE_MIN * COTE_MIN)) return null;
	const [avant, apres] = [true, false].map((a) =>
		forme.portes.filter((p) => p[axe] <= limite === a),
	);
	return [
		{ ...forme, points: deux[0], portes: avant },
		{ ...formeNeuve(forme.nature, deux[1]), portes: apres },
	];
}

export interface PointDuBord {
	point: Point;
	distance: number;
	/** La direction du mur, de longueur 1. */
	mur: Point;
}

/** Le point du bord le plus proche — où se pose une porte —, sa distance et son mur. */
export function surLeBord([x, y]: Point, points: PointsPlan): PointDuBord {
	let meilleur: PointDuBord = { point: [x, y], distance: Infinity, mur: [1, 0] };
	points.forEach(([x1, y1], i) => {
		const [x2, y2] = points[(i + 1) % points.length];
		const longueur2 = (x2 - x1) ** 2 + (y2 - y1) ** 2;
		if (!longueur2) return;
		const t = Math.min(1, Math.max(0, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / longueur2));
		const p: Point = [auCentimetre(x1 + t * (x2 - x1)), auCentimetre(y1 + t * (y2 - y1))];
		const distance = Math.hypot(p[0] - x, p[1] - y);
		if (distance >= meilleur.distance) return;
		const longueur = Math.sqrt(longueur2);
		meilleur = { point: p, distance, mur: [(x2 - x1) / longueur, (y2 - y1) / longueur] };
	});
	return meilleur;
}
