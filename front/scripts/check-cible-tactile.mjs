#!/usr/bin/env node
/**
 *  Une cible tactile se mesure par `e2e/cible-tactile.ts`, et nulle part ailleurs (#4451).
 *
 *  Neuf specs comparaient à 44 la hauteur rendue par `boundingBox()`, chacun avec sa
 *  copie. Cette hauteur est un flottant : 43,99997 pour un bouton de 44 px a fait tomber,
 *  le 31/12/2026, une PR qui ne touchait pas l'écran. La tolérance vit dans l'outil.
 *
 *  Refusé dans `e2e/` : une comparaison à 44 — ou à 43 et quelque, une tolérance écrite sur
 *  place — par `toBeGreaterThan(OrEqual)`, `toBeLessThan(OrEqual)`, `<`, `>`. Un autre
 *  nombre 44 (une couleur, un identifiant) n'est pas une comparaison.
 *
 *  Lancer : node scripts/check-cible-tactile.mjs [--selftest]
 */
import { controler, lignesPortant } from './lib-source-unique.mjs';

const NOMBRE = String.raw`(?:44(?:\.0+)?|43\.\d+)(?![\w.])`;
const COPIE = new RegExp(
	String.raw`\btoBe(?:Greater|Less)Than(?:OrEqual)?\(\s*${NOMBRE}|(?<![=<>])[<>]=?\s*${NOMBRE}`,
);

process.exit(
	controler({
		racine: 'e2e',
		extensions: ['.ts'],
		temoin: null,
		fautes: lignesPortant(COPIE),
		cas: [
			//  🔴 Les formes du 31/12/2026, et les deux qui les remplaceraient en silence.
			['\texpect(bouton.height).toBeGreaterThanOrEqual(44);', 1],
			['\t).toBeLessThan(44);', 1],
			['\texpect(boite.height).toBeGreaterThanOrEqual(43.5);', 1],
			['\texpect(boite.height >= 44).toBe(true);', 1],
			//  La forme voulue, et un 44 qui ne compare rien.
			["\tattendreCibleTactile(boite, 'la loupe');", 0],
			['\t\t.toEqual([260, 260, 44].map((c) => c));', 0],
			['\texpect(boite.height).toBeLessThan(440);', 0],
			['\t//  on lisait toBeGreaterThanOrEqual(44) ici', 0],
		],
		ok: 'Cible tactile : mesurée par `e2e/cible-tactile.ts` seul',
		ko: 'comparaison(s) à 44 px écrite(s) hors de l’outil de mesure',
		conseil:
			'Employer `attendreCibleTactile(boite, nom)` au doigt, `attendreSousLaCibleTactile(boite, nom)` à la souris (`e2e/cible-tactile.ts`).',
	}),
);
