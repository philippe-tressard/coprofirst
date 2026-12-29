/*
 *  **Le conseil accueille un nouveau locataire, une fois** (#3935).
 *
 *  Le bouton est sur le bloc de la PERSONNE, pas sur chaque bail ; WhatsApp est coché d'avance
 *  (arbitrage n° 131), et ce qui part est ce que la case montre ; publié, le bouton disparaît
 *  de l'écran. La règle serveur — un second envoi refusé — :
 *  `api/tests/test_bienvenue_locataire.py`.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL } from './bail-donnees';
import { lot } from './lot-donnees';

const LOGEMENT = { ...BAIL, bienvenue_publiee: false };
const PARKING = { ...LOGEMENT, id: 8, lot_id: 2 };
//  Entrée il y a deux mois ou plus — le serveur le dit : elle n'est plus une arrivante.
const ANCIENNE = {
	...LOGEMENT,
	id: 10,
	lot_id: 4,
	locataire_cle: 'nom:ancienne',
	arrivee_ancienne: true,
};
const DEJA = { ...BAIL, id: 9, lot_id: 3, locataire_cle: 'nom:autre', bienvenue_publiee: true };

async function ouvrir(page: Page, whatsappParti: boolean) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous')
			return [1, 2, 3, 4].map((id) => lot({ id, numero: `90${id}` }));
		if (chemin === '/api/bailleur/baux-du-conseil') return [LOGEMENT, PARKING, DEJA, ANCIENNE];
		if (chemin === '/api/bailleur/arrivants/7/bienvenue')
			return { ticket_id: 12, whatsapp: whatsappParti };
	});
	await page.goto('/espace-cs/baux');
	await attendreHydratation(page);
}

const bouton = (page: Page) => page.getByRole('button', { name: /Message de bienvenue/ });

async function publier(page: Page) {
	const envoi = page.waitForRequest(
		(r) =>
			r.method() === 'POST' && new URL(r.url()).pathname === '/api/bailleur/arrivants/7/bienvenue',
	);
	await page.getByRole('button', { name: 'Publier', exact: true }).click();
	return (await envoi).postDataJSON();
}

test('un bouton par personne, WhatsApp coché d’avance, et le bouton disparaît', async ({
	page,
}) => {
	await ouvrir(page, false);
	//  Trois blocs : celui aux deux lots a UN bouton ; la personne déjà accueillie et celle
	//  installée depuis deux mois n'en ont aucun.
	await expect(page.locator('.carte-locataire')).toHaveCount(3);
	await expect(bouton(page)).toHaveCount(1);

	await bouton(page).click();
	const cases = page.getByRole('checkbox');
	await expect(cases).toHaveCount(1); //  le groupe seul : ni syndic, ni conseil
	await expect(cases).toBeChecked();
	await cases.uncheck();
	expect(await publier(page)).toEqual({ partager_whatsapp: false });

	await expect(page.getByText('Message de bienvenue publié')).toBeVisible();
	await expect(bouton(page)).toHaveCount(0);
});

test('la case laissée cochée part ; diffusion éteinte, l’écran le dit', async ({ page }) => {
	await ouvrir(page, false);
	await bouton(page).click();
	await expect(page.getByRole('checkbox', { name: 'Partager sur le groupe' })).toBeChecked();
	expect(await publier(page)).toEqual({ partager_whatsapp: true });
	await expect(page.getByText(/rien n'y est parti/)).toBeVisible();
});
