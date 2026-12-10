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
 *  La mesure vit dans `./anglais.ts`, commune aux écrans du conseil et de l'administration
 *  (#3301). L'API est simulée (`simulerApi`) : les listes sont vides, et ce qui se juge est ce que
 *  l'écran écrit lui-même — en-têtes, onglets, états vides, formulaires, boutons.
 */
import { attendreHydratation, expect, MEMBRE_CS, test } from './aides';
import { resteEnFrancais, simulerAnglais } from './anglais';
import { attendreSansDefilementHorizontal } from './defilement';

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

test.describe('Un compte qui a choisi l’anglais', () => {
	for (const ecran of ECRANS) {
		test(`${ecran} : rien du catalogue en français, rien à défiler en largeur @mise-en-page`, async ({
			page,
		}) => {
			await simulerAnglais(page, MEMBRE_CS);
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
