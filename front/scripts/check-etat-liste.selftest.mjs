// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-etat-liste.mjs` (#3452) — jusque-là un harnais maison rejoué à
 * chaque passe, qui ne jugeait que le motif. Il juge aussi les dettes : un écran
 * fautif déclaré passe, une dette qui ne sert plus fait échouer.
 */
import { autotest } from './lib-autotest.mjs';

const vide = '<div class="empty-state">a</div>';
const DEUX_BRANCHES = `{#if loading}\n<p>…</p>\n{:else if items.length === 0}\n${vide}\n{/if}`;
const TROIS_BRANCHES = `{#if loading}\n<p>…</p>\n{:else if erreur}\n<p>{erreur}</p>\n{:else if items.length === 0}\n${vide}\n{/if}`;

export function autotestEtatListe({ fautes, relever }) {
	const { cas, verifier, fin } = autotest('lint:etat-liste', (src) => fautes(src));
	//  🔴 Le motif à deux branches : chargement, puis vide. C'est #519.
	cas('chargement puis vide, sans échec', [4], DEUX_BRANCHES);
	cas('l’échec distingué, avant le vide', [], TROIS_BRANCHES);
	cas(
		'une valeur dérivée de données déjà chargées',
		[],
		`{#if col.items.length === 0}\n${vide}\n{/if}`,
	);
	cas('une consigne, pas l’état d’une liste', [], `{:else}\n${vide}\n{/if}`);
	//  🔴 Le contrôle ne se déclenche pas sur sa PROPRE prose.
	cas('le motif cité en commentaire', [], `<!-- {#if loading} puis ${vide} : le motif refusé -->`);
	cas('le motif cité dans un commentaire sur plusieurs lignes', [], `<!--\n${DEUX_BRANCHES}\n-->`);
	//  🔴 Les deux moitiés du défaut de motif (08/09/2026) : l'indicateur porte le
	//  nom de ce qu'il charge, pas seulement sa nature.
	cas(
		'un indicateur nommé d’après ce qu’il charge',
		[4],
		DEUX_BRANCHES.replace('loading', 'lotsLoading'),
	);
	cas(
		'un échec nommé d’après ce qu’il charge',
		[],
		TROIS_BRANCHES.replaceAll('erreur', 'erreurLots'),
	);
	cas('en majuscules', [4], DEUX_BRANCHES.replace('loading', 'Chargement'));
	cas(
		'la branche de chargement hors de la fenêtre de huit lignes',
		[],
		`{#if loading}\n${'<p>…</p>\n'.repeat(8)}${vide}`,
	);
	const relevé = (sources, dettes) => {
		const { nouveaux, dettesVues, perimees } = relever(Object.entries(sources), dettes);
		return { nouveaux, vues: [...dettesVues], perimees };
	};
	verifier(
		'un écran fautif non déclaré : nommé, avec sa ligne',
		relevé({ 'routes/a.svelte': DEUX_BRANCHES, 'routes/b.svelte': TROIS_BRANCHES }, {}),
		{ nouveaux: ['routes/a.svelte:4'], vues: [], perimees: [] },
	);
	verifier(
		'un écran fautif déclaré : vu, rien de neuf',
		relevé({ 'routes/a.svelte': DEUX_BRANCHES }, { 'routes/a.svelte': 'raison' }),
		{ nouveaux: [], vues: ['routes/a.svelte'], perimees: [] },
	);
	verifier(
		'une dette dont l’écran est passé à `EtatListe` : périmée',
		relevé({ 'routes/a.svelte': TROIS_BRANCHES }, { 'routes/a.svelte': 'raison' }),
		{ nouveaux: [], vues: [], perimees: ['routes/a.svelte'] },
	);
	verifier(
		'une dette dont le fichier a disparu : périmée',
		relevé({}, { 'routes/disparu.svelte': 'raison' }),
		{ nouveaux: [], vues: [], perimees: ['routes/disparu.svelte'] },
	);
	fin();
}
