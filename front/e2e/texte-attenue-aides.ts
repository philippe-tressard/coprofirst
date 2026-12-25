/*
 *  Un état atténué se mesure de la même façon partout (`texte-attenue.spec.ts`,
 *  `texte-secondaire.spec.ts`) : l'élément est RENDU, sa marque dit l'état sans la
 *  couleur, puis chacun de ses textes tient l'AA, dans les deux thèmes.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreLisible, forcerTheme } from './contraste-ecran';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

export type Cas = {
	quoi: string;
	adresse: string;
	api: Record<string, unknown>;
	/** L'élément atténué : un sélecteur qui n'en désigne qu'un. */
	portee: string;
	/** La marque qui dit l'état sans la couleur. */
	marque: (page: Page) => Promise<void>;
	/** Le geste qui fait paraître l'élément, s'il en faut un. */
	ouvrir?: (page: Page) => Promise<void>;
};

export const dit = (portee: string, mot: string | RegExp) => (page: Page) =>
	expect(page.locator(portee)).toContainText(mot);

export function mesurerDansLesDeuxThemes(cas: Cas[]) {
	for (const c of cas)
		for (const theme of ['clair', 'sombre'] as const)
			test(`@${theme} — ${c.quoi} se lit`, async ({ page }) => {
				await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : c.api[chemin]));
				await page.goto(c.adresse);
				await attendreHydratation(page);
				await c.ouvrir?.(page);
				//  Cas zéro : l'état atténué est bien rendu, une seule fois.
				await expect(page.locator(c.portee)).toHaveCount(1);
				await expect(page.locator(c.portee)).toBeVisible();
				await c.marque(page);
				await forcerTheme(page, theme);
				await attendreLisible(page, c.portee);
			});
}
