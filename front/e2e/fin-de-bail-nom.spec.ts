/*
 *  **La confirmation de fin de bail nomme le locataire tel qu'il est saisi** (#3499).
 *
 *  `GesteEnPlace` rendait sa question par `{@html safeRichContent(question)}`, et
 *  `OngletGestionLocative` y glissait le nom du locataire entre deux `<strong>` : un
 *  nom venu de la BASE, saisi par quelqu'un, interprété comme du HTML puis assaini.
 *  Elle passe désormais par une clé entière, `'Confirmer la fin du bail de {nom} ?'`,
 *  le nom rendu en gras comme TEXTE par `PhraseBalisee`.
 *
 *  Ce test tient, en français et en anglais, que le nom s'affiche tel quel et en
 *  gras — y compris quand il porte des chevrons, une entité ou une apostrophe :
 *  l'ancien rendu avalait « <Martin> » et décodait « &amp; » (mesuré au lot).
 */
import type { Page } from '@playwright/test';
import { MEMBRE_CS, attendreHydratation, expect, simulerApi, test } from './aides';
import { simulerAnglais } from './anglais';

//  Des valeurs de module, pas des littéraux après un champ de nom
//  (`test_identites_fictives.py`) : ce sont des formes, pas des personnes.
const NOMS = ['Indivision <Martin>', 'Durand &amp; fils', "L'Héritier"];
const LOTS = [{ id: 1, numero: '12', batiment_nom: 'Bât. 2', type: 'appartement', etage: 2 }];

function bailDe(locataire: string) {
	return {
		id: 7,
		lot_id: 1,
		statut: 'actif',
		locataire_id: 55,
		locataire_nom_affiche: locataire,
		locataire_email: 'locataire@exemple.test',
		date_entree: '2026-01-01',
		objets: [],
	};
}

function reponses(locataire: string) {
	return (chemin: string) => {
		if (chemin === '/api/lots/mes-lots') return LOTS;
		if (chemin === '/api/bailleur/mes-baux' || chemin === '/api/bailleur/tous-les-baux')
			return [bailDe(locataire)];
	};
}

/** Ouvre la confirmation de fin du bail ; rend la question du geste. */
async function ouvrirConfirmation(page: Page) {
	await page.goto('/mon-lot/location');
	await attendreHydratation(page);
	//  Le bouton qui ouvre le geste porte son mode (`aria-pressed`) : il se trouve sans
	//  dépendre de son libellé, donc dans les deux langues.
	await page.locator('.bloc-bail button.btn-danger[aria-pressed]').click();
	const question = page.locator('.geste-question');
	await expect(question).toBeVisible();
	return question;
}

const texte = async (page: Page) =>
	((await page.locator('.geste-question').textContent()) ?? '').replace(/\s+/g, ' ').trim();

for (const nom of NOMS) {
	test(`en français, la question nomme « ${nom} » tel quel, en gras`, async ({ page }) => {
		await simulerApi(page, reponses(nom));
		const question = await ouvrirConfirmation(page);
		await expect(question.locator('strong')).toHaveText(nom);
		await expect.poll(() => texte(page)).toBe(`Confirmer la fin du bail de ${nom} ?`);
	});

	test(`en anglais, la question nomme « ${nom} » tel quel, en gras`, async ({ page }) => {
		await simulerAnglais(page, MEMBRE_CS, reponses(nom));
		const question = await ouvrirConfirmation(page);
		await expect(question.locator('strong')).toHaveText(nom);
		await expect.poll(() => texte(page)).toBe(`Confirm the end of the lease of ${nom}?`);
	});
}
