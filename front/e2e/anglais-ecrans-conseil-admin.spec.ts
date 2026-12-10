/**
 *  Les écrans du CONSEIL et de l'ADMINISTRATION en anglais (#3301, chantier bilingue #3291).
 *
 *  Le pendant de `anglais-ecrans-residents.spec.ts` pour les zones du lot 6 : Espace CS,
 *  prestataires, administration et le point du conseil ouvert par lien. Chaque ONGLET est
 *  visité, car chacun se charge à part (`ChargementDiffere`) : un onglet oublié ne se
 *  verrait pas depuis le premier. Deux mesures, au bureau comme au mobile — rien du
 *  catalogue ne reste en français, rien ne défile en largeur.
 *
 *  Les onglets se LISENT dans les déclarations des pages (`pages.ts`, `pages-roles.ts`), lues
 *  comme du texte : un onglet neuf y est visité d'office, sans liste à tenir ici. Importer
 *  `src/lib` casserait la collecte des specs.
 */
import { readFileSync } from 'node:fs';
import { attendreHydratation, expect, MEMBRE_CS, test } from './aides';
import { resteEnFrancais, simulerAnglais } from './anglais';
import { attendreSansDefilementHorizontal } from './defilement';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

/** Les adresses des onglets des trois pages, lues dans leurs déclarations. */
function onglets(): string[] {
	const routes = new Set<string>();
	for (const fichier of ['pages.ts', 'pages-roles.ts']) {
		const source = readFileSync(new URL(`../src/lib/${fichier}`, import.meta.url), 'utf8');
		for (const m of source.matchAll(/route:\s*'(\/(?:admin|espace-cs|prestataires)\b[^']*)'/g))
			routes.add(m[1]);
	}
	return [...routes].sort();
}

const ECRANS = [...onglets(), '/espace-cs/reglement'];

/** Le compte rendu qu'ouvre le lien du point du conseil (`/point-cs/<jeton>`). */
const POINT = {
	etat: 'a_valider',
	debut: '2026-10-19T17:00:00',
	fin: null,
	a_distance: false,
	lieu: '1 rue Test',
	ou: 'Sur place — 1 rue Test',
	presents: ['Camille Témoin'],
	abordees: [],
	non_traitees: [],
	deja_valide: false,
	echeance: '2026-10-26T15:00:00',
};

test('les onglets des trois pages sont lus', () => {
	//  Le cas zéro : une lecture ratée ne visiterait rien, et tout serait vert.
	expect(ECRANS.filter((e) => e.startsWith('/admin')).length).toBeGreaterThan(10);
	expect(ECRANS.filter((e) => e.startsWith('/espace-cs')).length).toBeGreaterThan(3);
	expect(ECRANS.filter((e) => e.startsWith('/prestataires')).length).toBeGreaterThan(2);
});

test.describe('Un compte qui a choisi l’anglais — conseil et administration', () => {
	for (const ecran of [...ECRANS, '/point-cs/abc']) {
		test(`${ecran} : rien du catalogue en français, rien à défiler en largeur @mise-en-page`, async ({
			page,
		}) => {
			await simulerAnglais(page, ecran.startsWith('/admin') ? ADMIN : MEMBRE_CS, (chemin) =>
				chemin === '/api/points-conseil/lien/abc' ? POINT : undefined,
			);
			await page.goto(ecran);
			await attendreHydratation(page);
			await expect(page.locator('html')).toHaveAttribute('lang', 'en');
			await expect
				.poll(() => resteEnFrancais(page), { message: `${ecran} : textes restés en français` })
				.toEqual([]);
			await attendreSansDefilementHorizontal(page, ecran);
		});
	}
});
