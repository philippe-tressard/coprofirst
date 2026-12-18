/*
 *  **Le badge d'un prestataire** — Espace CS › Badges & TC (18/12/2026).
 *
 *  Le ménage, l'ascensoriste détiennent des badges sans lot ni compte. Le conseil
 *  choisit « Détenu par : Un prestataire », désigne la fiche du carnet, et ce qui part
 *  au serveur porte le prestataire SEUL : ni lot, ni porteur — même choisis avant de
 *  changer de détenteur (`corpsDeSaisie`). Le serveur le refuserait sinon
 *  (`test_acces_prestataire.py`) ; ceci tient l'écran.
 *
 *  Entreprise, compte et lot fictifs.
 */
import type { Request } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';

test('Badges & TC : un badge enregistré pour un prestataire part sans lot ni porteur', async ({
	page,
}) => {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().includes('/api/acces/admin/vigik') && r.method() === 'POST') ecritures.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/prestataires')
			return [{ id: 4, nom: 'Ascenseurs Exemple', specialite: 'autre', type_prestataire: 'autre' }];
		if (chemin === '/api/admin/utilisateurs') return [{ id: 12, nom_affiche: 'Camille Exemple' }];
		return undefined;
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);

	await page.getByRole('button', { name: 'Enregistrer un accès' }).click();
	await page.locator('#acces-code').fill('V-0042');
	//  Un porteur choisi d'abord, puis le détenteur changé : il ne part pas.
	await page.getByRole('combobox').filter({ hasText: 'personne de connu' }).selectOption('12');
	await page.getByRole('button', { name: 'Un prestataire' }).click();
	await page.getByRole('combobox').filter({ hasText: 'choisir un prestataire' }).selectOption('4');
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();

	await expect.poll(() => ecritures.length).toBe(1);
	expect(ecritures[0].postDataJSON()).toMatchObject({
		code: 'V-0042',
		prestataire_id: 4,
		porteur_id: null,
		lot_id: null,
	});
});
