// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-styles-nus.mjs` (#3452) : un écran ne refait pas à la main ce que
 * la charte porte déjà — sélecteur d'élément nu (volet A), `style="…"` qui recompose une
 * classe (B) ou redit la sienne (B bis), règle qualifiée qui recompose la peau d'un
 * champ (C, #593). Les fonctions de lecture s'éprouvent dans `lib-analyse-styles`.
 */
import { autotest } from './lib-autotest.mjs';

const ACTIONS = {
	nom: 'form-actions',
	regle: '.form-actions',
	proprietes: ['display', 'justify-content'],
	mode: 'valeurs',
	quoi: 'l’alignement',
	remede: 'R1',
	reference: new Map([
		['display', 'flex'],
		['justify-content', 'flex-end'],
	]),
};
const PEAU = {
	nom: 'controle-saisie',
	regle: '.field input',
	proprietes: ['border', 'padding'],
	mode: 'proprietes',
	elements: ['input', 'select', 'textarea'],
	quoi: 'la peau d’un champ',
	remede: 'R2',
	reference: new Map(),
};
const STRUCTURE = { field: ['display', 'gap'] };
const fautes = (r) => ({ ...r, fautes: r.fautes.map((f) => [f.suffixe, f.ligne]) });

export function autotestStylesNus({ releveDuFichier, recompose, resoudreVariables }) {
	const essais = {
		releve: (source) => fautes(releveDuFichier(source, [ACTIONS, PEAU], STRUCTURE)),
		recompose: (sig, decl) => recompose(sig, new Map(decl)),
		resoudre: (decl, racine) => [...resoudreVariables(new Map(decl), new Map(racine))],
	};
	const { cas, fin } = autotest('lint:styles', (nom, ...args) => essais[nom](...args));
	const vide = { fautes: [], stylesLus: 0, reglesSaisieLues: 0, illisibles: [] };
	//  La recomposition : toutes les propriétés ET les mêmes valeurs, en mode `valeurs`.
	cas('mode valeurs, recomposée', ['display', 'justify-content'], 'recompose', ACTIONS, [
		['display', 'flex'],
		['justify-content', 'flex-end'],
	]);
	cas('mode valeurs, une valeur ajustée : permise', [], 'recompose', ACTIONS, [
		['display', 'flex'],
		['justify-content', 'center'],
	]);
	cas('mode propriétés, une seule suffit', ['padding'], 'recompose', PEAU, [['padding', '0']]);
	//  La référence se lit sur `:root` (18/08/2026) : sinon elle vaut la chaîne `var(…)`.
	cas(
		'un jeton se résout contre `:root`',
		[['max-width', '720px']],
		'resoudre',
		[['max-width', 'var(--largeur-saisie)']],
		[['--largeur-saisie', '720px']],
	);
	cas(
		'un jeton inconnu reste tel quel',
		[['gap', 'var(--x)']],
		'resoudre',
		[['gap', 'var(--x)']],
		[],
	);
	//  Le relevé d'un composant.
	cas(
		'un composant propre : rien',
		{ ...vide, stylesLus: 1 },
		'releve',
		'<p style="color: red">x</p>',
	);
	cas(
		'A : `input { … }` nu',
		{ ...vide, fautes: [[':input', 3]] },
		'releve',
		'<p>x</p>\n<style>\ninput { width: 100%; }\n</style>',
	);
	cas(
		'A : qualifié, il n’est plus nu (et le volet C le lit)',
		{ ...vide, reglesSaisieLues: 1 },
		'releve',
		'<style>\n.champ input { width: 100%; }\n</style>',
	);
	cas(
		'B : la rangée d’actions refaite en ligne (#425)',
		{ ...vide, stylesLus: 1, fautes: [['::form-actions', 2]] },
		'releve',
		'<p>x</p>\n<div style="display: flex; justify-content: flex-end">y</div>',
	);
	cas(
		'B : une signature qui vise un champ ne s’applique pas à un `<div>`',
		{ ...vide, stylesLus: 1 },
		'releve',
		'<div style="padding: 0">y</div>',
	);
	cas(
		'B bis : `.field` qui redit son `gap`',
		{ ...vide, stylesLus: 1, fautes: [['::redite-classe', 1]] },
		'releve',
		'<div class="field" style="gap: 4px">y</div>',
	);
	cas(
		'C (#593) : `.zone input` recompose la peau',
		{ ...vide, reglesSaisieLues: 1, fautes: [['::style:controle-saisie', 2]] },
		'releve',
		'<style>\n.zone input { padding: 2px; }\n</style>',
	);
	cas(
		'C : une signature sans élément de saisie ne vise pas une règle de champ',
		{ ...vide, reglesSaisieLues: 1 },
		'releve',
		'<style>\n.zone input { display: flex; justify-content: flex-end; }\n</style>',
	);
	cas(
		'un `style=` cité en commentaire n’est pas lu',
		vide,
		'releve',
		'<!-- <div style="display: flex; justify-content: flex-end"> -->',
	);
	fin();
}
