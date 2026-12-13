/*
 *  **Une phrase traduite qui porte un mot en gras** (#3333, point 2).
 *
 *  Écrite en fragments autour d'un `<strong>` (« Demande en attente » puis « : »), la phrase
 *  gardait la ponctuation française en anglais et interdisait de réordonner les mots. Elle
 *  s'écrit en UNE clé, le mot en valeur nommé par une variable (`'{titre} :'`), que
 *  `PhraseBalisee` rend — sans `{@html}`, sans HTML au catalogue. Ce test tient :
 *
 *  1. en anglais, « Pending request: » — le gras autour du seul mot, la ponctuation anglaise ;
 *  2. cas zéro : en français, la phrase rendue à l'identique, espaces comprises.
 *
 *  Ce test tient le RENDU de `PhraseBalisee` (gras, espaces) ; ce qui refuse le retour des
 *  fragments est la règle `estFragment` de `lint:catalogue`.
 */
import type { Page } from '@playwright/test';
import { MEMBRE_CS, attendreHydratation, expect, simulerApi, test } from './aides';
import { simulerAnglais } from './anglais';

const reponses = (chemin: string) => {
	if (chemin === '/api/auth/me/demandes-modification')
		return [
			{
				id: 1,
				statut_demande: 'en_attente',
				statut_souhaite: null,
				batiment_nom_souhaite: 'Bât. 3',
				cree_le: '2026-09-28T10:00:00',
			},
		];
};

async function encart(page: Page, gras: string) {
	await page.goto('/profil');
	await attendreHydratation(page);
	return page.locator('.encart-avertissement', { has: page.locator('strong', { hasText: gras }) });
}

test('en anglais, le mot en gras garde sa place et la ponctuation devient anglaise', async ({
	page,
}) => {
	await simulerAnglais(page, MEMBRE_CS, reponses);
	const e = await encart(page, 'Pending request');
	await expect(e.locator('strong').first()).toHaveText('Pending request');
	await expect
		.poll(async () => (await e.innerText()).replace(/\s+/g, ' '))
		.toMatch(/^Pending request: \S/);
});

test('cas zéro : en français, la phrase est rendue à l’identique', async ({ page }) => {
	await simulerApi(page, reponses);
	const e = await encart(page, 'Demande en attente');
	await expect(e.locator('strong').first()).toHaveText('Demande en attente');
	await expect
		.poll(async () => (await e.innerText()).replace(/\s+/g, ' '))
		.toMatch(/^Demande en attente : déménagement vers Bât\. 3/);
});
