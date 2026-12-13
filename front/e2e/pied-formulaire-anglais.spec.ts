/*
 *  **Le pied commun des formulaires dans la langue de l'interface** (#3415).
 *
 *  `PiedFormulaire` rendait ses libellés par défaut tels qu'écrits, en français : aucun de
 *  ses appelants n'en passe, et toute l'interface anglaise montrait « Annuler » et
 *  « Enregistrer ». `lint:catalogue` refuse désormais un défaut de prop français
 *  (`libellesParDefaut`) ; ce test tient le rendu, sur le geste « Noter » d'un prestataire
 *  (`GesteEnPlace` → `PiedFormulaire`), et son cas zéro français.
 */
import type { Page } from '@playwright/test';
import { MEMBRE_CS, attendreHydratation, expect, simulerApi, test } from './aides';
import { simulerAnglais } from './anglais';

const reponses = (api: string) => {
	if (api === '/api/prestataires')
		return [
			{
				id: 1,
				nom: 'Ascenseurs Témoin',
				specialite: 'ascenseur',
				type_prestataire: 'maintenance_depannage',
				actif: true,
				archivee: false,
			},
		];
	if (api === '/api/prestataires/affaires-a-noter') return [];
};

async function ouvrirLeGeste(page: Page, noter: string) {
	await page.goto('/prestataires');
	await attendreHydratation(page);
	const carte = page.locator('#presta-1');
	await carte.getByText('Ascenseurs Témoin').first().click();
	await carte.getByRole('button', { name: noter }).click();
	return carte.locator('.form-actions');
}

test('en anglais, le pied d’un formulaire dit Cancel et Save', async ({ page }) => {
	await simulerAnglais(page, MEMBRE_CS, reponses);
	const pied = await ouvrirLeGeste(page, '⭐ Rate');
	await expect(pied.getByRole('button')).toHaveText(['Cancel', 'Save']);
});

test('cas zéro : en français, le pied dit Annuler et Enregistrer', async ({ page }) => {
	await simulerApi(page, reponses);
	const pied = await ouvrirLeGeste(page, '⭐ Noter');
	await expect(pied.getByRole('button')).toHaveText(['Annuler', 'Enregistrer']);
});
