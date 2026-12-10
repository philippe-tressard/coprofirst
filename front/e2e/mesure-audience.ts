/*
 *  **La mesure d'audience vue du navigateur** : les lots d'événements qu'il poste à
 *  `/api/telemetry/collect`. Sortie d'`aides.ts`, qui passait son plafond de
 *  modularité (#3306) ; quatre specs la lisent.
 */
import type { Page } from '@playwright/test';

export type Evenement = { page: string; action: string; detail?: string };

/**
 * **Les événements que le navigateur poste à la mesure d'audience** — route
 * enregistrée APRÈS `simulerApi`, donc essayée d'abord.
 */
export async function lotsEnvoyes(page: Page): Promise<Evenement[]> {
	const recus: Evenement[] = [];
	await page.route(
		(url) => url.pathname === '/api/telemetry/collect',
		(route) => {
			recus.push(...(JSON.parse(route.request().postData() ?? '{}').events ?? []));
			return route.fulfill({ status: 204 });
		},
	);
	return recus;
}

/** La file part au déchargement de la page — sans attendre ses 30 secondes. */
export async function viderLaFile(page: Page) {
	await page.evaluate(() => window.dispatchEvent(new Event('beforeunload')));
}
