/**
 *  Les ÉCRANS DES RÉSIDENTS en anglais (#3300, chantier bilingue #3291).
 *
 *  Un compte qui a choisi l'anglais parcourt chaque écran des résidents. Deux mesures,
 *  au bureau comme au mobile :
 *  - **aucun texte du catalogue ne reste en français** : un nœud de texte, ou un nom
 *    lu (`aria-label`, `title`, `placeholder`, `alt`), égal à une clé française dont la
 *    traduction diffère, c'est un `$t` oublié ou un texte traduit à la portée d'un
 *    module, avant que la langue soit posée. Ce qui reste en français EXPRÈS se tient
 *    sous `lang="fr"` (canaux collectifs, textes juridiques) et n'est pas lu ;
 *  - **la page ne défile pas en largeur** : l'anglais n'a pas la longueur du français.
 *
 *  Le catalogue se lit dans `tables-clients.json` (`catalogueAnglais`), la copie que le
 *  serveur publie aux apps : importer `src/lib/i18n` casserait la collecte des specs.
 *  L'API est simulée (`simulerApi`) : les listes sont vides, et ce qui se juge est ce que
 *  l'écran écrit lui-même — en-têtes, onglets, états vides, formulaires, boutons.
 */
import { readFileSync } from 'node:fs';
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';

const CATALOGUE: Record<string, string> = JSON.parse(
	readFileSync(new URL('../tables-clients.json', import.meta.url), 'utf8'),
).tables.catalogueAnglais.valeur;

/** Les clés dont l'anglais diffère : les seules qu'un oubli laisse voir. */
const CLES_TRADUITES = Object.entries(CATALOGUE)
	.filter(([fr, en]) => fr !== en)
	.map(([fr]) => fr);

/** Les écrans des résidents — les routes de `(app)` hors administration et conseil. */
const ECRANS = [
	'/tableau-de-bord',
	'/actualites',
	'/tickets',
	'/residence',
	'/mon-lot',
	'/profil',
	'/sondages',
	'/annuaire',
	'/faq',
	'/delegations',
	'/notifications',
	'/calendrier',
	'/gouvernance',
	'/acces-securite',
];

async function simulerAnglais(page: Page) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/langue')
			return { langue: 'en', choix: 'en', langues: ['fr', 'en'], par_defaut: 'fr' };
		//  Le prénom du témoin (« CS ») est aussi une clé du catalogue : une DONNÉE lue
		//  comme un oubli. Celui-ci n'en est pas une.
		if (chemin === '/api/auth/me') return { ...MEMBRE_CS, prenom: 'Camille', langue: 'en' };
		return undefined;
	});
}

/** Les textes de la page qui sont encore une clé française du catalogue. */
async function resteEnFrancais(page: Page): Promise<string[]> {
	return page.evaluate((cles) => {
		const francais = new Set(cles);
		const trouves = new Set<string>();
		const exempte = (el: Element | null) => !el || el.closest('[lang="fr"]') !== null;
		const lire = (texte: string | null, el: Element | null) => {
			const propre = (texte ?? '').replace(/\s+/g, ' ').trim();
			if (propre && francais.has(propre) && !exempte(el)) trouves.add(propre);
		};
		const parcours = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
		for (let n = parcours.nextNode(); n; n = parcours.nextNode()) {
			const parent = n.parentElement;
			if (parent?.closest('script, style, noscript')) continue;
			lire(n.textContent, parent);
		}
		for (const el of document.body.querySelectorAll('[aria-label], [title], [placeholder], [alt]'))
			for (const attr of ['aria-label', 'title', 'placeholder', 'alt'])
				lire(el.getAttribute(attr), el);
		return [...trouves].sort();
	}, CLES_TRADUITES);
}

test.describe('Un compte qui a choisi l’anglais', () => {
	for (const ecran of ECRANS) {
		test(`${ecran} : rien du catalogue en français, rien à défiler en largeur @mise-en-page`, async ({
			page,
		}) => {
			await simulerAnglais(page);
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
