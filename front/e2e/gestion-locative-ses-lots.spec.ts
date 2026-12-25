/*
 *  **Gestion locative : ses lots seuls, conseil compris** (#3918).
 *
 *  Mes lots & accès est l'écran de chacun pour SES lots. Le conseil y tenait tous
 *  les baux de la résidence ; ils vivent désormais en Espace CS › Baux. Un membre
 *  du conseil qui loue son lot ne voit donc ici que ses baux, et les gère par les
 *  routes du bailleur ; celui qui ne loue rien n'a pas l'onglet, et un ancien lien
 *  le mène aux baux de la résidence, dans l'Espace CS. Mes lots n'offre AUCUN lien vers
 *  eux, conseil et administrateur compris : une vue globale vit en Espace CS ou en
 *  administration (#4032) — l'administrateur seul, sans Espace CS au menu, y trouve son lien.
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

for (const [qui, roles] of [
	['un membre du conseil', MEMBRE_CS.roles],
	['un administrateur', ['admin']],
	['un copropriétaire', ['propriétaire']],
] as const) {
	test(`Mes lots n’offre à ${qui} aucun lien vers les baux de la résidence`, async ({ page }) => {
		const COMPTE = { ...MEMBRE_CS, role: roles[0], roles };
		await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? COMPTE : undefined));
		await page.goto('/mon-lot');
		await attendreHydratation(page);
		//  L'écran est à son état final : ses lots sont lus (« Aucun lot associé »).
		await expect(page.getByRole('heading', { name: 'Aucun lot associé' })).toBeVisible();
		await expect(page.locator('main a[href^="/espace-cs"]')).toHaveCount(0);
	});
}

test('l’administrateur seul, sans Espace CS au menu, trouve les baux depuis Admin › Audit lots', async ({
	page,
}) => {
	const ADMIN_SEUL = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };
	await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN_SEUL : undefined));
	await page.goto('/admin?onglet=audit_lots');
	await attendreHydratation(page);
	await expect(page.getByText('Tous les baux en cours ont leur locataire rattaché')).toBeVisible();
	await page.getByRole('link', { name: 'Espace CS › Baux' }).click();
	await expect(page).toHaveURL(/\/espace-cs\/baux$/);
	await expect(page.getByRole('button', { name: /Nouveau locataire/ })).toBeVisible();
});
