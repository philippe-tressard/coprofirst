/*
 *  **La sélection des accès d'un bail** (`ModaleAccesBail`, #3462).
 *
 *  Le tri des accès retenus (chez le locataire ou non) était écrit quatre fois : dans le
 *  transfert, dans la récupération et dans les deux compteurs des boutons. Il passe par
 *  une fonction appelée dans un `$:`, qui doit recevoir la liste et les sélections en
 *  argument : lues par fermeture, Svelte ne recalculerait plus les compteurs, et ni
 *  jscpd ni svelte-check ne le verraient. Ce test coche, décoche, transfère, et lit les
 *  compteurs à chaque pas. Il tient aussi le report de la réponse du serveur dans la
 *  liste : un Vigik et une télécommande partagent ici le même identifiant.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import type { AccesBail } from '#lib/api/index.ts';
import { BAIL, BAILLEUR } from './bail-donnees';

const LOT = {
	id: 1,
	numero: '12',
	batiment_nom: 'Bât. 2',
	batiment_situation: 'Bât. 2',
	type: 'appartement',
	etage: 2,
	etage_libelle_complet: '2ème étage',
	libelle_type_complet: 'Appartement',
};

function acces(
	type: 'vigik' | 'telecommande',
	id: number,
	code: string,
	autre: Partial<AccesBail> = {},
): AccesBail {
	return {
		id,
		code,
		type,
		lot_id: 1,
		lot_type: 'appartement',
		lot_libelle_type: 'Appartement',
		lot_label: 'Lot 12',
		statut: 'actif',
		chez_locataire: false,
		bail_id: null,
		eligible_transfert: true,
		recommande: false,
		motif_non_eligible: null,
		cree_le: '2026-01-01T00:00:00',
		...autre,
	};
}

const CHEZ_MOI = acces('vigik', 1, 'V-CHEZ-MOI', { recommande: true });
const CHEZ_LUI = acces('vigik', 2, 'V-CHEZ-LUI', { chez_locataire: true, bail_id: 7 });
const TELECOMMANDE = acces('telecommande', 1, 'T-CHEZ-MOI');

async function ouvrir(
	page: Page,
	lot = LOT,
	liste = [CHEZ_MOI, CHEZ_LUI, TELECOMMANDE],
	rendus: unknown[] = [],
) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return BAILLEUR;
		if (chemin === '/api/lots/mes-lots') return [lot];
		if (chemin === '/api/bailleur/mes-baux') return [BAIL];
		if (chemin === '/api/bailleur/baux/7/acces') return liste;
		//  Le serveur rend la télécommande confiée ; le Vigik de même id ne bouge pas.
		if (chemin === '/api/bailleur/baux/7/transferer-acces')
			return [{ ...TELECOMMANDE, chez_locataire: true, bail_id: 7 }];
		if (chemin === '/api/bailleur/baux/7/recuperer-acces') return rendus;
	});
	await page.goto('/mon-lot');
	await attendreHydratation(page);
	await page.getByRole('button', { name: /Accès/ }).click();
}

const ligne = (page: Page, code: string) => page.getByRole('row').filter({ hasText: code });
const transferer = (page: Page) => page.getByRole('button', { name: /^Transférer \(/ });
const recuperer = (page: Page) => page.getByRole('button', { name: /Récupérer \(/ });

test('les compteurs suivent chaque case, et le transfert est reporté dans la liste', async ({
	page,
}) => {
	await ouvrir(page);
	//  Présélection : l'accès recommandé, chez le bailleur.
	await expect(transferer(page)).toHaveText('Transférer (1)');
	await expect(recuperer(page)).toHaveCount(0);

	await ligne(page, 'V-CHEZ-LUI').getByRole('checkbox').check();
	await expect(recuperer(page)).toContainText('Récupérer (1)');
	await ligne(page, 'T-CHEZ-MOI').getByRole('checkbox').check();
	await expect(transferer(page)).toHaveText('Transférer (2)');
	await ligne(page, 'V-CHEZ-MOI').getByRole('checkbox').uncheck();
	await expect(transferer(page)).toHaveText('Transférer (1)');

	await transferer(page).click();
	//  La sélection est vidée ; la télécommande est désormais chez le locataire.
	await expect(transferer(page)).toHaveCount(0);
	await expect(recuperer(page)).toHaveCount(0);
	await ligne(page, 'T-CHEZ-MOI').getByRole('checkbox').check();
	await expect(recuperer(page)).toContainText('Récupérer (1)');
	await expect(transferer(page)).toHaveCount(0);
	//  Le Vigik de même identifiant n'a pas été remplacé par la télécommande.
	await ligne(page, 'V-CHEZ-MOI').getByRole('checkbox').check();
	await expect(transferer(page)).toHaveText('Transférer (1)');
});

test('un bail de parking : l’avertissement Vigik, puis ses télécommandes à confier (#3934)', async ({
	page,
}) => {
	//  L'avertissement REMPLAÇAIT la liste : un bail de parking ne pouvait rien recevoir.
	await ouvrir(page, { ...LOT, type: 'parking', libelle_type_complet: 'Parking' }, [TELECOMMANDE]);
	await expect(page.getByText('Ce bail concerne un parking.')).toBeVisible();
	await ligne(page, 'T-CHEZ-MOI').getByRole('checkbox').check();
	await expect(transferer(page)).toHaveText('Transférer (1)');
});

/*  « Tout récupérer » vise ce que la route reprend (#3962) : les badges de CE bail, et celui
 *  « chez le locataire » de son lot sans bail. */
const toutRecuperer = (page: Page) =>
	page.getByRole('dialog').getByRole('button', { name: /Tout récupérer/ });

test('un badge tenu au titre d’un autre bail n’affiche pas « Tout récupérer »', async ({
	page,
}) => {
	const ailleurs = { ...CHEZ_LUI, bail_id: 99, eligible_transfert: false };
	const sansBailAilleurs = { ...ailleurs, id: 3, code: 'V-AILLEURS', bail_id: null, lot_id: 44 };
	await ouvrir(page, LOT, [CHEZ_MOI, ailleurs, sansBailAilleurs]);
	await expect(ligne(page, 'V-CHEZ-LUI')).toBeVisible();
	await expect(toutRecuperer(page)).toHaveCount(0);
});

for (const [cas, rendus, avis] of [
	['repris', [{ ...CHEZ_LUI, chez_locataire: false, bail_id: null }], 'Accès récupérés'],
	['rien repris', [], 'Aucun accès à récupérer pour ce bail'],
] as const) {
	test(`« Tout récupérer » dit ce que le serveur a rendu : ${cas}`, async ({ page }) => {
		const sansBail = { ...CHEZ_LUI, bail_id: null, lot_id: BAIL.lot_id };
		await ouvrir(page, LOT, [CHEZ_MOI, sansBail], [...rendus]);
		await toutRecuperer(page).click();
		await page.getByRole('button', { name: 'Confirmer' }).click();
		await expect(page.getByText(avis)).toBeVisible();
		await expect(toutRecuperer(page)).toHaveCount(rendus.length ? 0 : 1);
	});
}
