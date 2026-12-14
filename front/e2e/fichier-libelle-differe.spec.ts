/*
 *  **Le libellé d'une pièce jointe vaut dans les deux régimes de `FichiersUpload`**
 *  (#3509, 13/12/2026).
 *
 *  Le champ « Nom du document qui se substituera au nom du fichier » (`avecLibelle`)
 *  RENOMME le fichier avant qu'il parte. En mode immédiat, c'est fait à l'envoi.
 *  En mode DIFFÉRÉ — l'objet n'existe pas encore, le parent téléverse après la
 *  création —, `ajouter` retenait le fichier et sortait AVANT de le renommer : le
 *  champ restait affiché, et ce qu'on y tapait se perdait sans un mot. Cas
 *  relevé : les photos d'une annonce ; même défaut pour les documents joints à
 *  la création d'un contrat ou d'une fiche (`DocumentsRattaches`).
 *
 *  Ce que le test tient, de part et d'autre :
 *  - différé : la pièce retenue porte le libellé (le nom que le parent enverra),
 *    et le champ se vide comme après un envoi ;
 *  - immédiat : le fichier qui part au serveur porte le libellé — rien n'a changé.
 *
 *  L'API est simulée : l'écran est derrière une connexion (`aides.simulerApi`).
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';

/** La plus petite image png valable : le composant ne lit que le nom et le type. */
const IMAGE = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
	'base64',
);

/** Ouvre le formulaire de création, déplie ses pièces jointes, rend le contrôle. */
async function piecesJointes(page: Page, adresse: string, bouton: RegExp) {
	await page.goto(adresse);
	await attendreHydratation(page);
	await page.getByRole('button', { name: bouton }).click();
	await page
		.locator('button.section-pliee', {
			has: page.locator('.section-titre-texte', { hasText: /^Pièces jointes/ }),
		})
		.click();
	const depot = page.locator('.fichiers-upload').first();
	//  Cas zéro : sans le champ du libellé, le test ne prouverait rien.
	await expect(depot.getByLabel('Libellé du document')).toBeVisible();
	return depot;
}

test('différé : la photo retenue pour une annonce porte le libellé saisi', async ({ page }) => {
	await simulerApi(page);
	const depot = await piecesJointes(page, '/annonces', /Déposer une annonce/);

	await depot.getByLabel('Libellé du document').fill('Vélo rouge');
	await depot.locator('input[type=file]').setInputFiles({
		name: 'IMG_0042.png',
		mimeType: 'image/png',
		buffer: IMAGE,
	});

	await expect(
		depot.getByRole('button', { name: 'Retirer Vélo rouge.png' }),
		'le libellé saisi est perdu : la pièce retenue garde le nom du fichier',
	).toBeVisible();
	await expect(depot.getByRole('button', { name: 'Retirer IMG_0042.png' })).toHaveCount(0);
	//  Comme après un envoi : le libellé a servi, il ne nomme pas le fichier suivant.
	await expect(depot.getByLabel('Libellé du document')).toHaveValue('');
});

test('immédiat : le fichier envoyé pour une affaire porte toujours le libellé', async ({
	page,
}) => {
	await simulerApi(page);
	const envois: string[] = [];
	//  Une constante, pas un littéral : la valeur d'un champ `nom` passerait pour une
	//  personne (`test_identites_fictives.py`).
	const ENVOYE = 'fuite-evier.png';
	//  Après `simulerApi` : Playwright essaie la route la plus récente d'abord.
	await page.route(
		(url) => url.pathname === '/api/uploads/fichier',
		(route) => {
			envois.push(route.request().postDataBuffer()?.toString('latin1') ?? '');
			return route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({
					url: '/uploads/fuite.png',
					nom: ENVOYE,
					type: 'image',
				}),
			});
		},
	);
	const depot = await piecesJointes(page, '/tickets', /Nouvelle affaire/);

	await depot.getByLabel('Libellé du document').fill('fuite-evier');
	await depot.locator('input[type=file]').setInputFiles({
		name: 'IMG_0043.png',
		mimeType: 'image/png',
		buffer: IMAGE,
	});

	await expect.poll(() => envois.length, { message: 'aucun envoi au serveur' }).toBe(1);
	expect(envois[0]).toContain(`filename="${ENVOYE}"`);
	await expect(depot.getByLabel('Libellé du document')).toHaveValue('');
});
