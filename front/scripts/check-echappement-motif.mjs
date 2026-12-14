#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Garde-fou — **un texte s'échappe pour une expression régulière par
 * `echapperMotif` (`lib-balises.mjs`), jamais par un `replace` recopié.**
 *
 * ## Le défaut (#3516, 14/12/2026)
 *
 * Douze scripts de `front/scripts` écrivaient quatorze fois l'échappement à la
 * main — la liste complète des métacaractères, une variante qui ajoutait `/` et
 * `:`, une version partielle (`[./]`). Une version partielle avait déjà valu une
 * alerte CodeQL bloquante (`js/incomplete-sanitization`, #3513) : la liste des
 * caractères à échapper est exactement ce qu'une copie oublie.
 *
 * ## Ce qu'il vérifie
 *
 * La signature de tout échappement écrit à la main : un remplacement par la
 * correspondance précédée d'une barre oblique inverse (`'\\$&'`), dans une ligne
 * de CODE d'un script de `front/scripts`. Seule la porte l'écrit, et elle doit
 * l'écrire (témoin). Aucun plafond : il n'en reste aucune copie.
 *
 * Lancer : node scripts/check-echappement-motif.mjs [--selftest]
 */
import {
	controler,
	fichiersSources,
	lignesPortant,
	plancherAtteint,
} from './lib-source-unique.mjs';

const RACINE = 'scripts';
const EXTENSIONS = ['.mjs', '.cjs', '.js'];
const PORTE = 'scripts/lib-balises.mjs';

/** Cas zéro : `front/scripts` portait plus de 240 scripts le 14/12/2026. */
const PLANCHER = 150;

/** Un remplacement par `\\$&`, entre guillemets simples, doubles ou obliques. */
const fautes = lignesPortant(/(['"`])\\\\\$&\1/);

const B = '\\\\';
const cas = [
	//  La copie complète, et la variante de `lib-cadres` qui échappait `/` et `:`.
	[`s.replace(/[.*+?^\${}()|[\\]${B}]/g, '${B}$&');`, 1],
	[`s.replace(/[.*+?^\${}()|[\\]${B}/:]/g, '${B}$&');`, 1],
	//  La version partielle : c'est elle qui avait valu l'alerte CodeQL.
	[`baril.replace(/[./]/g, '${B}$&');`, 1],
	[`s.replace(/[.]/g, "${B}$&");`, 1],
	//  Citée en commentaire, elle ne compte pas.
	[`//  jamais replace(…, '${B}$&') : echapperMotif`, 0],
	[`/* s.replace(/[.]/g, '${B}$&') */`, 0],
	//  Par la porte, ou un autre remplacement : rien.
	['new RegExp(echapperMotif(mot))', 0],
	["s.replace(/x/g, '$&$&')", 0],
];

const selftest = process.argv.includes('--selftest');
const lus = fichiersSources(RACINE, EXTENSIONS).length;
if (!selftest && !plancherAtteint('Échappement des motifs', lus, PLANCHER)) process.exit(1);

process.exit(
	controler({
		racine: RACINE,
		extensions: EXTENSIONS,
		temoin: PORTE,
		fautes,
		cas,
		ok: 'Échappement des motifs : aucune copie hors de `echapperMotif`',
		ko: "échappement(s) d'expression régulière écrit(s) à la main dans front/scripts",
		conseil:
			'Un texte s’échappe par `echapperMotif` (scripts/lib-balises.mjs) : une copie oublie un\n' +
			'  caractère, et le motif devient faux sans un mot (#3513, #3516).',
	}),
);
