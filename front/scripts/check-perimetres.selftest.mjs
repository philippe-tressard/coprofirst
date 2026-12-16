// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-perimetres.mjs` (#3452) : un code de périmètre écrit en dur
 * dans le front est refusé — le périmètre par défaut, la convention `bat:` des
 * bâtiments, littérale ou en gabarit —, et ce qui doit rester permis : le mot dans
 * un libellé ou un commentaire, l'appel à la source unique, l'exception déclarée.
 * Une exception qui ne sert plus fait échouer.
 */
import { autotest } from './lib-autotest.mjs';

/** Les fichiers fautifs, et les exceptions mortes, pour des sources `{ chemin: texte }`. */
export function autotestPerimetres({ relever }) {
	const { cas, fin } = autotest('lint:perimetres', (sources, exceptions = {}) => {
		const { fautifs, inutiles } = relever(Object.entries(sources), exceptions);
		return { fautifs: fautifs.map((f) => f.fichier), inutiles };
	});
	const sain = { fautifs: [], inutiles: [] };
	const fautif = (...fichiers) => ({ fautifs: fichiers, inutiles: [] });
	cas('le périmètre par défaut demandé à la source', sain, {
		'a.svelte': 'const p = perimetreParDefaut();\nif (estPerimetreParDefaut(codes)) {}',
	});
	cas('le code « résidence » écrit en dur : refusé', fautif('a.ts'), {
		'a.ts': "const cible = ['résidence'];",
	});
	cas('entre guillemets doubles aussi', fautif('a.svelte'), {
		'a.svelte': '<option value="résidence">Toute la résidence</option>',
	});
	cas('le mot dans un libellé n’est pas un code', sain, {
		'a.svelte': '<p>Toute la résidence est prévenue.</p>',
	});
	cas('un code de bâtiment littéral : refusé', fautif('a.ts'), { 'a.ts': "const p = 'bat:4';" });
	cas('un code de bâtiment composé en gabarit : refusé', fautif('a.ts'), {
		'a.ts': 'const p = `bat:${id}`;',
	});
	cas('un gabarit qui cite une clé entre guillemets : refusé aussi', fautif('a.ts'), {
		'a.ts': "const p = `bat:${lot['batiment']}`;",
	});
	cas('le bâtiment demandé à la source', sain, { 'a.ts': 'const p = perimetreDuBatiment(id);' });
	cas('dans un commentaire, l’explication reste permise', sain, {
		'a.ts': "//  l'écran écrivait 'bat:4' et 'résidence' en dur\nconst x = 1;",
		'b.svelte': "<!-- 'bat:4' -->\n<p>ok</p>",
	});
	cas(
		'l’exception déclarée couvre son fichier, et lui seul',
		fautif('b.ts'),
		{ 'a.ts': "const g = 'résidence';", 'b.ts': "const g = 'résidence';" },
		{ 'a.ts': 'autre axe' },
	);
	cas(
		'une exception qui ne sert plus : refusée',
		{ fautifs: [], inutiles: ['a.ts'] },
		{ 'a.ts': 'const p = perimetreParDefaut();' },
		{ 'a.ts': 'autre axe' },
	);
	fin();
}
