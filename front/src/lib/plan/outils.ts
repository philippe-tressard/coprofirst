//  Les outils de l'éditeur du plan (#3931), et ce qu'un appui avec chacun produit — PUR.
import type { Traduire } from '#lib/i18n/index.ts';
import {
	aimanter,
	decouper,
	estDedans,
	estZone,
	surLeBord,
	type Forme,
	type Point,
	type Reperes,
} from './formes.ts';

export type Outil = 'choisir' | 'rectangle' | 'couper-v' | 'couper-h' | 'porte' | 'signe';

export const outilsDe = (t: Traduire): { val: Outil; label: string; aide: string }[] => [
	{
		val: 'choisir',
		label: t('Choisir'),
		aide: t('Cliquez une zone pour la choisir, glissez-la pour la déplacer.'),
	},
	{
		val: 'rectangle',
		label: t('Rectangle'),
		aide: t('Glissez d’un coin à l’autre. Les bords s’aimantent aux murs voisins.'),
	},
	{
		val: 'couper-v',
		label: t('Couper │'),
		aide: t('Cliquez dans une zone : elle se coupe de haut en bas à cet endroit.'),
	},
	{
		val: 'couper-h',
		label: t('Couper ─'),
		aide: t('Cliquez dans une zone : elle se coupe de gauche à droite à cet endroit.'),
	},
	{
		val: 'porte',
		label: t('Porte'),
		aide: t('Cliquez un mur pour y poser une porte ; cliquez une porte pour la retirer.'),
	},
	{
		val: 'signe',
		label: t('Repère'),
		aide: t('Cliquez là où se trouve le repère choisi : extincteur, bacs de tri, sortie…'),
	},
];

/** La zone sous un point : celle du dessus, en commençant par la zone choisie. */
export function zoneSous(p: Point, formes: Forme[], choisie: number | null): Forme | null {
	const dessous = formes.filter((f) => estZone(f) && estDedans(p, f.points));
	return dessous.find((f) => f.cle === choisie) ?? dessous.at(-1) ?? null;
}

export interface Resultat {
	formes: Forme[];
	choisie: number | null;
}

const remplacer = (formes: Forme[], cle: number, par: Forme[]): Forme[] =>
	formes.flatMap((f) => (f.cle === cle ? par : [f]));

export function couperEn(
	p: Point,
	axe: 0 | 1,
	formes: Forme[],
	choisie: number | null,
	reperes: Reperes,
	tolerance: number,
): Resultat | null {
	const cible = zoneSous(p, formes, choisie);
	if (!cible) return null;
	const limite = aimanter(p[axe], axe === 0 ? reperes.x : reperes.y, tolerance);
	const moities = decouper(cible, axe, limite) ?? decouper(cible, axe, aimanter(p[axe], [], 0));
	return moities && { formes: remplacer(formes, cible.cle, moities), choisie: cible.cle };
}

/** Pose une porte sur le mur le plus proche, ou retire celle qui s'y trouve. La zone choisie
 *  l'emporte : deux pièces voisines partagent leur mur, et la porte est à l'une d'elles. */
export function basculerPorte(
	p: Point,
	formes: Forme[],
	choisie: number | null,
	tolerance: number,
): Resultat | null {
	const proches = formes
		.filter(estZone)
		.map((f) => ({ f, bord: surLeBord(p, f.points) }))
		.filter(({ bord }) => bord.distance <= tolerance);
	const visee =
		proches.find(({ f }) => f.portes.some((q) => pres(q, p, tolerance))) ??
		proches.find(({ f }) => f.cle === choisie) ??
		proches.find(({ f }) => f.lot_ids.length) ??
		proches.sort((a, b) => a.bord.distance - b.bord.distance)[0];
	if (!visee) return null;
	const { f, bord } = visee;
	const restantes = f.portes.filter((q) => !pres(q, p, tolerance));
	const portes = restantes.length < f.portes.length ? restantes : [...f.portes, bord.point];
	return { formes: remplacer(formes, f.cle, [{ ...f, portes }]), choisie: f.cle };
}

const pres = (a: Point, b: Point, tolerance: number): boolean =>
	Math.hypot(a[0] - b[0], a[1] - b[1]) <= Math.max(tolerance, 0.5);
