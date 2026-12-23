/**
 *  **Ouvrir l'accueil sur un fil SIMULÉ** et attendre ses cartes — écrit une fois :
 *  la spec de la gouttière d'échéance et celle du bug discret (#3848) le recopiaient
 *  à l'identique (plafond de clones de `front/e2e`, `scripts/ci/clones_python.py`).
 */
import type { Page } from '@playwright/test';
import { expect, simulerApi } from './aides';

/** Sert `flux` pour `/api/flux`, ouvre `/tableau-de-bord`, attend ses `cartes` cartes. */
export async function ouvrirFilSimule(page: Page, flux: unknown, cartes: number): Promise<void> {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/flux') return flux;
	});
	await page.goto('/tableau-de-bord');
	await expect(page.locator('.flux-groupes .carte-liste')).toHaveCount(cartes);
}
