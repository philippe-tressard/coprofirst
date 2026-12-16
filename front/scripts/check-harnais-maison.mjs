#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Garde-fou — **un autotest se joue par le harnais commun (`lib-autotest.mjs`),
 * jamais par un harnais recopié.**
 *
 * ## Le défaut (#3450, 13/12/2026)
 *
 * Trente-six contrôles réécrivaient le même harnais : un drapeau d'échec, une
 * fonction `t(libellé, attendu, source)` qui compare et imprime PASS ou FAIL,
 * une sortie selon le drapeau. Une copie de harnais diverge comme une autre :
 * l'une compare par `===`, l'autre par `JSON.stringify`, une troisième oublie la
 * sortie non nulle — et un autotest sans cas n'y échoue jamais. Le harnais commun
 * existait (`autotest`) ; rien n'empêchait d'en écrire un de plus.
 *
 * ## Ce qu'il vérifie
 *
 * Toute ligne de CODE d'un script de `front/scripts` qui imprime elle-même le
 * verdict `PASS` d'un cas. La porte doit le faire (témoin). Les scripts qui
 * gardent leur harnais sont nommés un par un dans `HARNAIS_A_MIGRER` : la liste
 * ne fait que baisser, et une entrée qui ne sert plus fait échouer (le script a
 * migré : la retirer dans le même lot).
 *
 * Lancer : node scripts/check-harnais-maison.mjs [--selftest]
 */
import {
	controler,
	fichiersSources,
	lignesPortant,
	plancherAtteint,
} from './lib-source-unique.mjs';

const RACINE = 'scripts';
const EXTENSIONS = ['.mjs', '.cjs', '.js'];
const PORTE = 'scripts/lib-autotest.mjs';

/** Cas zéro : `front/scripts` portait plus de 260 scripts le 16/12/2026. */
const PLANCHER = 150;

//  Le mot s'écrit par morceaux : en clair, ce fichier se relèverait lui-même.
const P = 'PA' + 'SS';
const fautes = lignesPortant(new RegExp(`['"\`]${P}\\b`));

/** Les scripts qui gardent leur harnais (49 le 16/12/2026) — à passer sur `autotest`, ou à justifier. */
const A_MIGRER = 'écrit son propre harnais : à passer sur `autotest` (lib-autotest.mjs, #3450)';
const HARNAIS_A_MIGRER = Object.fromEntries(
	[
		'check-a11y.mjs',
		'check-alias-lib.mjs',
		'check-arbitrages.selftest.mjs',
		'check-archives.mjs',
		'check-badge.mjs',
		'check-casse-libelles.mjs',
		'check-catch-vide.mjs',
		'check-charge-utile.mjs',
		'check-charte-valeurs.mjs',
		'check-clamp.mjs',
		'check-couleurs-ts.mjs',
		'check-csp-servie.mjs',
		'check-e2e-serveur.mjs',
		'check-en-tetes-lus.mjs',
		'check-evenements.mjs',
		'check-exports-morts.mjs',
		'check-fermeture-modale.mjs',
		'check-formats.mjs',
		'check-icones.mjs',
		'check-imports-declares.mjs',
		'check-imports-rattrapes.mjs',
		'check-jour-paris.mjs',
		'check-largeur-saisie.mjs',
		'check-lecture-balises.mjs',
		'check-licence-manifestes.mjs',
		'check-lien-evitement.mjs',
		'check-options-en-double.mjs',
		'check-palette-sombre.mjs',
		'check-pictogrammes.mjs',
		'check-section-nommee.mjs',
		'check-seuil-listes-courtes.mjs',
		'check-statuts.mjs',
		'check-styles-en-ligne.mjs',
		'check-suite-eteignable.mjs',
		'check-sw-enregistre.mjs',
		'check-sw-url.mjs',
		'check-tableaux-scrollables.mjs',
		'check-types-locaux.mjs',
		'check-variables-css.mjs',
		'check-version-servie.mjs',
		'check-vocabulaire-recopie.mjs',
		'check-workflow-envoye.mjs',
		'comparer-rendu.mjs',
		'lib-classes-globales.mjs',
		'lib-commentaires.mjs',
		'lib-etats-evolution.mjs',
		'lib-source-unique.mjs',
		'lib-svelte-check.mjs',
		'tables-clients.mjs',
	].map((f) => [`scripts/${f}`, A_MIGRER]),
);

const cas = [
	[`console.log(\`\${ok ? '${P}' : 'FAIL'}  \${libelle} → \${r}\`);`, 1],
	[`if (r === attendu) console.log(\`${P}  \${libelle}\`);`, 1],
	[`console.log("${P}  " + nom);`, 1],
	//  Cité en commentaire : rien.
	[`//  imprimait \`${P}\` à la main : autotest() le fait`, 0],
	[`/* '${P}' */`, 0],
	//  Par le harnais commun, ou un mot qui ne fait que commencer pareil : rien.
	["const { cas, fin } = autotest('lint:exemple', verdict);", 0],
	[`const nom = '${P}ERELLE';`, 0],
];

const selftest = process.argv.includes('--selftest');
const lus = fichiersSources(RACINE, EXTENSIONS).length;
if (!selftest && !plancherAtteint('Harnais d’autotest', lus, PLANCHER)) process.exit(1);

process.exit(
	controler({
		racine: RACINE,
		extensions: EXTENSIONS,
		temoin: PORTE,
		exceptions: HARNAIS_A_MIGRER,
		fautes,
		cas,
		ok: 'Harnais d’autotest : aucun nouveau hors de `lib-autotest`',
		ko: 'harnais d’autotest écrit(s) à la main dans front/scripts',
		conseil:
			'Un autotest se joue par `autotest(nom, verdict)` (scripts/lib-autotest.mjs) :\n' +
			'  `cas(libellé, attendu, ...args)`, `verifier(libellé, attendu, obtenu)`, `fin()` (#3450).',
	}),
);
