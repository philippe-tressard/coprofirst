/*  Ouvrir l'éditeur d'un niveau et lire ce qu'il envoie : partagé par `plan-editeur` et
 *  `plan-decoupage`. */
import type { Page } from '@playwright/test';
import type { NiveauSaisi } from '../src/lib/api';
import { attendreHydratation, expect, simulerApi } from './aides';
import { ADMIN, reponse } from './plan-donnees';
import { deplier } from './sections';

export const toile = (page: Page) => page.getByRole('img', { name: /en cours de dessin/ });

/** Un point du plan, en mètres, à sa place sur l'écran. */
export async function surEcran(page: Page, x: number, y: number): Promise<[number, number]> {
	return toile(page).evaluate(
		(svg, [px, py]) => {
			const p = new DOMPoint(px, py).matrixTransform((svg as SVGSVGElement).getScreenCTM()!);
			return [p.x, p.y];
		},
		[x, y],
	);
}

/** Admin › Copropriété › Lots, avec le plan inventé. */
export async function ouvrirLesLots(page: Page) {
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : reponse(chemin)));
	await page.goto('/admin?onglet=lots');
	await attendreHydratation(page);
	await deplier(page, /Plan de la résidence/);
}

export async function ouvrirLEditeur(page: Page) {
	await ouvrirLesLots(page);
	await page.getByLabel('Niveau', { exact: true }).selectOption({ label: 'Bât. 1 (D), 1er étage' });
	await expect(toile(page)).toBeVisible();
	await toile(page).scrollIntoViewIfNeeded();
}

export const enregistrer = (page: Page) =>
	page.getByRole('button', { name: 'Enregistrer', exact: true });

/** Ce que l'enregistrement envoie. */
export async function envoye(page: Page): Promise<NiveauSaisi> {
	const requete = page.waitForRequest(
		(r) => r.method() === 'PUT' && r.url().endsWith('/api/plan/niveaux/1'),
	);
	await enregistrer(page).click();
	return (await requete).postDataJSON() as NiveauSaisi;
}
