/*
 *  **La ligne de texte sous un badge, sur un téléphone** (`LigneNoteAcces`) — le
 *  commentaire du conseil (`commentaire-sous-ligne`) et la note pour l'occupant
 *  (`note-occupant`). Sur un téléphone, les cellules ne reviennent pas à la ligne et le
 *  tableau DÉFILE : le texte, lui, tient dans le cadre VISIBLE. Les deux specs
 *  recopiaient la mesure (plafond de clones de `front/e2e`).
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect } from './aides';

/**  Ouvre `adresse` à la largeur d'un téléphone et attend que le tableau défile et que
 *   la ligne de texte tienne dans son cadre visible. */
export async function attendreNoteDansLeCadre(page: Page, adresse: string): Promise<void> {
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto(adresse);
	await attendreHydratation(page);
	const texte = page.locator('.ligne-note-texte').first();
	await expect(texte).toBeVisible();
	await expect
		.poll(() =>
			texte.evaluate((el) => {
				const cadre = el.closest('.table-wrap')!.getBoundingClientRect();
				const boite = el.getBoundingClientRect();
				const table = el.closest('table')!.getBoundingClientRect();
				return {
					tableDefile: table.width > cadre.width,
					dansLeCadre: boite.left >= cadre.left && boite.right <= cadre.right + 1,
				};
			}),
		)
		.toEqual({ tableDefile: true, dansLeCadre: true });
}
