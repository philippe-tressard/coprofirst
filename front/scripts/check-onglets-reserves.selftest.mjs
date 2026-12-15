// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-onglets-reserves.mjs` (#3452) : un cas sain et un cas fautif
 * par règle — le serveur qui s'ouvre, l'onglet qui disparaît, la réservation absente
 * ou sur un autre prédicat, l'homonyme d'une autre page.
 */
import { autotest } from './lib-autotest.mjs';

const R = {
	page: 'residence',
	onglet: 'carnet',
	predicat: 'proprioOuCS',
	routeurApi: 'carnet.py',
	dependance: 'require_proprietaire',
};

/** Une page de `pages.ts` et son onglet, dans l'indentation que le contrôle lit. */
const onglet = (page, id, reserve) =>
	`\n\t{\n\t\tid: '${page}',\n\t\tonglets: [\n\t\t\t{\n\t\t\t\tid: '${id}',` +
	(reserve ? `\n\t\t\t\treserve: '${reserve}',` : '') +
	`\n\t\t\t}\n\t\t],\n\t},`;

const SAIN = onglet('residence', 'carnet', 'proprioOuCS');
const ROUTE = 'def lire(user: Utilisateur = Depends(require_proprietaire)):\n    ...';

/** La nature de chaque écart, pour comparer sans recopier les phrases. */
const nature = (fautes) =>
	fautes.map((f) =>
		f.includes("n'emploie plus")
			? 'serveur'
			: f.includes("n'existe plus")
				? 'disparu'
				: f.includes('pas pu être relu')
					? 'illisible'
					: 'predicat',
	);

export function autotestOngletsReserves({ ecarts }) {
	const { cas, fin } = autotest('lint:onglets-reserves', (pages, api) =>
		nature(ecarts([R], pages, () => api)),
	);
	cas('la réservation tenue des deux côtés passe', [], SAIN, ROUTE);
	cas(
		'un appel `dep(user)` vaut un emploi',
		[],
		SAIN,
		'def f(user):\n    require_proprietaire(user)',
	);
	cas(
		'le serveur ouvert, import resté seul : refusé',
		['serveur'],
		SAIN,
		'from app.auth.deps import require_proprietaire\n\ndef lire(u = Depends(get_current_user)): ...',
	);
	cas(
		'le serveur ouvert, seuls la docstring et un commentaire la nomment : refusé',
		['serveur'],
		SAIN,
		'"""Réservé : `require_proprietaire(user)`."""\n# Depends(require_proprietaire)\ndef lire(): ...',
	);
	cas(
		'une dépendance au nom plus long ne vaut pas la nôtre',
		['serveur'],
		SAIN,
		'def lire(u = Depends(require_proprietaire_ou_locataire)): ...',
	);
	cas(
		'l’onglet retiré : refusé',
		['disparu', 'illisible'],
		onglet('residence', 'autre', 'proprioOuCS'),
		ROUTE,
	);
	cas('l’onglet sans `reserve` : refusé', ['predicat'], onglet('residence', 'carnet', null), ROUTE);
	cas(
		'l’onglet réservé sur un autre prédicat : refusé',
		['predicat'],
		onglet('residence', 'carnet', 'nonLocataire'),
		ROUTE,
	);
	cas(
		'l’homonyme réservé d’une autre page ne couvre pas le nôtre',
		['predicat'],
		onglet('calendrier', 'carnet', 'proprioOuCS') + onglet('residence', 'carnet', null),
		ROUTE,
	);
	fin();
}
