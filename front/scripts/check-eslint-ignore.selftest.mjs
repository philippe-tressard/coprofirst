// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-eslint-ignore.mjs` (#3452) : ce que `.gitignore` déclare produit
 * sous `front/`, ce que la clause `ignores` d'ESLint écarte, et l'écart entre les deux —
 * le rapport de Playwright lu par ESLint, rouge une fois sur deux (#1064).
 */
import { autotest } from './lib-autotest.mjs';

export function autotestEslintIgnore(decisions) {
	const essais = {
		gitignore: decisions.repertoiresIgnores,
		eslint: decisions.ignoresDe,
		manquants: decisions.manquantsDe,
	};
	const { cas, fin } = autotest('lint:eslint-ignore', (nom, ...args) => essais[nom](...args));

	cas(
		'un répertoire produit non écarté : manquant',
		['e2e-rapport/'],
		'manquants',
		['build/', 'e2e-rapport/'],
		['build/', '.svelte-kit/'],
	);
	cas('tout écarté : rien ne manque', [], 'manquants', ['build/'], ['build/', 'static/']);
	cas(
		'les répertoires de `front/` seulement, sans le préfixe',
		['build/', 'e2e-rapport/'],
		'gitignore',
		'node_modules/\nfront/build/\r\nfront/e2e-rapport/\napi/.venv/\nfront/.env\n  front/build/x\n',
	);
	cas('une ligne entourée d’espaces est lue', ['cache/'], 'gitignore', '  front/cache/  \n');
	cas('un fichier de `front/` n’est pas un répertoire', [], 'gitignore', 'front/.env\n');
	cas(
		'la clause `ignores`, guillemets simples et doubles',
		['build/', 'e2e-rapport/'],
		'eslint',
		'export default [{ ignores: [\'build/\', "e2e-rapport/"] }];',
	);
	cas('sans clause `ignores` : illisible, pas vide', null, 'eslint', 'export default [{}];');
	cas('une clause vide est lue vide', [], 'eslint', 'export default [{ ignores: [] }];');
	fin();
}
