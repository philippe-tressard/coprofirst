/*
 *  **Espace CS › Plan des lots : les photos des sous-sols et de leurs places (#3856).**
 *
 *  Ce que le test tient :
 *    1. la photo d'une place s'ouvre à côté de sa case, sans quitter le schéma — la case,
 *       elle, mène toujours à la fiche ; celles du niveau s'ouvrent depuis son en-tête ;
 *    2. l'écran prévient AVANT l'envoi (plaques, personnes, qui les voit), et n'envoie que
 *       son geste : la photo ajoutée, sur la cible choisie, jamais la liste entière ;
 *    3. un retrait se confirme ; refusé, rien ne part ;
 *    4. rien ne déborde en largeur au téléphone, case à photo et saisie ouvertes.
 */
import type { Page } from '@playwright/test';
import type { RetouchePhotos, SchemaCoupe } from '../src/lib/api';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { lotDeCoupe } from './coupe-donnees';
import { attendreSansDefilementHorizontal } from './defilement';

const PHOTO = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
	'base64',
);

const schema = (): SchemaCoupe => ({
	batiments: [],
	sous_sols: [
		{
			etage: -2,
			libelle: 'SS 2',
			circulations: [
				{
					code: 'bat:3/ascenseur',
					libelle: 'Bât. 3 › Ascenseur',
					lots: [
						{
							...lotDeCoupe(41, '450', 'parking', '9'),
							photos: ['/uploads/fichiers/a.jpg', '/uploads/fichiers/b.jpg'],
						},
						lotDeCoupe(42, '451', 'parking', '10'),
					],
				},
			],
			photos: ['/uploads/fichiers/entree.jpg'],
		},
	],
	non_situes: [],
});

/** Ouvre la coupe ; rend les gestes reçus par `POST /plan/photos`. */
async function ouvrir(page: Page): Promise<RetouchePhotos[]> {
	const gestes: RetouchePhotos[] = [];
	await simulerApi(page, (chemin) => (chemin === '/api/lots/schema-coupe' ? schema() : undefined));
	await page.route('**/uploads/fichiers/**', (r) =>
		r.fulfill({ contentType: 'image/png', body: PHOTO }),
	);
	await page.route(
		(url) => url.pathname === '/api/uploads/fichier',
		(r) =>
			r.fulfill({ json: { url: '/uploads/fichiers/neuve.jpg', nom: 'neuve.jpg', type: 'image' } }),
	);
	await page.route(
		(url) => url.pathname === '/api/plan/photos',
		(r) => {
			const geste = r.request().postDataJSON() as RetouchePhotos;
			gestes.push(geste);
			return r.fulfill({ json: { photos: geste.ajouter ?? [] } });
		},
	);
	await page.goto('/espace-cs/plan-lots');
	await attendreHydratation(page);
	return gestes;
}

const saisir = (page: Page) =>
	page.getByRole('button', { name: 'Déposer ou retirer des photos de SS 2' }).click();

test('les photos s’ouvrent depuis la case d’une place et depuis l’en-tête du sous-sol', async ({
	page,
}) => {
	await ouvrir(page);
	const boite = page.getByRole('dialog', { name: 'Photo en plein écran' });

	await page.getByRole('button', { name: 'Voir les photos de Place 9 (lot 450)' }).click();
	await expect(boite.locator('img')).toHaveAttribute('src', '/uploads/fichiers/a.jpg');
	await page.keyboard.press('Escape');
	await expect(boite).toBeHidden();

	await page.getByRole('button', { name: 'Voir les photos de SS 2' }).click();
	await expect(boite.locator('img')).toHaveAttribute('src', '/uploads/fichiers/entree.jpg');
	await page.keyboard.press('Escape');

	await expect(page.getByRole('link', { name: 'Place 9 (lot 450)' })).toHaveAttribute(
		'href',
		'/espace-cs/fiches?lot=41',
	);
	//  Une place sans photo n'offre rien à ouvrir.
	await expect(page.getByRole('button', { name: /Place 10/ })).toHaveCount(0);
});

test('déposer prévient des plaques, et n’envoie que la photo ajoutée à la place choisie', async ({
	page,
}) => {
	const gestes = await ouvrir(page);
	await saisir(page);
	await expect(page.getByText(/sans plaque d’immatriculation ni personne/)).toBeVisible();

	await page.getByLabel('Ce que montre la photo').selectOption({ label: 'Place 10 (lot 451)' });
	await page
		.locator('#photos-ss2-fichiers')
		.setInputFiles({ name: 'place.png', mimeType: 'image/png', buffer: PHOTO });

	//  La case gagne son bouton sans recharger le schéma.
	await expect(
		page.getByRole('button', { name: 'Voir les photos de Place 10 (lot 451)' }),
	).toBeVisible();
	expect(gestes).toEqual([{ lot_id: 42, ajouter: ['/uploads/fichiers/neuve.jpg'] }]);
});

test('un retrait se confirme', async ({ page }) => {
	const gestes = await ouvrir(page);
	await saisir(page);
	const retirer = page.getByRole('button', { name: 'Retirer entree.jpg' });

	await retirer.click();
	await page.getByRole('dialog').getByRole('button', { name: 'Annuler' }).click();
	await expect(retirer).toBeVisible();
	expect(gestes).toEqual([]);

	await retirer.click();
	await page.getByRole('dialog').getByRole('button', { name: 'Supprimer' }).click();
	await expect(retirer).toBeHidden();
	await expect(page.getByRole('button', { name: 'Voir les photos de SS 2' })).toHaveCount(0);
	expect(gestes).toEqual([{ etage: -2, retirer: ['/uploads/fichiers/entree.jpg'] }]);
});

test('la saisie et la case à photo tiennent dans la largeur @mise-en-page', async ({ page }) => {
	await ouvrir(page);
	await saisir(page);
	await expect(page.getByLabel('Ce que montre la photo')).toBeVisible();
	await attendreSansDefilementHorizontal(page, 'les photos du sous-sol');
});
