/*
 *  **Les encadrés du manuel gardent leur marge intérieure** (#3179, 28/11/2026).
 *
 *  La règle de base `.callout` avait disparu du manuel : seules restaient les
 *  quatre teintes. `padding-left` mesuré à 0 px sur les 7 encadrés, le texte
 *  touchait le filet coloré et le titre collait au paragraphe. Aucun lint ne lit
 *  le rendu : ce test MESURE chaque encadré servi, au téléphone et au bureau.
 *  La mesure est rejouée jusqu'à ce qu'elle tienne (`expect.poll`) : une boîte
 *  lue avant la fin de la mise en page ne fait ni un vert ni un rouge (#1830).
 */
import { expect, simulerApi, test } from './aides';

const MANUEL = '/manuel-utilisateur.html';

test('chaque encadré du manuel écarte son texte du filet et son titre du paragraphe @mise-en-page', async ({
	page,
}) => {
	await simulerApi(page, (chemin) =>
		chemin === '/api/config' ? { site_nom: 'Résidence Exemple' } : undefined,
	);
	for (const largeur of [375, 1280]) {
		await page.setViewportSize({ width: largeur, height: 800 });
		await page.goto(MANUEL);
		//  Les fautes, une par encadré qui en porte ; aucun encadré lu en est une
		//  aussi (cas zéro : rien de mesuré n'est pas un vert).
		await expect
			.poll(
				() =>
					page.locator('.callout').evaluateAll((encadres) => {
						if (encadres.length === 0) return ['aucun encadré lu'];
						return encadres.flatMap((e) => {
							const s = getComputedStyle(e);
							const titre = e.firstElementChild;
							const suite = titre?.nextElementSibling;
							const nom = (titre?.textContent ?? '').trim().slice(0, 40);
							const fautes: string[] = [];
							if (parseFloat(s.paddingLeft) < 12)
								fautes.push(`« ${nom} » : marge ${s.paddingLeft}`);
							if (!(parseFloat(s.borderTopRightRadius) > 0))
								fautes.push(`« ${nom} » : sans arrondi`);
							if (titre && suite) {
								const ecart =
									suite.getBoundingClientRect().top - titre.getBoundingClientRect().bottom;
								if (ecart < 4) fautes.push(`« ${nom} » : titre à ${ecart} px du paragraphe`);
							}
							return fautes;
						});
					}),
				{ message: `encadrés du manuel à ${largeur} px` },
			)
			.toEqual([]);
	}
});
