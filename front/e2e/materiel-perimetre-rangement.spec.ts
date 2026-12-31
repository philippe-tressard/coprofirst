/*
 *  **Espace CS › Matériel & clés : le périmètre du rangement** (#4435).
 *
 *  Ce que l'écran promet : « Périmètre » et « Lieu exact » tiennent sur une ligne à l'ordinateur,
 *  l'un sous l'autre au téléphone ; le périmètre reste facultatif ; il part à la création, se
 *  reprend pour la fiche suivante, se vide à la correction ; la carte le dit devant le lieu
 *  exact, sans le confondre avec ce que la clé ouvre. Le serveur : `api/tests/test_materiel.py`.
 */
import type { Page } from '@playwright/test';
import type { ObjetCommun } from '../src/lib/api';
import { ARBRE } from './affaire-neuve';
import { expect, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { commencerUnMateriel, fiche, objet, ouvrir, ouvrirLAjout } from './materiel-donnees';
import { noeud } from './perimetres-temoins';
import { releverEnvois } from './releves';

const LIEUX = [
	...ARBRE,
	noeud({ id: 3, code: 'bat:2', libelle: 'Bâtiment 2', ordre: 2, batiment_id: 2 }),
	noeud({ id: 4, code: 'bat:1:caves', libelle: 'Caves', parent: 'bat:1', ordre: 1 }),
];
const RANGEE = objet(1, {
	nature: 'materiel',
	repere: 'M-01',
	libelle: 'Tondeuse',
	rangement: 'Local EAU',
	rangement_perimetre: ['bat:1'],
	rangement_lieu: 'Bât. 1',
});

const ouvrirAvecArbre = (page: Page, fiches: ObjetCommun[], ancre = '') =>
	ouvrir(page, fiches, { ancre, reponses: { '/api/perimetres': LIEUX } });

test('« Périmètre » et « Lieu exact » : une ligne à l’ordinateur, deux au téléphone @mise-en-page', async ({
	page,
}) => {
	await ouvrirAvecArbre(page, []);
	const formulaire = await ouvrirLAjout(page);
	const perimetre = formulaire.getByRole('group', { name: 'Périmètre' });
	await perimetre.getByRole('button', { name: 'Bâtiment 1' }).click();
	await expect(perimetre.getByRole('button', { name: 'Caves' })).toBeVisible();

	const gauche = (await formulaire
		.locator('.field')
		.filter({ has: page.getByRole('group', { name: 'Périmètre' }) })
		.boundingBox())!;
	const droite = (await formulaire
		.locator('label.field', { hasText: 'Lieu exact' })
		.boundingBox())!;
	if (page.viewportSize()!.width >= 768) {
		expect(Math.abs(gauche.y - droite.y)).toBeLessThan(2);
		expect(droite.x).toBeGreaterThanOrEqual(gauche.x + gauche.width);
	} else {
		expect(droite.y).toBeGreaterThanOrEqual(gauche.y + gauche.height);
	}
	await attendreSansDefilementHorizontal(page, 'fiche en saisie');
});

test('facultatif, il part à la création et se reprend pour la fiche suivante', async ({ page }) => {
	await ouvrirAvecArbre(page, []);
	const envois = releverEnvois<{ corps: Record<string, unknown> }>(page, '/api/materiel');
	const { formulaire, enregistrer } = await commencerUnMateriel(page, RANGEE);
	await formulaire.getByLabel(/^Lieu exact/).fill('Local EAU');
	await expect(enregistrer).toBeEnabled();

	const batiment = formulaire
		.getByRole('group', { name: 'Périmètre' })
		.getByRole('button', { name: 'Bâtiment 1' });
	await batiment.click();
	await enregistrer.click();
	await expect(fiche(page, 1)).toContainText(/📍 Bât\. 1 —\sLocal EAU/u);
	expect(envois.at(-1)?.corps).toMatchObject({
		rangement: 'Local EAU',
		rangement_perimetre: ['bat:1'],
		perimetre_cible: [],
	});

	await ouvrirLAjout(page);
	await expect(batiment).toHaveClass(/active/);
});

test('la carte et la recherche le disent ; la correction le change', async ({ page }) => {
	await ouvrirAvecArbre(page, [RANGEE, objet(2)], '#objet-1');
	const envois = releverEnvois<{ corps: Record<string, unknown> }>(page, '/api/materiel');
	await expect(fiche(page, 1)).toContainText(/📍 Bât\. 1 —\sLocal EAU/u);
	//  Ce que la clé ouvre a son badge 🔹 : le rangement n'en est pas un.
	await expect(fiche(page, 1).locator('.badge-perimetre')).toHaveCount(0);

	await page.locator('#recherche-materiel').fill('bat. 1');
	await expect(fiche(page, 1)).toBeVisible();
	await expect(fiche(page, 2)).toHaveCount(0);

	await fiche(page, 1).getByRole('button', { name: 'Corriger la fiche' }).click();
	const perimetre = fiche(page, 1).getByRole('group', { name: 'Périmètre' });
	await expect(perimetre.getByRole('button', { name: 'Bâtiment 1' })).toHaveClass(/active/);
	await perimetre.getByRole('button', { name: 'Bâtiment 1' }).click();
	await perimetre.getByRole('button', { name: 'Bâtiment 2' }).click();
	await fiche(page, 1).getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois.at(-1)?.corps.rangement_perimetre).toEqual(['bat:2']);
});
