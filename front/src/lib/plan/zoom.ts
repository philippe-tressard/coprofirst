//  Le cadre visible d'un plan (#3931) — PUR. Une vue est un `viewBox` : `[x, y, largeur,
//  hauteur]`, en mètres. La vue de lecture et l'éditeur zooment par les mêmes règles.
export type Vue = [number, number, number, number];

/** Au-delà, un trait de porte remplit l'écran. */
export const ZOOM_MAX = 12;

export const zoomDe = (vue: Vue, cadre: Vue): number => cadre[2] / vue[2];

const borner = (v: number, min: number, max: number): number =>
	max < min ? (min + max) / 2 : Math.min(max, Math.max(min, v));

/** La vue ne sort pas du cadre : on ne perd jamais le plan de vue. */
export function contenir([x, y, l, h]: Vue, cadre: Vue): Vue {
	return [
		borner(x, cadre[0], cadre[0] + cadre[2] - l),
		borner(y, cadre[1], cadre[1] + cadre[3] - h),
		l,
		h,
	];
}

/** Agrandit de `facteur` autour d'un point, qui reste sous le doigt. */
export function zoomer(vue: Vue, facteur: number, [px, py]: [number, number], cadre: Vue): Vue {
	const vise = borner(zoomDe(vue, cadre) * facteur, 1, ZOOM_MAX);
	const l = cadre[2] / vise;
	const k = l / vue[2];
	return contenir([px - (px - vue[0]) * k, py - (py - vue[1]) * k, l, cadre[3] / vise], cadre);
}

export const deplacer = ([x, y, l, h]: Vue, dx: number, dy: number, cadre: Vue): Vue =>
	contenir([x + dx, y + dy, l, h], cadre);

export const centreDe = ([x, y, l, h]: Vue): [number, number] => [x + l / 2, y + h / 2];

/** Le point du dessin sous le pointeur, et combien un mètre fait de pixels. */
export function surLeDessin(
	svg: SVGSVGElement,
	clientX: number,
	clientY: number,
): { point: [number, number]; echelle: number } {
	const m = svg.getScreenCTM();
	if (!m) return { point: [0, 0], echelle: 1 };
	const p = new DOMPoint(clientX, clientY).matrixTransform(m.inverse());
	return { point: [p.x, p.y], echelle: m.a };
}

/** La taille d'un texte à l'écran, en pixels, et sa part maximale de la largeur du plan : au
 *  téléphone, vingt pixels couvriraient la moitié du dessin. */
const TEXTES = {
	libelle: { px: 20, part: 1 / 30 },
	/** Le numéro de mon lot, dans « Mes lots » : lui seul est écrit, il peut être gros (#3999). */
	mon_lot: { px: 40, part: 1 / 12 },
	echelle: { px: 14, part: 1 / 30 },
} as const;

/** La taille d'un texte du plan, en mètres, pour qu'il se lise pareil sur un étage et sur un
 *  sous-sol dix fois plus long (#3992). `largeur` et `hauteur` : la place du dessin, en pixels —
 *  nulles avant la première mesure. */
export function enMetres(
	texte: keyof typeof TEXTES,
	vue: Vue,
	largeur: number,
	hauteur: number,
): number {
	const { px, part } = TEXTES[texte];
	const plafond = vue[2] * part;
	if (!largeur || !hauteur) return plafond;
	return Math.min(plafond, px / Math.min(largeur / vue[2], hauteur / vue[3]));
}

/** Sous cette taille, en pixels, le numéro de mon lot ne se lit pas d'un coup d'œil. */
const LISIBLE_PX = 14;

/** Le plan entier, ou juste assez près de `centre` pour qu'un texte haut de `taille` mètres s'y
 *  lise : une place de parking dans un sous-sol de cent mètres (#3999). */
export function vueLisible(
	cadre: Vue,
	centre: [number, number],
	taille: number,
	largeur: number,
	hauteur: number,
): Vue {
	const px = taille * Math.min(largeur / cadre[2], hauteur / cadre[3]);
	if (!px || px >= LISIBLE_PX) return cadre;
	return zoomer(cadre, Math.min(4, LISIBLE_PX / px), centre, cadre);
}
