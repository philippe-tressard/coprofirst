/*
 *  **Les encadrés du manuel gardent leur marge intérieure** (#3179, 28/11/2026).
 *
 *  La règle de base `.callout` avait disparu du manuel : seules restaient les
 *  quatre teintes. `padding-left` mesuré à 0 px sur les 7 encadrés, le texte
 *  touchait le filet coloré et le titre collait au paragraphe. Aucun lint ne lit
 *  le rendu : ce test MESURE chaque encadré servi, au téléphone et au bureau.
 */
import { expect } from '@playwright/test';
import { simulerApi, test } from './aides';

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
		const mesures = await page.locator('.callout').evaluateAll((encadres) =>
			encadres.map((e) => {
				const s = getComputedStyle(e);
				const titre = e.firstElementChild;
				const suite = titre?.nextElementSibling;
				return {
					texte: (titre?.textContent ?? '').trim().slice(0, 40),
					marge: parseFloat(s.paddingLeft),
					arrondi: parseFloat(s.borderTopRightRadius),
					ecart:
						titre && suite
							? suite.getBoundingClientRect().top - titre.getBoundingClientRect().bottom
							: null,
				};
			}),
		);
		//  Cas zéro : aucun encadré lu n'est pas un vert.
		expect(mesures.length, `encadrés lus à ${largeur} px`).toBeGreaterThan(0);
		for (const m of mesures) {
			expect(m.marge, `marge intérieure de « ${m.texte} » à ${largeur} px`).toBeGreaterThanOrEqual(
				12,
			);
			expect(m.arrondi, `arrondi de « ${m.texte} »`).toBeGreaterThan(0);
			if (m.ecart !== null) {
				expect(m.ecart, `titre et paragraphe de « ${m.texte} »`).toBeGreaterThanOrEqual(4);
			}
		}
	}
});
