// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-libelles-taches.mjs` (#3452) : les libellés se lisent dans
 * les deux tables de la source unique, et un libellé retapé dans un écran est
 * refusé ; la source elle-même, l'appel à la table, le commentaire et le catalogue
 * d'une autre langue restent permis.
 */
import { autotest } from './lib-autotest.mjs';

const SOURCE = [
	'export const LIBELLE_TACHE: Record<string, string> = {',
	"\tbackup: 'Sauvegarde quotidienne',",
	"\tbascule: 'Bascule actif/standby',",
	'};',
	'export const LIBELLE_ACTION: Record<string, string> = {',
	"\tmaintenance: 'Lancer la purge applicative',",
	'};',
	"export const AUTRE = { x: 'Pas un libellé' };",
].join('\n');

export function autotestLibellesTaches({ libellesDe, relever }) {
	const libelles = libellesDe(SOURCE);
	const { cas, verifier, fin } = autotest('lint:taches', (sources) =>
		relever(Object.entries({ 'lib/taches.ts': SOURCE, ...sources }), libelles),
	);
	verifier('les libellés des deux tables, et d’elles seules', libelles, [
		'Sauvegarde quotidienne',
		'Bascule actif/standby',
		'Lancer la purge applicative',
	]);
	cas('l’écran passe par la table', [], {
		'routes/admin/+page.svelte': '<h3>{LIBELLE_TACHE.backup}</h3>',
	});
	cas(
		'un libellé retapé : refusé, avec sa ligne',
		['routes/admin/+page.svelte:2  « Sauvegarde quotidienne »'],
		{
			'routes/admin/+page.svelte': '<section>\n\t<h3>Sauvegarde quotidienne</h3>\n</section>',
		},
	);
	cas(
		'un libellé d’action retapé : refusé aussi',
		['lib/a.ts:1  « Lancer la purge applicative »'],
		{
			'lib/a.ts': "const b = 'Lancer la purge applicative';",
		},
	);
	cas('dans un commentaire, l’explication reste permise', [], {
		'lib/a.ts': "//  la carte s'appelait « Sauvegarde quotidienne »\nconst x = 1;",
	});
	cas('le catalogue anglais traduit la clé française', [], {
		'lib/i18n/en/admin.ts': "\t'Sauvegarde quotidienne': 'Daily backup',",
	});
	fin();
}
