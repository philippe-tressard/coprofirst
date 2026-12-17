// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-options-publication.mjs` (#3452) : les glyphes des options
 * d'une publication vivent dans UNE table, distincts, jamais recopiés dans les
 * composants qui les rendent, et le crayon ne dit plus « Brouillon ».
 */
import { autotest } from './lib-autotest.mjs';

//  La table écrit ses glyphes en échappement : on le compose, pour ne pas l'écrire.
const echappe = (code) => `${String.fromCharCode(92)}u{${code}}`;
const table = (...options) =>
	`export const OPTIONS = [\n${options
		.map(
			([cle, glyphe]) =>
				`\t{\n\t\tcle: '${cle}',\n\t\tlibelle: 'x',\n\t\tglyphe: '${glyphe}',\n\t},`,
		)
		.join('\n')}\n];`;

export function autotestOptionsPublication(regles) {
	const { cas, fin } = autotest('lint:options-publication', (nom, ...args) => regles[nom](...args));
	cas(
		'un glyphe en échappement est résolu',
		'📌',
		'glypheDe',
		table(['epingle', echappe('1F4CC')]),
		'epingle',
	);
	cas(
		'la forme réelle : échappement suivi du sélecteur de variante',
		'🛡',
		'glypheDe',
		table(['brouillon', `${echappe('1F6E1')}\u{FE0F}`]),
		'brouillon',
	);
	cas('un glyphe écrit tel quel', '⚡', 'glypheDe', table(['urgente', '⚡']), 'urgente');
	cas(
		'une clé absente : la table a changé de forme',
		null,
		'glypheDe',
		table(['urgente', '⚡']),
		'epingle',
	);
	cas(
		'une clé sans glyphe : null, pas le glyphe de la suivante',
		null,
		'glypheDe',
		`{ cle: 'epingle', libelle: 'x' },${' '.repeat(400)}{ cle: 'urgente', glyphe: '⚡' }`,
		'epingle',
	);
	cas('deux options au même glyphe : refusé', ['epingle', 'brouillon'], 'doublon', [
		['epingle', '📌'],
		['urgente', '⚡'],
		['brouillon', '📌'],
	]);
	cas('des glyphes distincts : permis', null, 'doublon', [
		['epingle', '📌'],
		['urgente', '⚡'],
	]);
	cas(
		'un glyphe recopié dans un composant : refusé',
		['urgente'],
		'enDur',
		'<script>\n\timport { optionPublication } from "#lib/options-publication.ts";\n</script>\n<span>⚡ Urgent</span>',
		[
			['epingle', '📌'],
			['urgente', '⚡'],
		],
	);
	cas(
		'un glyphe cité dans un commentaire : permis',
		[],
		'enDur',
		'<!-- la punaise 📌 vient de la table -->\n<script>\n\t// ⚡ aussi\n</script>',
		[
			['epingle', '📌'],
			['urgente', '⚡'],
		],
	);
	cas(
		'le crayon pour « Brouillon » : refusé',
		[2],
		'crayonsBrouillon',
		'<p>x</p>\n<span>✏️ Brouillon</span>',
	);
	cas(
		'le crayon pour « Modifier » : permis',
		[],
		'crayonsBrouillon',
		'<button>✏️ Modifier</button>',
	);
	cas('« brouillon » sans crayon : permis', [], 'crayonsBrouillon', '<span>🛡 Brouillon</span>');
	cas('le crayon commenté : permis', [], 'crayonsBrouillon', '<!-- ✏️ Brouillon, avant -->');
	fin();
}
