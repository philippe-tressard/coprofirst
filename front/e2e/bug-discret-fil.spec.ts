/**
 *  **Au fil d'activité, un bug s'efface** (#3848, arbitrage n° 96, choisi parmi trois
 *  allures le 21/12/2026) : « ces affaires de type bug, pourrais-tu les distinguer plus
 *  discrètement dans le fil d'actualité ? ».
 *
 *  La carte prend le fond neutre de la carte archivée (pleine au survol et dépliée), et
 *  sa gouttière dit 🐛 « BUG » en gris, au lieu de la nature de l'affaire. La règle est
 *  SERVIE (`meta.affaire.discret`) : l'écran ne relit pas la catégorie.
 *
 *  Ce que rien d'autre ne verrait :
 *    • la carte d'une autre affaire qui s'effacerait aussi ;
 *    • le gris de la gouttière sous l'AA sur le fond neutre, au clair comme au sombre
 *      (la carte archivée y a déjà perdu un cinquième de son contraste, #2296).
 */
import type { Page } from '@playwright/test';
import { expect, simulerApi, test } from './aides';
import { attendreFinDesAnimations, forcerTheme, releverContrastes } from './contraste-ecran';

const LIGNE = {
	numero: 'TK-787610',
	statut: 'en_cours',
	close: false,
	priorite: 'normale',
	urgente: false,
	perimetre_cible: [],
	public_cible: null,
	reserve_perimetre: false,
	confidentiel: false,
	epingle: false,
	assiste_ia: false,
	natures: ['activite'],
	debut: null,
	fin: null,
	echeance: null,
};
const carte = (id: number, titre: string, affaire: Record<string, unknown>) => ({
	id: `tk_${id}`,
	type: 'ticket_mis_a_jour',
	date: '2026-12-21T09:19:00Z',
	titre,
	detail: 'Mise à jour',
	badges: [`#${LIGNE.numero}`],
	icon: '🛠️',
	meta: {
		ticket_id: id,
		perimetre_codes: [],
		auteur: 'Jean-Hervé KERBRAT',
		affaire: { ...LIGNE, ...affaire },
	},
});
const FLUX = {
	items: [
		carte(1, 'Le bouton Enregistrer ne répond plus', {
			categorie: 'bug',
			categorie_libelle: 'Bug',
			discret: true,
		}),
		carte(2, 'Fuite au parking', {
			categorie: 'panne',
			categorie_libelle: 'Panne',
			discret: false,
		}),
	],
	sante: {},
};

test.beforeEach(async ({ page }) => {
	await page.clock.setFixedTime(new Date('2026-12-21T11:00:00+01:00'));
});

const ouvrir = async (page: Page) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/flux') return FLUX;
	});
	await page.goto('/tableau-de-bord');
	await expect(page.locator('.flux-groupes .carte-liste')).toHaveCount(2);
};
const carteDe = (page: Page, titre: string) =>
	page.locator('.flux-groupes .carte-liste', { hasText: titre });

test('le bug s’efface et dit « BUG » ; l’autre affaire garde sa carte', async ({ page }) => {
	await ouvrir(page);
	const bug = carteDe(page, 'Le bouton Enregistrer');
	const panne = carteDe(page, 'Fuite au parking');

	await expect(bug).toHaveClass(/\battenue\b/);
	await expect(bug.locator('.gouttiere .g-nature')).toContainText('BUG');
	await expect(panne).not.toHaveClass(/\battenue\b/);
	await expect(panne.locator('.gouttiere .g-nature')).toContainText('DOSS.');

	//  Dépliée, elle reprend sa carte pleine — la forme de la carte archivée.
	await bug.click();
	await expect(bug).toHaveClass(/\bexpanded\b/);
	const fond = (l: typeof bug) => l.evaluate((el) => getComputedStyle(el).backgroundColor);
	await expect.poll(() => fond(bug)).toBe(await fond(panne));
});

for (const theme of ['clair', 'sombre'] as const) {
	test(`la gouttière grise reste lisible au thème ${theme} @sombre`, async ({ page }) => {
		await ouvrir(page);
		await forcerTheme(page, theme);
		await attendreFinDesAnimations(page);
		const releve = await releverContrastes(page, '.flux-groupes .carte-liste.attenue');
		expect(releve.mesures).toBeGreaterThan(0);
		expect(releve.contrastes).toEqual([]);
	});
}
