/**
 *  **Le contexte d'une clé de traduction** — quand un même mot français porte deux notions
 *  que l'anglais dit de deux mots (#3382, mécanisme de #3333).
 *
 *  La clé du catalogue est le libellé français (`standards/11` §8) : « Titre » ne reçoit
 *  qu'un anglais. Or le titre d'une affaire se dit « Title », celui d'une rubrique ou d'une
 *  consigne « Heading » (décision du 13/12/2026, glossaire `titre` / `titre_de_rubrique`).
 *  La clé de la notion minoritaire porte donc son contexte, collé derrière une barre :
 *  `$t('Titre|rubrique')`. En français — et pour toute clé sans traduction —, le contexte
 *  disparaît : l'écran lit « Titre ».
 *
 *  Le contexte est un mot en minuscules, sans espace, collé à la barre : « A | B » (un
 *  en-tête d'import qui énumère ses colonnes) n'en a pas. PUR : lu par `#lib/i18n` au rendu
 *  et par `lint:catalogue` (`catalogue-contextes.mjs`), qui tient la liste des clés à
 *  contexte et les fichiers où chacune sert.
 */

//  🔴 Le caractère d'avant la barre est CAPTURÉ, jamais lu par un lookbehind `(?<=…)` : Safari
//  ne le connaît que depuis la 16.4, et avant, c'est une erreur de syntaxe — le module entier
//  est refusé, et avec lui le squelette racine : un iPad ancien ne voyait plus que « Le site
//  n'a pas pu s'afficher » (#4191). 🔒 `npm run lint:navigateurs-anciens`, sur le bundle.
const MOTIF = /(\S)\|([a-z][a-z-]*)$/;

/** Le contexte d'une clé (`'rubrique'` pour `'Titre|rubrique'`), `null` sans contexte. */
export function contexteDe(cle: string): string | null {
	return MOTIF.exec(cle)?.[2] ?? null;
}

/** La clé sans son contexte : le texte français affiché. */
export function sansContexte(cle: string): string {
	return cle.replace(MOTIF, '$1');
}
