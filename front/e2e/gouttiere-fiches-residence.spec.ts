/*
 *  **La gouttière des fiches de « Ma résidence »** (arbitré le 11/10/2026).
 *
 *  Chaque fiche se date par LE DOCUMENT, jamais par son dépôt :
 *
 *  | Fiche                   | Gouttière                      |
 *  |-------------------------|--------------------------------|
 *  | Règles & Recommandations | RÈGL., sans date              |
 *  | Plans                   | PLAN, sans date                |
 *  | Règlement               | date du document + RÈGL.       |
 *  | CR d'AG                 | date de l'AG + AG              |
 *  | Diagnostics             | date du rapport le plus récent + DIAG. |
 *
 *  Et la date d'un règlement est DEMANDÉE, PROPOSÉE (aujourd'hui) et modifiable.
 *  Avant ce lot, plans et règlement portaient `publie_le` — la date du dépôt.
 */
import type { Locator, Page } from '@playwright/test';
import { expect, test } from './aides';
import { maintenant } from './horloge';
import { residence } from './residence-donnees';
import { deplier } from './sections';

/** La gouttière de la carte qui porte ce titre. */
function gouttiere(page: Page, titre: string): Locator {
	return page.locator('.carte-liste', { hasText: titre }).locator('.gouttiere');
}

async function attendre(g: Locator, abrege: string, date: string | null) {
	await expect(g.locator('abbr')).toHaveText(abrege);
	if (date) await expect(g.locator('time')).toHaveAttribute('datetime', date);
	else await expect(g.locator('time')).toHaveCount(0);
}

test('chaque fiche se date par le document, jamais par son dépôt', async ({ page }) => {
	await residence(page);
	await deplier(page, /Règles & Recommandations/);
	await attendre(gouttiere(page, 'Couleur des volets'), 'RÈGL.', null);
	await deplier(page, /Plans/);
	await attendre(gouttiere(page, 'Plan de masse'), 'PLAN', null);
	await deplier(page, /Règlement de copropriété/);
	await attendre(gouttiere(page, 'Règlement de 1998'), 'RÈGL.', '1998-03-12');
	await deplier(page, /Comptes-rendus d'AG/);
	await attendre(gouttiere(page, 'PV AG 2025'), 'AG', '2025-06-12');
	//  Le rapport le plus récent, quel que soit l'ordre reçu.
	await deplier(page, /Diagnostics et Contrôles/);
	await attendre(gouttiere(page, 'Amiante'), 'DIAG.', '2024-09-18');
});

test('la date d’un règlement est demandée, proposée et envoyée', async ({ page }) => {
	const depots = await residence(page);
	const rubrique = await deplier(page, /Règlement de copropriété/);
	await rubrique.getByRole('button', { name: /Ajouter/ }).click();
	const formulaire = page.getByRole('group', { name: 'Ajouter un règlement' });
	await formulaire
		.locator('input[type=file]')
		.first()
		.setInputFiles({ name: 'r.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF') });
	const date = formulaire.locator('#reglement-date-document');
	const enregistrer = formulaire.getByRole('button', { name: /Enregistrer/ });
	//  PROPOSÉE : le jour de Paris.
	const aujourdHui = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Paris' }).format(
		maintenant(),
	);
	await expect(date).toHaveValue(aujourdHui);
	//  DEMANDÉE : vidée, rien ne part.
	await date.fill('');
	await expect(enregistrer).toBeDisabled();
	//  MODIFIABLE : la date saisie est celle qui part.
	await date.fill('1998-03-12');
	await enregistrer.click();
	await expect.poll(() => depots.length).toBe(1);
	expect(depots[0].postData()).toContain('name="date_document"\r\n\r\n1998-03-12\r\n');
});
