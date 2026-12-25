/*
 *  **L'aperçu nomme qui ne recevra rien** (#2006, 15/10/2026).
 *
 *  Un commentaire adressé au conseil n'a pas atteint deux de ses membres, que
 *  l'aperçu annonçait pourtant : l'envoi les écartait ensuite, sans un mot. Le
 *  serveur rend désormais `ecartes` — tri par la fonction même de l'envoi — et
 *  l'écran les montre sous « Ne recevront rien », avec le motif.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { apercuCourriel, soumettreUnePanne } from './apercu-diffusion-aides';

const APERCU = apercuCourriel({ destinataires: ['durand@exemple.test'] });

test('L’aperçu de la Diffusion nomme le membre écarté et son motif', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets/apercu-diffusion') return APERCU;
	});
	await page.goto('/tickets');
	await attendreHydratation(page);
	await soumettreUnePanne(page);

	const ecartes = page.locator('.apercu-ecartes');
	await expect(ecartes).toContainText('Ne recevront rien');
	await expect(ecartes).toContainText('Paul MARTIN — pas d’adresse renseignée');
	await expect(page.getByText('durand@exemple.test')).toBeVisible();
});
