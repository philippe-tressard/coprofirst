/*
 *  **Garder ou retirer ce qui ouvre le compte après une réinitialisation** (#4231).
 *
 *  La règle s'éprouve côté serveur (`api/tests/test_moyens_d_entree.py`). Ici, l'écran :
 *  - la connexion y mène, la page demandée en mémoire ;
 *  - rien n'est coché d'avance, et le bouton attend une réponse par ligne ;
 *  - « Plus tard » laisse entrer sans rien envoyer.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';

const PASSKEY = {
	id: 7,
	nom: 'Mon téléphone',
	cree_le: '2026-10-01T08:00:00',
	utilisee_le: '2026-12-20T18:30:00',
};
const GOOGLE = {
	id: 7,
	fournisseur: 'google',
	nom: 'Google',
	cree_le: '2026-10-02T08:00:00',
	utilisee_le: null,
};

async function preparer(page: Page) {
	let aRevoir = true;
	const envois: unknown[] = [];
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return { ...MEMBRE_CS, moyens_a_revoir: aRevoir };
		if (chemin === '/api/auth/passkeys') return [PASSKEY];
		if (chemin === '/api/auth/identites') return [GOOGLE];
	});
	await page.route('**/api/auth/login', (route) =>
		route.fulfill({ status: 200, json: { ...MEMBRE_CS, moyens_a_revoir: true } }),
	);
	await page.route('**/api/auth/moyens-d-entree/revue', async (route) => {
		envois.push(route.request().postDataJSON());
		aRevoir = false;
		await route.fulfill({ status: 200, json: { ...MEMBRE_CS, moyens_a_revoir: false } });
	});
	return envois;
}

async function seConnecter(page: Page) {
	await page.goto('/auth/connexion?next=%2Fnotifications');
	await attendreHydratation(page);
	await page.locator('#email').fill('membre@exemple.test');
	await page.locator('#password').fill('Neuf-Robuste-2026');
	await page.locator('button[type="submit"]').click();
	await expect(page).toHaveURL(/\/auth\/moyens-d-entree\?next=%2Fnotifications$/);
}

test('la connexion y mène ; une réponse par ligne, puis la page demandée', async ({ page }) => {
	const envois = await preparer(page);
	await seConnecter(page);

	const passkey = page.getByRole('radiogroup', { name: 'Passkey « Mon téléphone »' });
	const google = page.getByRole('radiogroup', { name: 'Compte Google' });
	await expect(page.getByRole('radio')).toHaveCount(4);
	await expect(page.getByRole('radio', { checked: true })).toHaveCount(0);
	const enregistrer = page.getByRole('button', { name: 'Enregistrer' });
	await page.locator('#revue-mot-de-passe').fill('Neuf-Robuste-2026');
	await passkey.getByLabel('Retirer').check();
	await expect(enregistrer).toBeDisabled();
	await google.getByLabel('Garder').check();
	await enregistrer.click();

	await expect(page).toHaveURL(/\/notifications$/);
	expect(envois).toEqual([
		{
			mot_de_passe: 'Neuf-Robuste-2026',
			garder: [{ genre: 'identite', id: 7 }],
			retirer: [{ genre: 'passkey', id: 7 }],
		},
	]);
});

test('« Plus tard » laisse entrer sans rien envoyer', async ({ page }) => {
	const envois = await preparer(page);
	await seConnecter(page);
	await page.getByRole('button', { name: 'Plus tard' }).click();
	await expect(page).toHaveURL(/\/notifications$/);
	expect(envois).toEqual([]);
});

test('une page ouverte directement n’y ramène pas : seule la connexion pose la question', async ({
	page,
}) => {
	await preparer(page);
	await page.goto('/notifications');
	await attendreHydratation(page);
	await expect(page).toHaveURL(/\/notifications$/);
});

test('sans rien à revoir, l’écran mène à l’accueil', async ({ page }) => {
	await simulerApi(page);
	await page.goto('/auth/moyens-d-entree');
	await expect(page).toHaveURL(/\/tableau-de-bord$/);
});
