// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-notifications.mjs` (#3452) : une case de canal écrite à la
 * main (dans les deux conventions de nommage) et un tracé WhatsApp recopié sont
 * refusés ; le composant partagé, l'icône et l'exception servie restent permis. Une
 * exception qui ne couvre plus aucune case fait échouer.
 */
import { autotest } from './lib-autotest.mjs';

const COMPOSANT = 'lib/components/CanauxNotification.svelte';
const nature = (m) => (/case « /.test(m) ? 'case' : /tracé SVG/.test(m) ? 'trace' : m);

export function autotestNotifications({ relever }) {
	const { cas, fin } = autotest('lint:notifications', (sources, exceptions = {}) => {
		const r = relever(Object.entries({ [COMPOSANT]: '<input />', ...sources }), exceptions);
		return { fautes: r.fautes.map(nature), usages: r.usagesDuComposant, inutiles: r.inutiles };
	});
	const sain = (usages = 0) => ({ fautes: [], usages, inutiles: [] });
	cas('l’écran passe par le composant', sain(1), {
		'routes/a.svelte': '<CanauxNotification bind:whatsapp bind:syndic bind:cs />',
	});
	cas(
		'une case de canal écrite à la main : refusée',
		{ fautes: ['case'], usages: 0, inutiles: [] },
		{ 'routes/a.svelte': '<input type="checkbox" bind:checked={envoyerSyndic} />' },
	);
	cas(
		'dans l’autre convention, sous un objet : refusée aussi',
		{ fautes: ['case'], usages: 0, inutiles: [] },
		{ 'routes/a.svelte': '<input type="checkbox" bind:checked={form.partager_whatsapp} />' },
	);
	cas('une autre case n’est pas un canal', sain(), {
		'routes/a.svelte': '<input type="checkbox" bind:checked={envoyerAuteur} />',
	});
	cas(
		'le tracé WhatsApp recopié : refusé',
		{ fautes: ['trace'], usages: 0, inutiles: [] },
		{ 'routes/a.svelte': '<svg><path d="M17.472 14.382c-.297" /></svg>' },
	);
	cas('le tracé dans l’icône elle-même', sain(), {
		'lib/components/Icon.svelte': '<path d="M17.472 14.382c-.297" />',
	});
	cas('le composant écrit ses cases', sain(), {
		[COMPOSANT]: '<input type="checkbox" bind:checked={envoyerCs} />',
	});
	cas(
		'l’exception déclarée qui écrit sa case',
		sain(),
		{ 'lib/components/Affiche.svelte': '<input type="checkbox" bind:checked={envoyerCs} />' },
		{ 'lib/components/Affiche.svelte': 'un seul canal interne' },
	);
	cas(
		'une exception qui n’écrit plus de case : refusée',
		{ fautes: [], usages: 0, inutiles: ['lib/components/Affiche.svelte'] },
		{ 'lib/components/Affiche.svelte': 'export let envoyerCs = false;' },
		{ 'lib/components/Affiche.svelte': 'un seul canal interne' },
	);
	fin();
}
