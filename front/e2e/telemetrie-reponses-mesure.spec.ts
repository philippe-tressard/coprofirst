/*
 *  **Télémétrie : qui accepte et qui refuse la mesure** (#4257). Les nombres sont en tête de
 *  l'onglet ; chaque bouton ouvre ses personnes, et elles seules.
 */
import {
	attendreHydratation,
	expect,
	MEMBRE_CS,
	simulerApi,
	TABLEAU_TELEMETRIE_VIDE,
	test,
} from './aides';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

const REPONSES = {
	acceptent: [
		{ user_id: 2, nom: 'Bruno DURAND', repondu_le: '2026-12-28T09:00:00' },
		{ user_id: 3, nom: 'Elise FAURE', repondu_le: '2026-12-28T10:00:00' },
	],
	refusent: [{ user_id: 4, nom: 'Chloé MARTIN', repondu_le: '2026-12-28T11:00:00' }],
	sans_reponse: 5,
};

test('les réponses en tête d’onglet, et les personnes au clic', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin === '/api/telemetry/dashboard') return TABLEAU_TELEMETRIE_VIDE;
		if (chemin === '/api/mesure-audience/reponses') return REPONSES;
	});
	await page.goto('/admin?onglet=telemetry');
	await attendreHydratation(page);
	await expect(page.getByText('Sans réponse : 5')).toBeVisible();

	await page.getByRole('button', { name: '2 acceptent' }).click();
	const boite = page.getByRole('dialog', { name: 'Acceptent la mesure' });
	await expect(boite).toContainText('Bruno DURAND');
	await expect(boite).toContainText('Elise FAURE');
	await expect(boite).not.toContainText('Chloé MARTIN');
	await page.keyboard.press('Escape');

	await page.getByRole('button', { name: '1 refuse' }).click();
	await expect(page.getByRole('dialog', { name: 'Refusent la mesure' })).toContainText(
		'Chloé MARTIN',
	);
});
