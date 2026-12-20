/*
 *  **Le conseil enregistre le locataire qui emménage** (#3778).
 *
 *  Le conseil syndical change le nom de la platine Vigik : c'est lui qui saisit le
 *  nouvel arrivant, que son propriétaire ait un compte ou non. L'écran lui propose
 *  TOUS les lots de la résidence (`/lots/admin/tous`) ; un lot déjà loué n'est pas
 *  verrouillé, il dit qui sera remplacé. L'envoi part vers `/bailleur/arrivants`,
 *  la route du conseil — jamais vers celle du bailleur, qui refuserait un lot sans
 *  copropriétaire inscrit. La règle serveur : `api/tests/test_locataire_arrivant.py`.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL } from './bail-donnees';
import { lot } from './lot-donnees';

const LOTS = [lot({ id: 1, numero: '901' }), lot({ id: 2, numero: '902' })];

test('le conseil enregistre un arrivant sur un lot loué, qui dit qui il remplace', async ({
	page,
}) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous') return LOTS;
		if (chemin === '/api/bailleur/baux-du-conseil') return [BAIL];
		if (chemin === '/api/bailleur/arrivants') return [{ ...BAIL, id: 8, bailleur_id: null }];
	});
	await page.goto('/mon-lot/location');
	await attendreHydratation(page);

	await page.getByRole('button', { name: /Nouvel arrivant/ }).click();
	const loue = page.getByRole('checkbox', { name: /901.*remplace Paul DURAND/ });
	await expect(loue).toBeEnabled();
	await expect(page.getByRole('checkbox', { name: /902/ })).not.toHaveAccessibleName(/remplace/);

	await page.getByLabel("Date d'entrée").fill('2026-12-01');
	await loue.check();
	//  Une personne, pas un lot : sans nom ni compte, rien ne part.
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect(page.getByText('Renseignez le nom du locataire')).toBeVisible();
	await page.getByLabel('Nom', { exact: true }).fill('Martin');
	const envoi = page.waitForRequest(
		(r) => r.method() === 'POST' && new URL(r.url()).pathname === '/api/bailleur/arrivants',
	);
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	const corps = (await envoi).postDataJSON();
	expect(corps.lot_ids).toEqual([1]);
	expect(corps.locataire_nom).toBe('Martin');
	expect(corps.date_entree).toBe('2026-12-01');
});

test('sans bailleur inscrit, le bail n’offre pas les badges à confier', async ({ page }) => {
	//  Les badges se confient DEPUIS le bailleur : sans lui, personne n'en porte.
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous') return LOTS;
		if (chemin === '/api/bailleur/baux-du-conseil')
			return [BAIL, { ...BAIL, id: 8, lot_id: 2, locataire_id: null, bailleur_id: null }];
	});
	await page.goto('/mon-lot/location');
	await attendreHydratation(page);
	await expect(page.locator('.carte-locataire')).toHaveCount(2);
	await expect(page.getByRole('button', { name: /Accès/ })).toHaveCount(1);
	await expect(page.getByRole('button', { name: /Auto/ })).toHaveCount(1);
});
