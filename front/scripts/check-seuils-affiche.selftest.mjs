// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-seuils-affiche.mjs` (#3452) : les seuils de format d'une
 * affiche de hall, écrits côté API et côté écran, disent la même chose — sinon
 * l'écran annonce un feuillet que l'API ne produira pas.
 */
import { autotest } from './lib-autotest.mjs';

const API = `
SEUILS_FORMAT: tuple[tuple[str, int], ...] = (
    ("a7", 420),
    ("a6", 750),
    ("a4", 1700),
)
`;
const ECRAN = "\tconst SEUILS: [string, number][] = [\n\t\t['A7', 420],\n\t\t['A6', 750],\n\t];\n";

export function autotestSeuilsAffiche({ seuilsApi, seuilsFront, comparer }) {
	const { cas, verifier, fin } = autotest(
		'lint:seuils-affiche',
		(api, front) => comparer(api, front, 'SEUILS_FORMAT', 'SEUILS').ecarts.length,
	);
	verifier('la table de l’API est lue, A4 compris', seuilsApi(API, 'SEUILS_FORMAT'), [
		['A7', 420],
		['A6', 750],
		['A4', 1700],
	]);
	verifier('la table de l’écran est lue', seuilsFront(ECRAN, 'SEUILS'), [
		['A7', 420],
		['A6', 750],
	]);
	verifier(
		'une table absente rend `null`, jamais une liste vide',
		[seuilsApi(API, 'SEUILS_FORMAT_AVEC_PHOTOS'), seuilsFront(ECRAN, 'SEUILS_AVEC_PHOTOS')],
		[null, null],
	);
	const A = [
		['A7', 420],
		['A6', 750],
		['A4', 1700],
	];
	cas('les deux côtés d’accord, l’A4 sans jumeau : permis', 0, A, [
		['A7', 420],
		['A6', 750],
	]);
	cas('un seuil qui diverge : refusé', 1, A, [
		['A7', 420],
		['A6', 760],
	]);
	cas('un format absent de l’écran : refusé (compte et format)', 2, A, [['A7', 420]]);
	cas('un format de trop à l’écran : refusé', 1, A, [
		['A7', 420],
		['A6', 750],
		['A5', 1220],
	]);
	cas('un format renommé : refusé', 1, A, [
		['A7', 420],
		['A5', 750],
	]);
	verifier(
		'le bilan nomme chaque seuil prévisible, sans l’A4',
		comparer(A, A.slice(0, 2), 'SEUILS_FORMAT', 'SEUILS').bilan,
		'SEUILS A7≤420 · A6≤750',
	);
	fin();
}
