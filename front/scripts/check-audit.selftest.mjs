// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-audit.mjs` (#3452) : la confrontation d'un rapport de
 * `npm audit` aux exceptions écrites, sans réseau et à une date FIXE — un cas dont
 * la date de revue est écrite en dur deviendrait rouge tout seul avec le temps.
 *
 * Chaque refus du contrôle a son cas fautif — un avis non couvert, une exception
 * incomplète, périmée ou inutile, un rapport qui n'est pas une mesure — et ce qui
 * doit rester permis : l'exception valide, la vulnérabilité héritée (`via` est un
 * nom de paquet) que l'avis compte déjà.
 */
import { autotest } from './lib-autotest.mjs';

const JOUR = '2026-12-16';
const AVIS = 'GHSA-aaaa-bbbb-cccc';

/** Un rapport de `npm audit --json` : l'avis sur `cookie`, hérité par `@sveltejs/kit`. */
const rapport = (avis = AVIS) => ({
	vulnerabilities: {
		cookie: {
			via: [{ url: `https://github.com/advisories/${avis}`, title: 'cookie', severity: 'low' }],
		},
		'@sveltejs/kit': { via: ['cookie'] },
	},
});
const exception = (champs = {}) => ({
	[AVIS]: { motif: 'non atteignable', leveeSi: 'kit ≥ 3.1', revoirLe: '2027-01-15', ...champs },
});

/** La nature d'un refus, lue dans son message. */
const NATURES = [
	['incomplete', /exception incomplète/],
	['perimee', /exception PÉRIMÉE/],
	['inutile', /exception INUTILE/],
	['non-couvert', /^[A-Z]+ — /],
];
const nature = (message) => NATURES.find(([, motif]) => motif.test(message))?.[0] ?? message;

export function autotestAudit({ validerRapport, confronter }) {
	const { cas, fin } = autotest('lint:audit', (r, exceptions) => {
		const invalide = validerRapport(r);
		if (invalide) return 'inconnu';
		const { echecs, tolerees, total } = confronter(r, exceptions, JOUR);
		return { refus: echecs.map(nature), tolerees: tolerees.length, total };
	});
	cas(
		'aucune vulnérabilité : vert',
		{ refus: [], tolerees: 0, total: 0 },
		{ vulnerabilities: {} },
		{},
	);
	cas(
		'un avis sans exception : refusé, compté une fois malgré la dépendance qui l’hérite',
		{ refus: ['non-couvert'], tolerees: 0, total: 2 },
		rapport(),
		{},
	);
	cas(
		'l’exception complète et à jour : tolérée',
		{ refus: [], tolerees: 1, total: 2 },
		rapport(),
		exception(),
	);
	cas(
		'l’exception sans condition de levée : refusée',
		{ refus: ['incomplete'], tolerees: 0, total: 2 },
		rapport(),
		exception({ leveeSi: '' }),
	);
	cas(
		'l’exception dont la revue est passée : refusée',
		{ refus: ['perimee'], tolerees: 0, total: 2 },
		rapport(),
		exception({ revoirLe: '2026-12-15' }),
	);
	cas(
		'la revue fixée à ce jour : encore tolérée',
		{ refus: [], tolerees: 1, total: 2 },
		rapport(),
		exception({ revoirLe: JOUR }),
	);
	cas(
		'l’exception d’un avis disparu : refusée, et l’avis présent aussi',
		{ refus: ['non-couvert', 'inutile'], tolerees: 0, total: 2 },
		rapport('GHSA-zzzz-zzzz-zzzz'),
		exception(),
	);
	cas(
		'un rapport en erreur : INCONNU, jamais vert',
		'inconnu',
		{ error: { code: 'ENOTFOUND' } },
		{},
	);
	cas('un rapport sans section `vulnerabilities` : INCONNU', 'inconnu', { metadata: {} }, {});
	fin();
}
