// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-routes-atteignables.mjs` (#3452). Volet A : une route d'admin
 * qu'aucun lien n'atteint — ou que seule elle-même cite — est refusée ; un `href` ou un
 * `goto` d'ailleurs la rend atteignable, sans confondre `/admin/sauvegarde` et
 * `/admin/sauvegardes` ; une tolérance liée ou fantôme est signalée. Volet B : la page
 * qui ne rend plus sa rangée par la table, ou ne lit plus ses onglets, est signalée, et
 * ses onglets rendus se lisent par branche comme par table de chargeurs.
 */
import { autotest } from './lib-autotest.mjs';

const dossierDe = (route) => `admin/${route}/`;
const PAGE_SAINE = [
	'<BarreOnglets pageId="admin" {onglet} />',
	"$: ouverts = ongletsOuverts('admin', $currentUser);",
	'const DIFFERES = {',
	"\tsmtp: () => import('./OngletSmtp.svelte'),",
	"\twhatsapp: () => import('./OngletWhatsApp.svelte'),",
	'};',
	"{#if onglet === 'general'}…{:else if onglet in DIFFERES}…{/if}",
].join('\n');

export function autotestRoutesAtteignables({ voletRoutes, lectureDeLaPage }) {
	const { cas, verifier, fin } = autotest('lint:routes-atteignables', (sources, tolerees = {}) =>
		voletRoutes(['sauvegarde'], Object.entries(sources), tolerees, dossierDe),
	);
	const SAINE = { orphelines: [], tolereesLiees: [], tolereesFantomes: [] };
	cas('atteinte par un href : permise', SAINE, {
		'admin/sauvegarde/+page.svelte': '<h1 />',
		'admin/+page.svelte': '<a href="/admin/sauvegarde">Sauvegarde</a>',
	});
	cas('atteinte par un goto : permise', SAINE, {
		'lib/Menu.svelte': "goto('/admin/sauvegarde')",
	});
	cas(
		'citée par elle seule : refusée',
		{ ...SAINE, orphelines: ['sauvegarde'] },
		{ 'admin/sauvegarde/+page.svelte': '<a href="/admin/sauvegarde">recharger</a>' },
	);
	cas(
		'un lien vers une route voisine plus longue : refusée',
		{ ...SAINE, orphelines: ['sauvegarde'] },
		{ 'lib/Menu.svelte': '<a href="/admin/sauvegardes">Sauvegardes</a>' },
	);
	cas(
		'le chemin cité hors lien : refusée',
		{ ...SAINE, orphelines: ['sauvegarde'] },
		{ 'lib/Menu.svelte': "const aide = 'voir /admin/sauvegarde';" },
	);
	cas('sans lien, mais tolérée : permise', SAINE, {}, { sauvegarde: 'raison' });
	cas(
		'une tolérance qui a retrouvé un lien : signalée',
		{ ...SAINE, tolereesLiees: ['sauvegarde'] },
		{ 'lib/Menu.svelte': '<a href="/admin/sauvegarde">x</a>' },
		{ sauvegarde: 'raison' },
	);
	cas(
		'une tolérance pour une route disparue : signalée',
		{ ...SAINE, orphelines: ['sauvegarde'], tolereesFantomes: ['ancienne'] },
		{},
		{ ancienne: 'raison' },
	);
	const lue = (src) => {
		const { manques, rendus } = lectureDeLaPage(src);
		return { manques, rendus: [...rendus].sort() };
	};
	verifier('la page saine : ses trois onglets rendus, rien ne manque', lue(PAGE_SAINE), {
		manques: [],
		rendus: ['general', 'smtp', 'whatsapp'],
	});
	verifier(
		'une table de chargeurs que nulle branche ne lit : ses clés ne sont pas rendues',
		lue(PAGE_SAINE.replace('{:else if onglet in DIFFERES}', '{:else}')).rendus,
		['general'],
	);
	verifier(
		'la rangée écrite à la main, la liste tenue dans la page : signalées',
		lue('<div class="onglets" />\nconst ONGLETS = [];\n{#if onglet === \'general\'}{/if}').manques,
		[
			'rendre sa rangée par <BarreOnglets pageId="admin">',
			'lire ses onglets dans la table (`ongletsOuverts`)',
		],
	);
	verifier(
		'la rangée d’une autre page ne compte pas',
		lue(PAGE_SAINE.replace('pageId="admin"', 'pageId="profil"')).manques,
		['rendre sa rangée par <BarreOnglets pageId="admin">'],
	);
	fin();
}
