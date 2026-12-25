/*
 *  **« Mes lots » dit où est un lot et ce qu'il emporte** (#2215).
 *
 *  Un résident du bâtiment 1 qui détient une place desservie par le bâtiment 3 :
 *  la carte de la place dit « Desservi par Bât. 3 › Ascenseur », jamais « Bât. 3 »
 *  en « Situé dans » ; sa part se lit dans le tableau croisé des charges, que la carte
 *  ne répète plus (#2251). Lots FICTIFS ; l'API simulée rend la forme réelle de
 *  `LotRead` (type `MonLot`).
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { chargesSimulees } from './charges-simulees';
import { lot } from './lot-donnees';

const RESIDENT = { ...MEMBRE_CS, role: 'résident', roles: ['résident'] };
const BAILLEUR = {
	...MEMBRE_CS,
	statut: 'copropriétaire_bailleur',
	role: 'propriétaire',
	roles: ['propriétaire'],
};

const PHRASE =
	'Cette place (SS 2) est desservie par Bât. 3 › Ascenseur et Bât. 3 › Escaliers. ' +
	'Elle contribue aux charges Générales pour 8/10 000.';

const PLACE = lot({
	id: 2,
	numero: '902',
	type: 'parking',
	type_appartement: null,
	etage: -2,
	batiment_id: null,
	batiment_nom: null,
	batiment_situation: null,
	est_logement_de_reference: false,
	nature: 'parking',
	numero_usage: '5 & 6',
	designation_reglement: null,
	nom_courant: null,
	libelle_type: 'Parking',
	libelle_type_complet: 'Parking',
	libelle_nature: 'Parking',
	nom_du_lot: 'Parking 5 & 6 (lot\u00a0902)',
	etage_libelle: 'SS 2',
	perimetres: [
		{
			code: 'bat:3/ascenseur',
			libelle: 'Bât. 3 › Ascenseur',
			relation: 'desservi_par',
			derive: true,
		},
		{
			code: 'bat:3/escaliers',
			libelle: 'Bât. 3 › Escaliers',
			relation: 'desservi_par',
			derive: true,
		},
	],
	quotes_parts: [
		{
			cle: 'generales',
			libelle: 'Générales',
			numerateur: 8,
			denominateur: 10000,
			perimetre: null,
			nb_lots: 174,
			somme: 10000,
			description: null,
			note: null,
			appelee: true,
			libelle_syndic: null,
		},
	],
	explication: PHRASE,
});

async function ouvrir(page: Page, compte: object) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return compte;
		if (chemin === '/api/lots/mes-lots') return [lot({}), PLACE];
		if (chemin === '/api/lots/mes-charges') return chargesSimulees([lot({}), PLACE]);
	});
	await page.goto('/mon-lot');
	await attendreHydratation(page);
}

test('la place desservie par un autre bâtiment dit sa circulation, sa part et pourquoi', async ({
	page,
}) => {
	await page.setViewportSize({ width: 1280, height: 900 }); // le tableau croisé : au bureau (#3976)
	await ouvrir(page, RESIDENT);
	const carte = page.locator('.carte-lot');
	await expect(carte.getByText('Situé dans')).toBeVisible();
	await page.getByRole('button', { name: /902/ }).click();
	await expect(carte.getByText('Bât. 3 › Ascenseur, Bât. 3 › Escaliers')).toBeVisible();
	await expect(carte.getByText('Situé dans')).toHaveCount(0);
	await expect(carte.getByRole('heading', { name: 'Parking 5 & 6 (lot 902)' })).toBeVisible();
	//  La part se lit dans le tableau croisé, plus sur la carte (#2251).
	await expect(carte.getByText(PHRASE)).toHaveCount(0);
	const charges = page.getByRole('region', { name: 'Mes charges selon le règlement' });
	await expect(
		charges.getByRole('columnheader', { name: 'Parking 5 & 6 (lot 902)' }),
	).toBeVisible();
});

test('la carte du bailleur ne porte ni sa part ni un lien vers le tableau (#4034)', async ({
	page,
}) => {
	await ouvrir(page, BAILLEUR);
	await expect(page.locator('.lot-possede-card')).toHaveCount(2);
	await expect(page.getByText(PHRASE)).toHaveCount(0);
	await expect(page.getByRole('link', { name: /Voir sa colonne/ })).toHaveCount(0);
});
