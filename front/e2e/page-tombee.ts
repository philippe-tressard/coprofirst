/*
 *  **L'écran est-il tombé sur la page d'erreur ?** (#4043, 25/12/2026)
 *
 *  Une exception levée pendant un RENDU n'atteint pas `pageerror` : SvelteKit la rattrape
 *  et remplace toute la page par `+error.svelte`, « erreur 500 ». Un test dont les
 *  attentes étaient déjà satisfaites finissait donc vert sur un écran vide, ou rouge une
 *  fois sur mille, sur une ligne qui n'y était pour rien. Le `test` de `aides.ts` pose la
 *  question à la fin de chacun. Une 404 n'en est pas une : c'est une adresse, pas une panne.
 */
import type { Page } from '@playwright/test';

/** Le code affiché (« … · erreur 500 »), ou `null` si l'écran tient. */
export async function pageTombee(page: Page): Promise<string | null> {
	if (page.isClosed()) return null;
	const lire = () => page.locator('.code-erreur').allTextContents();
	//  Un test peut finir pendant un rechargement qu'il a provoqué (le choix de la langue) :
	//  la page lue n'existe plus. On lit alors celle qui la remplace ; un second échec remonte.
	const codes = await lire().catch(async () => {
		await page.waitForLoadState();
		return lire();
	});
	return codes.map((c) => c.trim()).find((c) => /\b5\d\d$/.test(c)) ?? null;
}
