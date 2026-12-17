// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-classes-nues.mjs` (#3452) : une classe employée sans définition,
 * ni chez le composant ni dans la charte, laisse l'écran NU (les pastilles de v2.67.11) ;
 * un `:global(.x)` de premier niveau sur une classe de la charte déborde sur tout le site
 * (#562).
 */
import { autotest } from './lib-autotest.mjs';

const CHARTE = new Set(['btn', 'badge-green', 'pill']);

export function autotestClassesNues({ classesDefinies, bilan }) {
	const essais = {
		definies: (css) => [...classesDefinies(css)],
		bilan: (source) => bilan(source, CHARTE),
	};
	const { cas, fin } = autotest('lint:classes-nues', (nom, ...args) => essais[nom](...args));
	//  Ce qu'une feuille définit.
	cas('les classes d’une feuille', ['a', 'b-c'], 'definies', '.a { x: 1 } .b-c:hover { y: 2 }');
	cas(
		'#491 : une classe citée en commentaire n’est PAS définie',
		['a'],
		'definies',
		'/* .pill a été retirée */ .a { x: 1 }',
	);
	//  Le relevé d'un composant.
	cas(
		'la pastille nue (v2.67.11) : style resté dans l’autre fichier',
		{ employees: ['pastille'], nues: ['pastille'], fuites: [] },
		'bilan',
		'<span class="pastille">x</span>',
	);
	cas(
		'définie chez lui : permise',
		{ employees: ['pastille'], nues: [], fuites: [] },
		'bilan',
		'<span class="pastille">x</span>\n<style>\n.pastille { color: red; }\n</style>',
	);
	cas(
		'portée par la charte : permise',
		{ employees: ['btn', 'pill'], nues: [], fuites: [] },
		'bilan',
		'<button class="btn pill">x</button>',
	);
	cas(
		'`class:x={…}` est une classe employée',
		{ employees: ['actif'], nues: ['actif'], fuites: [] },
		'bilan',
		'<li class:actif={a}>x</li>',
	);
	cas(
		'une classe calculée n’est pas devinée',
		{ employees: [], nues: [], fuites: [] },
		'bilan',
		'<li class="{c}">x</li>',
	);
	cas(
		'un commentaire de balisage ne l’emploie pas',
		{ employees: [], nues: [], fuites: [] },
		'bilan',
		'<!-- jamais <button class="fantome"> ici -->',
	);
	cas(
		'commentée dans son `<style>` : nue quand même',
		{ employees: ['zone'], nues: ['zone'], fuites: [] },
		'bilan',
		'<div class="zone">x</div>\n<style>\n/* .zone { gap: 0 } */\n</style>',
	);
	cas(
		'#562 : `:global(.badge-green)` de premier niveau, refusé',
		{ employees: [], nues: [], fuites: [':global(.badge-green)'] },
		'bilan',
		'<style>\n:global(.badge-green) { color: red; }\n</style>',
	);
	cas(
		'imbriqué sous un ancêtre scopé : permis',
		{ employees: ['carte'], nues: [], fuites: [] },
		'bilan',
		'<div class="carte">x</div>\n<style>\n.carte :global(.badge-green) { color: red; }\n</style>',
	);
	cas(
		'un `:global()` hors charte (HTML injecté) : permis',
		{ employees: [], nues: [], fuites: [] },
		'bilan',
		'<style>\n:global(.tiptap) { margin: 0; }\n</style>',
	);
	fin();
}
