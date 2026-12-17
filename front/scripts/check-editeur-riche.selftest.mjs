// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-editeur-riche.mjs` (#3452) : l'éditeur riche suit l'API du
 * Tiptap installé — la montée 2 → 3 (#724, correctif de sécurité) a changé
 * `setContent` et fait entrer le souligné dans le StarterKit, sans erreur de
 * compilation ni d'exécution.
 */
import { autotest } from './lib-autotest.mjs';

const INCLUSES = new Set(['bold', 'italic', 'underline', 'link', 'bulletlist']);

export function autotestEditeurRiche(fautesDe, inclusesReelles) {
	const { cas, verifier, fin } = autotest(
		'lint:editeur',
		(source) => fautesDe('lib/RichEditor.svelte', source, INCLUSES).length,
	);
	cas(
		'la forme Tiptap 3 de `setContent` : permise',
		0,
		'editor.commands.setContent(html, { emitUpdate: false });',
	);
	cas('la forme Tiptap 2, `false` : refusée', 1, 'editor.commands.setContent(html, false);');
	cas(
		'la forme Tiptap 2, `true`, espacée : refusée',
		1,
		'editor.commands.setContent( html ,  true );',
	);
	cas(
		'un contenu calculé, sans second argument : permis',
		0,
		'editor.commands.setContent(valeur(false));',
	);
	cas(
		'une extension que le StarterKit apporte, importée : refusée',
		1,
		"import Underline from '@tiptap/extension-underline';",
	);
	cas(
		'la même, chargée à la demande : refusée',
		1,
		"const { default: Underline } = await import( '@tiptap/extension-underline');",
	);
	cas(
		'un nom à tiret, rapproché sans tiret : refusé',
		1,
		"import BulletList from '@tiptap/extension-bullet-list';",
	);
	cas(
		'une extension hors du StarterKit : permise',
		0,
		"import Placeholder from '@tiptap/extension-placeholder';",
	);
	verifier(
		'le StarterKit installé est lu, et il apporte le souligné (#724)',
		inclusesReelles.has('underline') && inclusesReelles.size >= 10,
		true,
	);
	fin();
}
