/**
 *  Le lien de vérification se sert par un GESTE (#4235) : la page ne demande rien à
 *  l'ouverture.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';

const ADRESSE = '/auth/verifier-email?token=jeton-temoin';
const CONFIRMER = 'Confirmer mon adresse';

test('l’adresse se vérifie au bouton, jamais à l’ouverture', async ({ page }) => {
	const envois: string[] = [];
	page.on('request', (r) => {
		if (new URL(r.url()).pathname === '/api/auth/verifier-email')
			envois.push(`${r.method()} ${r.postData()}`);
	});
	await simulerApi(page, (chemin) =>
		chemin.endsWith('/verifier-email')
			? { message: 'Adresse e-mail vérifiée avec succès.' }
			: undefined,
	);
	await page.goto(ADRESSE);
	await attendreHydratation(page);
	const bouton = page.getByRole('button', { name: CONFIRMER });
	await expect(bouton).toBeVisible();
	expect(envois, 'la page a servi le lien sans geste').toEqual([]);

	await bouton.click();
	await expect(page.getByText('Adresse e-mail vérifiée !')).toBeVisible();
	expect(envois).toEqual(['POST {"token":"jeton-temoin"}']);
	await expect(bouton).toHaveCount(0);
});

test('un lien sans jeton le dit, sans bouton', async ({ page }) => {
	await simulerApi(page);
	await page.goto('/auth/verifier-email');
	await attendreHydratation(page);
	await expect(page.getByText('Lien de vérification invalide.')).toBeVisible();
	await expect(page.getByRole('button', { name: CONFIRMER })).toHaveCount(0);
});
