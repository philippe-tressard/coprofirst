// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-modales.mjs` (#3452) : un cas sain et un cas fautif par
 * règle — le fond et l'en-tête rendus à la main, une règle commune redéfinie, le
 * titre réécrit en tête du contenu — et ce qui doit rester permis.
 */
import { autotest } from './lib-autotest.mjs';

const GLOBALES = new Set(['modal-overlay', 'modal', 'modal-box', 'modal-header']);

/** La nature de chaque faute, et le compte des modales vues. */
const NATURES = [
	['fond', 'le fond de modale'],
	['entete', "l'en-tête de modale"],
	['css', 'une règle de modale'],
	['titre', 'le titre est réécrit'],
];
const nature = (quoi) => NATURES.find(([, debut]) => quoi.startsWith(debut))?.[0] ?? quoi;

export function autotestModales({ fautesModale }) {
	const { cas, fin } = autotest('lint:modales', (source) => {
		const { trouves, modales } = fautesModale(source, GLOBALES);
		return { fautes: trouves.map((t) => nature(t.quoi)), modales };
	});
	const sain = (n = 1) => ({ fautes: [], modales: n });
	cas(
		'la modale par le composant, titre en prop',
		sain(),
		'<Modale titre="Supprimer">\n\t<p>Sûr ?</p>\n</Modale>',
	);
	cas(
		'Prettier coupe la balise : la modale est vue',
		sain(),
		'<Modale\n\ttitre="Supprimer"\n\ton:fermer={fermer}\n>\n\t<p>Sûr ?</p>\n</Modale>',
	);
	cas(
		'le fond rendu à la main : refusé',
		{ fautes: ['fond'], modales: 0 },
		'<div class="modal-overlay" on:click={fermer}><div class="modal">…</div></div>',
	);
	cas(
		'l’en-tête rendu à la main : refusé',
		{ fautes: ['entete'], modales: 0 },
		'<div class="modal-header"><h3>Titre</h3></div>',
	);
	cas(
		'une règle commune redéfinie, sous-sélecteur compris : refusé',
		{ fautes: ['css'], modales: 0 },
		'<style>\n\t.modal-header h3 {\n\t\tmargin: 0;\n\t}\n</style>',
	);
	cas(
		'une classe `.modal-…` propre à l’écran reste permise',
		{ fautes: [], modales: 0 },
		'<style>\n\t.modal-code {\n\t\tfont-family: monospace;\n\t}\n</style>',
	);
	cas(
		'le titre réécrit en tête du contenu : refusé',
		{ fautes: ['titre'], modales: 1 },
		'<Modale titre="Supprimer">\n\t<h3>Supprimer</h3>\n\t<p>Sûr ?</p>\n</Modale>',
	);
	cas(
		'un intertitre plus bas nomme une section : permis',
		sain(),
		'<Modale titre="Aperçu">\n\t<p>Intro</p>\n\t<h3>Courriel</h3>\n</Modale>',
	);
	cas(
		'le balisage commenté ne compte pas',
		{ fautes: [], modales: 0 },
		'<!-- <div class="modal-overlay"> -->',
	);
	fin();
}
