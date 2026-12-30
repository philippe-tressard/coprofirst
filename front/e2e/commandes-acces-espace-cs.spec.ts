/*
 *  **Espace CS › Comptes & accès : une demande de badge s'affiche (#1679), et se traite.**
 *
 *  Trouvé en typant le client (#1572) : l'écran lisait des champs que le serveur n'a jamais
 *  rendus. Dès qu'une commande attendait, le rendu de l'onglet levait une exception ; la
 *  conversion `as unknown as PendingAcces[]` le taisait au compilateur. L'API simulée rend
 *  donc le TYPE du client (`DEMANDE`), jamais une forme inventée.
 *
 *  Depuis #4370, la ligne ne valide plus rien : elle ouvre la demande là où elle se traite.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { DEMANDE } from './demandes-acces';

test('une demande d’accès en attente s’affiche, lisible', async ({ page }) => {
	await simulerApi(page, (chemin) => (chemin === '/api/acces/demandes' ? [DEMANDE] : undefined));
	await page.goto('/espace-cs');
	await attendreHydratation(page);

	const section = page.locator('section', {
		has: page.getByRole('heading', { name: /Demandes d'accès/ }),
	});
	const ligne = section.locator('.pending-row');
	await expect(ligne).toHaveCount(1);
	await expect(ligne).toContainText('Anne DURAND');
	//  L'acte ne range ce parking nulle part ; l'ascenseur du bâtiment 4 le dessert (#4022).
	await expect(ligne).toContainText('Bât. 4 · Parking (lot 12) · 2 × Télécommande');
	await expect(ligne).toContainText('motif : Supplémentaire');
	await expect(page.locator('.kpi-card', { hasText: "Demande(s) d'accès" })).toContainText('1');
	await expect(
		ligne.getByRole('link', { name: 'Traiter la demande de Anne DURAND' }),
	).toHaveAttribute('href', '/espace-cs/badges#demande-acces-5');
});
