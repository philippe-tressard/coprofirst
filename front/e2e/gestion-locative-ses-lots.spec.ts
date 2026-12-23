/*
 *  **Gestion locative : ses lots seuls, conseil compris** (#3918).
 *
 *  Mes lots & accès est l'écran de chacun pour SES lots. Le conseil y tenait tous
 *  les baux de la résidence ; ils vivent désormais en Espace CS › Baux. Un membre
 *  du conseil qui loue son lot ne voit donc ici que ses baux, et les gère par les
 *  routes du bailleur ; celui qui ne loue rien n'a pas l'onglet, et un ancien lien
 *  le mène aux baux de la résidence, dans l'Espace CS ; et quiconque peut les lire —
 *  l'administrateur seul compris, sans Espace CS au menu — y trouve un lien depuis Mes lots.
 */
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { BAIL } from './bail-donnees';

const CS_BAILLEUR = { ...MEMBRE_CS, statut: 'copropriétaire_bailleur' };

test('le conseil qui loue son lot n’y voit que ses baux, et ouvre un « Nouveau bail »', async ({
	page,
}) => {
	const lus: string[] = [];
	await simulerApi(page, (chemin) => {
		if (chemin.startsWith('/api/bailleur/')) lus.push(chemin);
		if (chemin === '/api/auth/me') return CS_BAILLEUR;
		if (chemin === '/api/bailleur/mes-baux') return [BAIL];
		return undefined;
	});
	await page.goto('/mon-lot/location');
	await attendreHydratation(page);

	await expect(page.getByRole('button', { name: /Nouveau bail/ })).toBeVisible();
	await expect(page.getByRole('button', { name: /Nouveau locataire/ })).toHaveCount(0);
	await expect(page).toHaveURL(/\/mon-lot\/location$/);
	expect(lus).toContain('/api/bailleur/mes-baux');
	expect(lus).not.toContain('/api/bailleur/baux-du-conseil');
});

for (const [depart, arrivee] of [
	['/mon-lot/location', /\/espace-cs\/baux$/],
	['/mon-lot/location/archives', /\/espace-cs\/baux\/archives$/],
] as const) {
	test(`le conseil qui ne loue rien est mené de ${depart} aux baux de l’Espace CS`, async ({
		page,
	}) => {
		await simulerApi(page);
		await page.goto(depart);
		await attendreHydratation(page);
		await expect(page).toHaveURL(arrivee);
		await expect(page.getByRole('button', { name: /Nouveau locataire/ })).toBeVisible();
	});
}

test('l’administrateur seul, sans Espace CS au menu, trouve les baux depuis Mes lots', async ({
	page,
}) => {
	const ADMIN_SEUL = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN_SEUL : undefined));
	await page.goto('/mon-lot');
	await attendreHydratation(page);
	await page.getByRole('link', { name: /Tous les baux de la résidence/ }).click();
	await expect(page).toHaveURL(/\/espace-cs\/baux$/);
	await expect(page.getByRole('button', { name: /Nouveau locataire/ })).toBeVisible();
});

test('un copropriétaire hors du conseil n’a pas ce lien', async ({ page }) => {
	const COPRO = { ...MEMBRE_CS, role: 'propriétaire', roles: ['propriétaire'] };
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? COPRO : undefined));
	await page.goto('/mon-lot');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
	await expect(page.getByRole('link', { name: /Tous les baux de la résidence/ })).toHaveCount(0);
});
