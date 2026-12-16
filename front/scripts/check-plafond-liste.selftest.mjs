// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-plafond-liste.mjs` (#3452) : un même nombre qui coupe une liste
 * ET sert de seuil (`>`, `>=`) est refusé ; une coupe seule (une date tronquée), un
 * seuil d'un autre nombre, un plafond importé ou raconté en commentaire restent permis.
 */
import { autotest } from './lib-autotest.mjs';

export function autotestPlafondListe(relever) {
	const { cas, fin } = autotest('lint:plafond-liste', (sources) =>
		relever(Object.entries(sources)),
	);
	cas(
		'le motif de #1076 : 5 coupe et compare, refusé',
		{ examines: 1, fautes: [{ relatif: 'a.svelte', n: '5' }] },
		{ 'a.svelte': 'items.slice(0, 5)\ncol.total > 5 ? `+${col.total - 5}` : col.total' },
	);
	cas(
		'`>=` aussi',
		{ examines: 1, fautes: [{ relatif: 'a.svelte', n: '3' }] },
		{ 'a.svelte': 'l.slice(0, 3); if (l.length >= 3) plus = true;' },
	);
	cas(
		'une date tronquée seule : permise',
		{ examines: 1, fautes: [] },
		{ 'a.svelte': 'd.toISOString().slice(0, 10)' },
	);
	cas(
		'un seuil d’un autre nombre : permis',
		{ examines: 1, fautes: [] },
		{ 'a.svelte': 'l.slice(0, 5); if (n > 50) x();' },
	);
	cas(
		'le plafond nommé et importé : permis',
		{ examines: 0, fautes: [] },
		{ 'a.svelte': 'l.slice(0, PLAFOND); if (l.length > PLAFOND) x();' },
	);
	cas(
		'la comparaison racontée en commentaire : permise',
		{ examines: 1, fautes: [] },
		{ 'a.svelte': 'l.slice(0, 5);\n// coupait à 5, puis testait total > 5\n' },
	);
	cas(
		'un écran sans coupe n’est pas examiné',
		{ examines: 0, fautes: [] },
		{ 'a.svelte': '<p />' },
	);
	fin();
}
