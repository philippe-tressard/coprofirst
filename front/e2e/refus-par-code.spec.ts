/*
 *  **Un refus se reconnaît à son code, jamais à sa phrase** (#3300).
 *
 *  Depuis #3297, l'API sert un refus `{detail, code}` : la phrase suit la langue du
 *  compte, le code ne bouge pas. La page de connexion reconnaissait l'adresse non
 *  vérifiée à sa phrase (« rifier votre adresse » ou « email ») — et la phrase anglaise
 *  d'un mot de passe refusé, « Incorrect email or password. », contient « email » :
 *  un anglophone qui se trompait de mot de passe se voyait offrir le renvoi du lien de
 *  vérification. Le code ferme les deux cas, dans toutes les langues.
 */
import type { Page } from '@playwright/test';
import { REFUS } from '../src/lib/api/refus';
import { attendreHydratation, expect, test } from './aides';

async function seConnecterAvec(page: Page, statut: number, corps: unknown): Promise<void> {
	await page.route('**/api/auth/login', (route) =>
		route.fulfill({ status: statut, contentType: 'application/json', body: JSON.stringify(corps) }),
	);
	await page.goto('/auth/connexion');
	await attendreHydratation(page);
	await page.locator('#email').fill('quelquun@exemple.test');
	await page.locator('#password').fill('peu-importe');
	await page.locator('button[type="submit"]').click();
}

const renvoi = (page: Page) => page.locator('.btn-renvoi');

test.describe('Le renvoi du lien de vérification suit le CODE du refus', () => {
	test('une adresse non vérifiée offre le renvoi, quelle que soit la phrase', async ({ page }) => {
		await seConnecterAvec(page, 403, {
			detail: 'Please verify your email address. Check your inbox.',
			code: REFUS.adresseNonVerifiee,
		});
		await expect(page.locator('.alert-error')).toContainText('Please verify your email address');
		await expect(renvoi(page)).toBeVisible();
	});

	test('un mot de passe refusé ne l’offre pas, même si la phrase dit « email »', async ({
		page,
	}) => {
		await seConnecterAvec(page, 401, {
			detail: 'Incorrect email or password.',
			code: 'email_ou_mot_de_passe_incorrect',
		});
		await expect(page.locator('.alert-error')).toContainText('Incorrect email or password.');
		await expect(renvoi(page)).toHaveCount(0);
	});
});
