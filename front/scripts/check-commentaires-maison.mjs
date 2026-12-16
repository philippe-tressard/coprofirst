#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Garde-fou — **un contrôle neutralise les commentaires par `lib-commentaires.mjs`,
 * jamais par un motif recopié.**
 *
 * ## Le défaut (#3450, 13/12/2026)
 *
 * Vingt scripts de `front/scripts` retiraient eux-mêmes `/* … *\/` ou `<!-- … -->`,
 * sous une douzaine de formes : retrait ou blanchiment (les numéros de ligne
 * glissaient), sur tout le fichier ou sur le seul CSS, `//` compris ou non. Une
 * copie avait déjà rendu une feuille aveugle à moitié — le `/*` d'un
 * `accept="image/*"` ouvrait un commentaire sans fin (29/08/2026) —, et la porte,
 * corrigée, ne l'apprenait pas aux copies.
 *
 * ## Ce qu'il vérifie
 *
 * Toute ligne de CODE d'un script de `front/scripts` qui écrit l'un des motifs
 * de retrait — `\/\*[\s\S]*?\*\/`, `\/\*.*?\*\/`, `<!--[\s\S]*?-->`, ou un
 * `indexOf('<!--')` qui parcourt à la main. La lecture est BRUTE, ligne par
 * ligne : la neutralisation des commentaires prendrait le motif `<!--…-->`
 * d'une expression régulière pour un commentaire, et l'effacerait. Seules les
 * lignes de commentaire (`*`, `//`, `/*` en tête) sont sautées. La porte doit
 * porter le motif (témoin).
 *
 * Lancer : node scripts/check-commentaires-maison.mjs [--selftest]
 */
import { controler, fichiersSources, plancherAtteint } from './lib-source-unique.mjs';

const RACINE = 'scripts';
const EXTENSIONS = ['.mjs', '.cjs', '.js'];
const PORTE = 'scripts/lib-commentaires.mjs';

/** Cas zéro : `front/scripts` portait plus de 240 scripts le 16/12/2026. */
const PLANCHER = 150;

//  Les motifs s'écrivent par morceaux : en clair, ce fichier se relèverait lui-même.
const TOUT = String.raw`(?:\[\\s\\S\]|\.)\*\?`;
const MOTIF = new RegExp(
	[
		String.raw`\\\/\\\*` + TOUT + String.raw`\\\*\\\/`,
		'<!' + '--' + TOUT + '--' + '>',
		String.raw`indexOf\(\s*['"]<!` + '--',
	].join('|'),
);
const LIGNE_DE_COMMENTAIRE = /^\s*(?:\*|\/\/|\/\*)/;

/** Les lignes d'un script qui écrivent un motif de retrait, lues brutes. */
const fautes = (texte) =>
	texte
		.split('\n')
		.map((ligne, i) => [ligne, i + 1])
		.filter(([l]) => !LIGNE_DE_COMMENTAIRE.test(l) && MOTIF.test(l))
		.map(([, n]) => n);

/** Les écritures qui ne retirent pas un commentaire : elles le LISENT, comme un jeton parmi d'autres. */
const EXCEPTIONS = {
	'scripts/lib-manuel-anglais.mjs':
		'le découpage du manuel en jetons : le commentaire y est un jeton, rendu tel quel, ' +
		'entre les balises et le texte — rien n’y est retiré',
};

const B = '\\/\\*';
const F = '\\*\\/';
const H = '<!' + '--';
const cas = [
	[`const s = css.replace(/${B}[\\s\\S]*?${F}/g, '');`, 1],
	[`source = source.replace(/${B}.*?${F}/gs, '');`, 1],
	[`.replace(/${H}[\\s\\S]*?--` + `>/g, (c) => c.replace(/[^\\n]/g, ' '))`, 1],
	[`const COMMENTAIRE_HTML = /${H}[\\s\\S]*?--` + `>/g;`, 1],
	[`const debut = source.indexOf('${H}', i);`, 1],
	//  Cité en commentaire : rien.
	[` *  \`replace(/${H}[\\s\\S]*?--` + `>/g, '')\` laissait passer…`, 0],
	[`//  jamais .replace(/${B}[\\s\\S]*?${F}/g) : la porte`, 0],
	//  Par la porte, ou une donnée d'épreuve qui contient un commentaire : rien.
	['const s = neutraliserCommentairesCss(css);', 0],
	[`t('commentaire ignoré', 0, '${H} <p>x</p> --` + `>');`, 0],
];

const selftest = process.argv.includes('--selftest');
const lus = fichiersSources(RACINE, EXTENSIONS).length;
if (!selftest && !plancherAtteint('Lecture des commentaires', lus, PLANCHER)) process.exit(1);

process.exit(
	controler({
		racine: RACINE,
		extensions: EXTENSIONS,
		temoin: PORTE,
		exceptions: EXCEPTIONS,
		fautes,
		cas,
		ok: 'Lecture des commentaires : aucun motif recopié hors de `lib-commentaires`',
		ko: 'motif(s) de retrait des commentaires écrit(s) à la main dans front/scripts',
		conseil:
			'Un contrôle neutralise les commentaires par `lib-commentaires.mjs` :\n' +
			'  `neutraliserCommentaires` (un composant), `neutraliserCommentairesCss` (du CSS),\n' +
			'  `neutraliserCommentairesHtml` (le balisage) — positions gardées (#3450).',
	}),
);
