/*
 *  **L'ordre des étages d'une gouttière** — de haut en bas dans la colonne, de gauche à
 *  droite sur la ligne du téléphone (≤ 480 px). Lu par l'échéance (n° 81) et le nombre de
 *  suites (n° 95) : écrit une fois, la règle de lecture ne diverge pas d'un test à l'autre.
 */
import type { Locator } from '@playwright/test';

/** Vrai quand chaque sélecteur est présent et suit le précédent dans la gouttière `g`. */
export async function etagesEnOrdre(g: Locator, selecteurs: string[]): Promise<boolean> {
	const colonne = await g.boundingBox();
	if (!colonne) return false;
	const enColonne = colonne.height > colonne.width;
	const places: number[] = [];
	for (const selecteur of selecteurs) {
		const boite = await g.locator(selecteur).boundingBox();
		if (!boite) return false;
		places.push(enColonne ? boite.y : boite.x);
	}
	return places.every((p, i) => i === 0 || places[i - 1] < p);
}
