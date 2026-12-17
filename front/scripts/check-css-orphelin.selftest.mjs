// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-css-orphelin.mjs` (#3452) : un sélecteur qui ne style plus rien
 * est le reste d'un balisage parti ; un composant à classe interpolée est un composant
 * où svelte-check se tait (#810). Le relevé des feuilles globales s'éprouve dans
 * `lib-classes-globales.mjs`.
 */
import { autotest } from './lib-autotest.mjs';

const ORPHELIN = (sel) => `Warn: Unused CSS selector "${sel}" (svelte)`;
const rapport = (...entrees) => [
	...entrees.flatMap(([chemin, message]) => [`/w/front/${chemin}`, message, '']),
	`svelte-check found 0 errors and ${entrees.length} warnings`,
];
const sansListe = ({ fautifs, inutiles }) => ({ fautifs, inutiles });

export function autotestCssOrphelin({ bilanOrphelins, aveugle }) {
	const essais = {
		bilan: (lignes, tolerances) => sansListe(bilanOrphelins(lignes, tolerances)),
		aveugle,
	};
	const { cas, fin } = autotest('lint:css-orphelin', (nom, ...args) => essais[nom](...args));
	cas(
		'un sélecteur orphelin : refusé, avec son lieu',
		{
			fautifs: [{ fichier: 'src/lib/components/A.svelte', ligne: '40', selecteur: '.reste' }],
			inutiles: [],
		},
		'bilan',
		rapport(['src/lib/components/A.svelte:40:2', ORPHELIN('.reste')]),
		{},
	);
	cas('un rapport sans orphelin : rien', { fautifs: [], inutiles: [] }, 'bilan', rapport(), {});
	cas(
		'un avertissement d’une autre famille : ignoré',
		{ fautifs: [], inutiles: [] },
		'bilan',
		rapport(['src/A.svelte:1:1', 'Warn: A form label must be associated with a control (svelte)']),
		{},
	);
	cas(
		'toléré par son sélecteur : permis',
		{ fautifs: [], inutiles: [] },
		'bilan',
		rapport(['src/A.svelte:3:1', ORPHELIN('.tiers')]),
		{ '.tiers': 'raison' },
	);
	cas(
		'une tolérance qui ne sert plus : refusée',
		{ fautifs: [], inutiles: ['.partie'] },
		'bilan',
		rapport(),
		{ '.partie': 'raison' },
	);
	//  Un composant aveugle : svelte-check n'y déclare plus aucun sélecteur inutilisé.
	cas(
		'`<style>` et classe interpolée : aveugle',
		true,
		'aveugle',
		'<p class="a {b}">x</p>\n<style>\n.a {}\n</style>',
	);
	cas(
		'sans `<style>`, rien à perdre de vue (`CarteListe`, 10/10/2026)',
		false,
		'aveugle',
		'<div class="carte-liste {classes}">x</div>',
	);
	cas(
		'une classe littérale : mesuré',
		false,
		'aveugle',
		'<p class="a">x</p>\n<style>\n.a {}\n</style>',
	);
	cas(
		'le motif cité en commentaire ne compte pas (06/09/2026)',
		false,
		'aveugle',
		'<!-- class="toast toast-{t.type}" -->\n<p class:a={b}>x</p>\n<style>\n.a {}\n</style>',
	);
	cas(
		'ni dans un commentaire de script',
		false,
		'aveugle',
		'<script>\n// class="toast {t}"\n</script>\n<p>x</p>\n<style>\np {}\n</style>',
	);
	fin();
}
