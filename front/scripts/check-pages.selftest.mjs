// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-pages.mjs` (#3452) : la table recopiée (volet 1) et les
 * valeurs par défaut écrites à la main (volet 2), chacune avec ce qui reste permis.
 */
import { autotest } from './lib-autotest.mjs';

const IDS = ['faq', 'annuaire', 'tickets', 'admin'];

/** La nature de chaque valeur recopiée, et les identifiants déclarés. */
const nature = (motif) =>
	motif.includes('absente de la table')
		? 'absente'
		: motif.includes('écrites en dur')
			? 'en-dur'
			: 'autre-page';

export function autotestPages({ fautesPages }) {
	const { cas, fin } = autotest('lint:pages', (source) => {
		const { appels, defauts, cites } = fautesPages(source, IDS);
		return { appels, defauts: defauts.map((d) => nature(d.motif)), cites };
	});
	const sain = { appels: 1, defauts: [], cites: [] };
	cas(
		'les défauts tirés de la table passent',
		sain,
		"$: _pc = getPageConfig($configStore, 'faq', defautsDePage('faq'));",
	);
	cas(
		'une parenthèse dans une chaîne ne coupe pas l’appel : le titre en dur est vu',
		{ appels: 1, defauts: ['en-dur'], cites: [] },
		"getPageConfig(c, 'faq', { descriptif: d ?? 'étapes 1) et 2)', titre: 'FAQ' });",
	);
	cas(
		'un titre en dur : refusé',
		{ appels: 1, defauts: ['en-dur'], cites: [] },
		"getPageConfig(c, 'faq', { titre: 'FAQ', icone: 'aide' });",
	);
	cas(
		'des onglets écrits sur place : refusés',
		{ appels: 1, defauts: ['en-dur'], cites: [] },
		"getPageConfig(c, 'faq', { onglets: { a: 'A' } });",
	);
	cas(
		'une dérivation `titre: def.titre` reste permise',
		sain,
		"getPageConfig(c, 'faq', { titre: def.titre });",
	);
	cas(
		'une page absente de la table : refusée',
		{ appels: 1, defauts: ['absente'], cites: [] },
		"getPageConfig(c, 'inconnue', defautsDePage('inconnue'));",
	);
	cas(
		'les défauts d’une autre page : refusés',
		{ appels: 1, defauts: ['autre-page'], cites: [] },
		"getPageConfig(c, 'faq', defautsDePage('annuaire'));",
	);
	cas(
		'la déclaration de la fonction n’est pas un appel',
		{ appels: 0, defauts: [], cites: [] },
		'export function getPageConfig(config, id, defauts) {}',
	);
	cas(
		'trois identifiants DÉCLARÉS font une table',
		{ appels: 0, defauts: [], cites: ['faq', 'annuaire', 'tickets'] },
		"const T = [{ id: 'faq' }, { configId: 'annuaire' }, { 'tickets': { a: 1 } }];",
	);
	cas(
		'des identifiants seulement MENTIONNÉS n’en font pas une',
		{ appels: 0, defauts: [], cites: [] },
		"if (d.id === 'faq' || role === 'admin') goto('/annuaire'); x('tickets');",
	);
	cas(
		'un appel en commentaire ne compte pas',
		{ appels: 0, defauts: [], cites: [] },
		"// getPageConfig(c, 'faq', { titre: 'FAQ' })",
	);
	fin();
}
