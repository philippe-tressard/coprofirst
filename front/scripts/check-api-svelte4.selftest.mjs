// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-api-svelte4.mjs` (#3452) : chaque forme retirée par Svelte 5 ou
 * SvelteKit 3 est refusée, sa forme nouvelle permise, et un commentaire qui la cite ne
 * compte pas. Une faute se résume à ce qu'elle dit (`quoi`) et, pour `new`, au composant.
 */
import { autotest } from './lib-autotest.mjs';

const IMPORT = "import Boite from '#lib/components/Boite.svelte';\n";

export function autotestApiSvelte4(releve) {
	const { cas, fin } = autotest('lint:api-svelte4', (source) => {
		const { avecComposant, fautes } = releve(source);
		return {
			avecComposant,
			fautes: fautes.map((f) => (f.nom ? `${f.nom} : new` : f.quoi.split(' ')[0])),
		};
	});
	const sans = (avecComposant = false) => ({ avecComposant, fautes: [] });

	cas(
		'`new` sur un composant importé : refusé',
		{ avecComposant: true, fautes: ['Boite : new'] },
		`${IMPORT}const b = new Boite({ target });`,
	);
	cas('`mount` à la place : permis', sans(true), `${IMPORT}const b = mount(Boite, { target });`);
	cas(
		'`new` sur une classe qui n’est pas un composant : permis',
		sans(true),
		`${IMPORT}const d = new Date();`,
	);
	cas(
		'`new` cité en commentaire : permis',
		sans(true),
		`${IMPORT}// jadis : new Boite({ target })`,
	);
	cas(
		'`$destroy()` : refusé',
		{ avecComposant: false, fautes: ['`$destroy()`'] },
		'boite.$destroy();',
	);
	cas('`$set()` : refusé', { avecComposant: false, fautes: ['`$set()`'] }, 'boite.$set({ a: 1 });');
	cas(
		'`$app/stores` : refusé',
		{ avecComposant: false, fautes: ['`$app/stores`'] },
		"import { page } from '$app/stores';",
	);
	cas('`$app/state` : permis', sans(), "import { page } from '$app/state';");
	cas(
		'`$app/environment` : refusé',
		{ avecComposant: false, fautes: ['`$app/environment`'] },
		"import { browser } from '$app/environment';",
	);
	cas(
		'`$env/dynamic/public` : refusé',
		{ avecComposant: false, fautes: ['`$env/…`'] },
		"import { env } from '$env/dynamic/public';",
	);
	cas('`$app/env/public` : permis', sans(), "import { X } from '$app/env/public';");
	cas(
		'`goto` avec `noScroll` : refusé',
		{ avecComposant: false, fautes: ['option'] },
		'goto(u, { noScroll: true });',
	);
	cas('`goto` avec `reset: false` : permis', sans(), 'goto(u, { reset: false });');
	cas(
		'`page.params` dans un `$:` : refusé',
		{ avecComposant: false, fautes: ['`page`'] },
		'$: id = page.params.id;',
	);
	cas('`$lieu.params` dans un `$:` : permis', sans(), '$: id = $lieu.params.id;');
	cas('`page.params` hors `$:` : permis', sans(), 'const id = page.params.id;');
	fin();
}
