// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-balises.mjs` (#3452) : une balise ouvrante fermée avant ses
 * attributs les fait partir EN TEXTE à l'écran — vu en production le 18/08/2026, sur
 * deux cartes, sans que `svelte-check` ni le build ne disent rien.
 */
import { autotest } from './lib-autotest.mjs';

export function autotestBalises(fermeesTropTot) {
	const { cas, fin } = autotest('lint:balises', (texte) => fermeesTropTot(texte));
	cas(
		'l’incident du 18/08 : `class:` après le `>`',
		[[1, 2, 'class:expanded={ouvert}']],
		'<div class="carte">\n\tclass:expanded={ouvert}\n',
	);
	cas(
		'une balise fermée à la fin de sa liste d’attributs : permise',
		[],
		'<div\n\tclass="carte"\n\tclass:expanded={ouvert}\n>\n\tContenu\n</div>',
	);
	cas(
		'chaque nature d’attribut est vue',
		[
			[1, 2, 'on:click={ouvrir}'],
			[3, 4, 'bind:value={v}'],
			[5, 6, 'aria-label="Fermer"'],
			[7, 8, '{...$$restProps}'],
		],
		'<a href="/">\non:click={ouvrir}\n<b x>\nbind:value={v}\n<i y>\naria-label="Fermer"\n<u z>\n{...$$restProps}',
	);
	cas(
		'les lignes vides entre les deux sont sautées',
		[[1, 4, 'role="button"']],
		'<p a>\n\n  \nrole="button"',
	);
	cas('une balise auto-fermante : permise', [], '<Icone nom="x" />\nclass:actif={a}');
	cas('une balise fermante : permise', [], '</div>\nclass:actif={a}');
	cas('un commentaire qui finit par `>` : permis', [], '<!-- note -->\nclass:actif={a}');
	cas('du texte après une balise : permis', [], '<p class="x">\n\tLe rôle de chacun\n</p>');
	cas(
		'des fins de ligne Windows',
		[[1, 2, 'style="color: red"']],
		'<p a>\r\nstyle="color: red"\r\n',
	);
	fin();
}
