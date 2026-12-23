/*
 *  **Corriger un bail montre sa date d'entrée** (#3956), dans l'écran du conseil.
 *  Le formulaire est le même chez le bailleur (`GestesBail`).
 *
 *  Connue, elle est préremplie ; inconnue, le champ est là, VIDE : l'API sert alors le jour
 *  de la saisie, qui n'est pas une date d'entrée. Ce qui est montré est ce qui part.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL } from './bail-donnees';
import { lot } from './lot-donnees';

for (const { connue, attendue } of [
	{ connue: true, attendue: '2026-01-01' },
	{ connue: false, attendue: '' },
]) {
	test(`le crayon montre la date d'entrée ${connue ? 'connue' : 'inconnue, vide'}`, async ({
		page,
	}) => {
		const bail = { ...BAIL, date_entree_connue: connue };
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/lots/admin/tous') return [lot({ id: 1, numero: '901' })];
			if (chemin === '/api/bailleur/baux-du-conseil') return [bail];
			if (chemin === '/api/bailleur/arrivants/7') return bail;
		});
		await page.goto('/espace-cs/baux');
		await attendreHydratation(page);
		await page.getByRole('button', { name: 'Modifier', exact: true }).click();

		const entree = page.getByLabel("Date d'entrée");
		await expect(entree).toBeVisible();
		await expect(entree).toHaveValue(attendue);

		await entree.fill('2026-02-03');
		const envoi = page.waitForRequest((r) => r.method() === 'PATCH');
		await page.getByRole('button', { name: 'Enregistrer' }).click();
		expect((await envoi).postDataJSON().date_entree).toBe('2026-02-03');
	});
}
