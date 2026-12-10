/**
 *  Ce qu'un écran EN ANGLAIS laisse en français — la mesure commune des specs de la seconde
 *  langue (#3300, #3301, chantier #3291) : `anglais-ecrans-residents.spec.ts` et
 *  `anglais-ecrans-conseil-admin.spec.ts`.
 *
 *  Un nœud de texte, ou un nom lu (`aria-label`, `title`, `placeholder`, `alt`), égal à une clé
 *  française dont la traduction diffère, c'est un `$t` oublié ou un texte traduit à la portée
 *  d'un module, avant que la langue soit posée. Ce qui reste en français EXPRÈS se tient sous
 *  `lang="fr"` (canaux collectifs, textes juridiques) et n'est pas lu.
 *
 *  Le catalogue se lit dans `tables-clients.json` (`catalogueAnglais`), la copie que le serveur
 *  publie aux apps : importer `src/lib/i18n` casserait la collecte des specs.
 */
import { readFileSync } from 'node:fs';
import type { Page } from '@playwright/test';
import { simulerApi } from './aides';

const CATALOGUE: Record<string, string> = JSON.parse(
	readFileSync(new URL('../tables-clients.json', import.meta.url), 'utf8'),
).tables.catalogueAnglais.valeur;

/** Les clés dont l'anglais diffère : les seules qu'un oubli laisse voir. */
const CLES_TRADUITES = Object.entries(CATALOGUE)
	.filter(([fr, en]) => fr !== en)
	.map(([fr]) => fr);

/**
 *  Simule l'API d'un compte qui a choisi l'anglais. `compte` : le témoin (`MEMBRE_CS`, un
 *  administrateur…) ; son prénom devient « Camille », car « CS » est aussi une clé du
 *  catalogue — une DONNÉE qu'on lirait comme un oubli. `reponses` : les autres réponses
 *  simulées de l'écran, comme pour `simulerApi`.
 */
export async function simulerAnglais(
	page: Page,
	compte: Record<string, unknown>,
	reponses: (chemin: string) => unknown = () => undefined,
) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/langue')
			return { langue: 'en', choix: 'en', langues: ['fr', 'en'], par_defaut: 'fr' };
		if (chemin === '/api/auth/me') return { ...compte, prenom: 'Camille', langue: 'en' };
		return reponses(chemin);
	});
}

/** Les textes de la page qui sont encore une clé française du catalogue. */
export async function resteEnFrancais(page: Page): Promise<string[]> {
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
