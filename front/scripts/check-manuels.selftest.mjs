// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-manuels.mjs` (#3452) : un balisage que le navigateur répare en
 * silence est refusé, un balisage bien formé passe. La décision est asynchrone (le
 * parseur de Prettier) : chaque verdict est attendu, puis comparé.
 */
import { autotest } from './lib-autotest.mjs';

export async function autotestManuels(erreurDeBalisage) {
	//  Le verdict est déjà calculé (attendu) : le harnais ne fait que comparer.
	const { cas: verifier, fin } = autotest('lint:manuels', (obtenu) => obtenu);
	const refuse = async (libelle, html) =>
		verifier(libelle, true, (await erreurDeBalisage(html, 'manuel.html')) !== null);
	const permis = async (libelle, html) =>
		verifier(libelle, null, await erreurDeBalisage(html, 'manuel.html'));

	await refuse(
		'une balise fermée sans avoir été ouverte : refusé',
		'<div><p>texte</span></p></div>',
	);
	await refuse('des balises croisées : refusé', '<section><div></section></div>');
	await permis(
		'un document bien formé',
		'<!doctype html><html><body><h2>Accès</h2><p>Texte.</p></body></html>',
	);
	await permis('une liste sans `</li>` (permis par HTML)', '<ul><li>un<li>deux</ul>');
	verifier(
		'l’erreur dit le lieu',
		true,
		/^ \(ligne \d+, colonne \d+\) : /.test(
			(await erreurDeBalisage('<div>\n</span></div>', 'm.html')) ?? '',
		),
	);
	fin();
}
