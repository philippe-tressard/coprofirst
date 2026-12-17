// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest du relevé de `check-teinte-perimetre.mjs` (#3452) : le prédicat de tête,
 * le corps d'`estRegroupement` et la normalisation d'un code ne s'écrivent qu'à
 * `src/lib/perimetres/teinte.ts` (#3458, #3510). Le reste du script éprouve `teinte.ts`
 * lui-même, sur la forme d'arbre du seed.
 */
import { autotest } from './lib-autotest.mjs';

const PORTE = 'src/lib/perimetres/teinte.ts';
const REGROUPEMENT = 'p.parent === null && !p.selectionnable';
const TETE = 'p.parent === null || estRegroupement(p)';
const CLE = "(code ?? '').trim().toLowerCase()";
const porte = [PORTE, `${REGROUPEMENT}\n${TETE}\n${CLE}`];
const tous = [
	'le corps d’`estRegroupement`',
	'le prédicat de tête',
	'la normalisation d’un code (`cle`)',
];

export function autotestTeintePerimetre(ecrituresHorsPorte) {
	const { cas, fin } = autotest('lint:teinte', ecrituresHorsPorte);
	cas(
		'les trois corps à leur porte seulement : permis',
		[],
		[porte, ['src/lib/a.ts', 'import { cle }']],
	);
	cas(
		'#3458 : `estRegroupement` recopié dans `libelles.ts`',
		[['le corps d’`estRegroupement`', [PORTE, 'src/lib/perimetres/libelles.ts']]],
		[porte, ['src/lib/perimetres/libelles.ts', `const r = (n) => n.${REGROUPEMENT.slice(2)}`]],
	);
	cas(
		'#3510 : `cle()` réécrite dans `arbre.ts`',
		[['la normalisation d’un code (`cle`)', [PORTE, 'src/lib/perimetres/arbre.ts']]],
		[porte, ['src/lib/perimetres/arbre.ts', CLE]],
	);
	cas(
		'le prédicat de tête écrit ailleurs seulement : refusé',
		[['le prédicat de tête', ['src/lib/perimetres/arbre.ts']]],
		[
			[PORTE, `${REGROUPEMENT}\n${CLE}`],
			['src/lib/perimetres/arbre.ts', TETE],
		],
	);
	cas(
		'disparu de partout : refusé, jamais compté juste',
		tous.map((nom) => [nom, []]),
		[[PORTE, 'export {}']],
	);
	cas(
		'une écriture sur plusieurs lignes est reconnue',
		[['le corps d’`estRegroupement`', [PORTE, 'src/x.ts']]],
		[porte, ['src/x.ts', 'parent === null && !\n\tnoeud.selectionnable']],
	);
	fin();
}
