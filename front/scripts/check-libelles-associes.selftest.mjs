// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-libelles-associes.mjs` (#3452) : un `<label>` posé devant un
 * groupe n'associe rien, et le lecteur d'écran se tait (#561). Le rapport a la forme
 * réelle de `svelte-check` : l'emplacement une ligne au-dessus du message.
 */
import { autotest } from './lib-autotest.mjs';

const LABEL = 'Warn: A form label must be associated with a control (svelte)';
const rapport = (...entrees) => [
	...entrees.flatMap(([chemin, message]) => [`/w/front/${chemin}`, message, '']),
	`svelte-check found 0 errors and ${entrees.length} warnings`,
];

export function autotestLibellesAssocies(bilan) {
	const { cas, fin } = autotest('lint:libelles', bilan);
	cas(
		'l’incident de #561 : un libellé devant un groupe est refusé',
		{ fautifs: ['src/routes/(app)/x/+page.svelte:12'], inutiles: [] },
		rapport(['src/routes/(app)/x/+page.svelte:12:3', LABEL]),
		{},
	);
	cas('aucun avertissement : rien à redire', { fautifs: [], inutiles: [] }, rapport(), {});
	cas(
		'une autre famille d’avertissements n’est pas la sienne',
		{ fautifs: [], inutiles: [] },
		rapport(['src/lib/A.svelte:4:1', 'Warn: Unused CSS selector ".x" (svelte)']),
		{},
	);
	cas(
		'un libellé toléré et déclaré passe',
		{ fautifs: [], inutiles: [] },
		rapport(['src/lib/A.svelte:7:2', LABEL]),
		{ 'src/lib/A.svelte:7': 'raison' },
	);
	cas(
		'une tolérance qui ne sert plus est refusée',
		{ fautifs: [], inutiles: ['src/lib/A.svelte:7'] },
		rapport(),
		{ 'src/lib/A.svelte:7': 'raison' },
	);
	cas(
		'toléré à une autre ligne : refusé, et la tolérance est inutile',
		{ fautifs: ['src/lib/A.svelte:8'], inutiles: ['src/lib/A.svelte:7'] },
		rapport(['src/lib/A.svelte:8:2', LABEL]),
		{ 'src/lib/A.svelte:7': 'raison' },
	);
	fin();
}
