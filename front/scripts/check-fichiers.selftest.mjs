// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-fichiers.mjs` (#3452) : chaque règle de pièce jointe
 * recopiée hors de `#lib/fichiers` a son cas fautif — le test d'image, le nom tiré
 * d'une URL, la liste `accept`, le champ de titre de document, le sélecteur natif,
 * la galerie conditionnée à l'identité —, et ce qui doit rester permis : l'appel à
 * la source, la source elle-même, le commentaire, l'exception servie. Une exception
 * de sélecteur natif qui ne sert plus fait échouer.
 */
import { autotest } from './lib-autotest.mjs';

const NATURES = [
	['image', /test d'extension d'image/],
	['nom', /nom de fichier dérivé/],
	['accept', /liste accept en dur/],
	['titre', /champ de libellé de document/],
	['natif', /sélecteur de fichiers natif/],
	['galerie', /galerie de lecture conditionnée/],
	['morte', /exception de sélecteur natif qui ne sert plus/],
];
const nature = (m) => NATURES.find(([, motif]) => motif.test(m))?.[0] ?? m;

export function autotestFichiers({ relever }) {
	const { cas, fin } = autotest('lint:fichiers', (sources, natifs = {}) =>
		relever(Object.entries(sources), natifs).map(nature),
	);
	cas('les règles demandées à la source', [], {
		'src/a.svelte': 'const img = estImage(f.nom);\nconst nom = nomFichier(url);',
		'src/b.svelte': '<FichiersUpload accept={ACCEPT_DOCUMENTS} avecLibelle />',
	});
	cas('la source elle-même porte les règles', [], {
		'src/lib/fichiers.ts':
			"export const estImage = (n) => /\\.(jpe?g|png)$/i.test(n);\nn.split('/').pop()",
	});
	cas('le test d’image réécrit : refusé', ['image'], {
		'src/a.ts': 'const img = /\\.(jpe?g|png|webp)$/i.test(nom);',
	});
	cas('le nom tiré d’une URL : refusé', ['nom'], {
		'src/a.ts': "const nom = url.split('/').pop();",
	});
	cas('la liste accept en dur : refusée', ['accept'], {
		'src/a.svelte': '<input accept="application/pdf,image/*" />',
	});
	cas('un accept d’import par extension reste permis', [], {
		'src/a.svelte': '<BarreImport accept=".xlsx" />',
	});
	cas('le champ de titre de document réécrit : refusé', ['titre'], {
		'src/a.svelte': '<input placeholder="Titre du document (facultatif)" />',
	});
	cas('un sélecteur natif dans un écran : refusé', ['natif'], {
		'src/a.svelte': '<input type="file" on:change={choisir} />',
	});
	cas(
		'le sélecteur natif d’une exception déclarée',
		[],
		{ 'src/lib/components/Avatar.svelte': '<input type="file" />' },
		{ 'src/lib/components/Avatar.svelte': 'une image unique' },
	);
	cas(
		'une exception de sélecteur natif qui ne sert plus : refusée',
		['morte'],
		{ 'src/lib/components/Avatar.svelte': '<ImageUpload />' },
		{ 'src/lib/components/Avatar.svelte': 'une image unique' },
	);
	cas('la galerie conditionnée à l’auteur : refusée', ['galerie'], {
		'src/a.svelte':
			'{#if annonce.est_auteur}\n\t<PiecesJointes format="grand" {fichiers} />\n{/if}',
	});
	cas('la galerie ouverte à tous, l’action réservée', [], {
		'src/a.svelte':
			'<PiecesJointes format="grand" {fichiers} />\n{#if annonce.est_auteur}\n\t<button>Modifier</button>\n{/if}',
	});
	cas('dans un commentaire, l’explication reste permise', [], {
		'src/a.svelte': '<!-- avant : url.split(\'/\').pop() et <input type="file"> -->\n<p>ok</p>',
		'src/b.ts': '//  on écrivait /\\.(jpe?g)$/ ici\nconst x = 1;',
	});
	fin();
}
