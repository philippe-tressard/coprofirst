/*
 *  **Le manuel tient dans la largeur d'un téléphone** (#3178, 28/11/2026).
 *
 *  Le manuel est un fichier statique, hors des écrans Svelte : aucun test de mise
 *  en page ne le chargeait. Sa grille posait `1fr`, une piste qui ne descend pas
 *  sous la largeur minimale de son contenu — et les tableaux de « Ouvrir une
 *  affaire » l'élargissaient à 608 px. Sur un téléphone de 320 à 390 px, la page
 *  entière s'affichait dézoomée. Un tableau trop large défile désormais dans sa
 *  boîte (`.table-defile`), jamais la page.
 *
 *  Joué sur les deux profils et sous WebKit (`@mise-en-page`), à trois largeurs :
 *  le plus petit téléphone courant, un iPhone, et juste au-dessus de la bascule
 *  à 768 px, où la marge du menu reprend 260 px.
 */
import { simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';

//  Les deux langues (#3339) : les styles sont les mêmes, pas la longueur des mots.
const MANUELS = ['/manuel-utilisateur.html', '/manuel-utilisateur.en.html'];
const LARGEURS = [320, 375, 800];

test('le manuel ne défile pas en largeur, du plus petit téléphone au bureau étroit @mise-en-page', async ({
	page,
}) => {
	await simulerApi(page, (chemin) =>
		chemin === '/api/config' ? { site_nom: 'Résidence Exemple' } : undefined,
	);
	for (const manuel of MANUELS) {
		for (const largeur of LARGEURS) {
			await page.setViewportSize({ width: largeur, height: 800 });
			await page.goto(manuel);
			await attendreSansDefilementHorizontal(page, `${manuel} à ${largeur} px`);
		}
	}
});
