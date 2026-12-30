// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-accordeon.mjs` (#3452) : `#lib/accordeon.ts` — un seul bloc
 * déplié à la fois (30/09/2026), et ses deux EXCEPTIONS arbitrées, qu'une réécriture
 * pressée effacerait : une carte en correction reste ouverte quand une autre liste prend
 * la main ; un membre détruit rend la main. Puis le relevé qui refuse un état
 * d'ouverture tenu par un `Set`. La forme `<details>` est éprouvée par
 * `e2e/accordeon.spec.ts`.
 */
import { basculer, listeMembre, membre, ouvertOuSeul } from '../src/lib/accordeon.ts';
import { autotest } from './lib-autotest.mjs';

/** Ouvrir B dans le groupe de A : l'état de [A, B]. */
function deuxMembres() {
	let a = true;
	let b;
	const ma = membre('reponses', () => (a = false));
	const mb = membre('reponses', () => (b = false));
	ma.prendre();
	b = true;
	mb.prendre();
	mb.liberer();
	ma.liberer();
	return [a, b];
}

/** Un membre neuf, après que les précédents ont rendu la main : reste-t-il ouvert ? */
function membreApresLiberation() {
	const ma = membre('reponses', () => {});
	ma.prendre();
	ma.liberer();
	let c = true;
	const mc = membre('reponses', () => (c = false));
	mc.liberer();
	return c;
}

/** Deux listes du même groupe : la liste en correction, puis la liste lue. */
function deuxListes() {
	let conseil = { ouvert: 2, edite: 2 };
	let syndic = { ouvert: null, edite: null };
	const lc = listeMembre(
		'annuaires',
		() => conseil,
		(e) => (conseil = e),
	);
	const ls = listeMembre(
		'annuaires',
		() => syndic,
		(e) => (syndic = e),
	);
	lc.ouvrir(conseil);
	ls.ouvrir({ ouvert: 0, edite: null });
	const correctionGardee = conseil;
	lc.ouvrir({ ouvert: 1, edite: null });
	const lueRepliee = syndic;
	lc.liberer();
	ls.liberer();
	return { correctionGardee, lueRepliee };
}

export function autotestAccordeon(setsOuverture) {
	const seul = (liste, choix) => ouvertOuSeul(liste, choix, (e, c) => e === c);
	const essais = {
		basculer,
		seul,
		deuxMembres,
		membreApresLiberation,
		deuxListes,
		sets: setsOuverture,
	};
	const { cas, fin } = autotest('lint:accordeon', (nom, ...args) => essais[nom](...args));
	//  L'état pur.
	cas('ouvrir un bloc', 3, 'basculer', null, 3);
	cas('en ouvrir un autre remplace le premier', 5, 'basculer', 3, 5);
	cas('recliquer le ferme', null, 'basculer', 5, 5);
	//  L'élément seul de sa liste s'ouvre sans clic, et reste fermé si on l'a fermé (#4364).
	cas('rien de choisi, un seul élément : ouvert', 7, 'seul', [7], undefined);
	cas('rien de choisi, deux éléments : aucun', null, 'seul', [7, 8], undefined);
	cas('le choisi', 8, 'seul', [7, 8], 8);
	cas('replié à la main, même seul : fermé', null, 'seul', [7], null);
	cas('le choisi a quitté la liste, il en reste un : lui', 7, 'seul', [7], 8);
	cas('le choisi a quitté la liste, il en reste deux : aucun', null, 'seul', [7, 9], 8);
	//  Les groupes.
	cas('ouvrir B replie A', [false, true], 'deuxMembres');
	cas('un membre détruit a rendu la main', true, 'membreApresLiberation');
	//  Les listes, et l'exception de la correction.
	cas(
		'une carte en correction reste ouverte ; une carte lue se replie',
		{ correctionGardee: { ouvert: 2, edite: 2 }, lueRepliee: { ouvert: null, edite: null } },
		'deuxListes',
	);
	//  Le relevé : aucun état d'ouverture en `Set` (archives, kanban, diagnostics, 30/09/2026).
	cas(
		'`expandedIds: Set<number>` : refusé',
		['expandedIds'],
		'sets',
		'let expandedIds: Set<number> = new Set();',
	);
	cas(
		'`ouverts = new Set<string>()` : refusé',
		['ouverts'],
		'sets',
		'let ouverts = new Set<string>();',
	);
	cas(
		'`const sectionsDepliees = new Set()` : refusé',
		['sectionsDepliees'],
		'sets',
		'const sectionsDepliees = new Set();',
	);
	cas('un identifiant d’ouverture : permis', [], 'sets', 'let ouvert: number | null = null;');
	cas('un `Set` qui ne dit pas une ouverture : permis', [], 'sets', 'const vus = new Set();');
	cas('`new SetLike()` n’est pas un `Set`', [], 'sets', 'let ouverts = new SetLike();');
	fin();
}
