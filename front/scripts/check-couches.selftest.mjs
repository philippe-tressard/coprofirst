// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-couches.mjs` (#3452) : un verrou du défilement écrit à la main,
 * un Échap traité sur `<svelte:window>` — même derrière un `=>` — et une couche qui
 * cesse d'appeler `poserCouche` sont refusés ; un Échap posé sur un champ, le
 * commentaire qui raconte l'ancien verrou et l'appel au module restent permis.
 */
import { autotest } from './lib-autotest.mjs';

const MODALE = 'lib/Modale.svelte';
const APPEL = 'onMount(() => poserCouche(fermer));';

export function autotestCouches(relever) {
	const { cas, verifier, fin } = autotest(
		'lint:couches',
		(sources) => relever(Object.entries({ [MODALE]: APPEL, ...sources }), [MODALE]).ecarts,
	);
	cas('la couche passe par le module', [], {});
	cas(
		'un verrou du défilement écrit à la main : refusé',
		['a.svelte : écrit `body.style.overflow` — passer par poserCouche()'],
		{ 'a.svelte': "document.body.style.overflow = 'hidden';" },
	);
	cas('le verrou raconté en commentaire : permis', [], {
		'a.svelte': "//  écrivait document.body.style.overflow = 'hidden'\nconst x = 1;",
	});
	const ECHAP =
		'a.svelte : traite Échap sur <svelte:window> — passer par poserCouche(fermer), ' +
		'qui ne ferme que la couche du dessus';
	cas('Échap sur <svelte:window> : refusé', [ECHAP], {
		'a.svelte': "<svelte:window on:keydown={(e) => e.key === 'Escape' && fermer()} />",
	});
	cas('Échap derrière le `=>` d’un premier gestionnaire : refusé', [ECHAP], {
		'a.svelte':
			"<svelte:window on:resize={() => mesurer()} on:keydown={touche} />\nif (e.key === 'Escape') fermer();",
	});
	cas('Échap posé sur un champ : permis', [], {
		'a.svelte': "<input on:keydown={(e) => e.key === 'Escape' && annuler()} />",
	});
	cas(
		'une couche qui n’appelle plus le module : refusée',
		["lib/Modale.svelte : n'appelle plus poserCouche() — couche qui gère seule le document"],
		{ [MODALE]: 'onMount(() => ouvrir());' },
	);
	verifier(
		'les appelants relevés',
		[MODALE, 'lib/Lightbox.svelte'],
		[
			...relever(
				[
					[MODALE, APPEL],
					['lib/Lightbox.svelte', APPEL],
				],
				[],
			).appelants,
		],
	);
	fin();
}
