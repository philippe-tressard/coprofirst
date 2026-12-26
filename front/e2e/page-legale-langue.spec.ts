/*
 *  **Une page légale dit dans quelle langue elle se sert (#3303).**
 *
 *  Le texte vient de `GET /config/legal/{cle}` : traduit seulement si la
 *  traduction est relue, sinon en français, la version qui fait foi. L'avis et le
 *  libellé du lien sont SERVIS dans la langue de l'interface ; la page les rend
 *  tels quels, et marque chaque bloc de sa langue (`lang`), pour qu'un lecteur
 *  d'écran prononce le français en français dans une interface anglaise.
 *
 *  L'écran est public : l'API est simulée, sa règle est tenue par
 *  `api/tests/test_textes_legaux_langues.py`.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';

const TEXTE = '<h2>Éditeur du service</h2><p>Un texte légal.</p>';

function servi(champs: Record<string, unknown>) {
	return {
		cle: 'mentions_legales',
		langue: 'fr',
		langue_interface: 'fr',
		fait_foi: 'fr',
		html: TEXTE,
		avis: null,
		lien_version_qui_fait_foi: null,
		...champs,
	};
}

test('une interface française : le texte, sans aucun avis', async ({ page }) => {
	await simulerApi(page, (chemin) => (chemin.includes('/config/legal/') ? servi({}) : undefined));
	await page.goto('/mentions-legales');
	await attendreHydratation(page);
	await expect(page.locator('.custom-content')).toContainText('Un texte légal.');
	await expect(page.locator('.custom-content')).toHaveAttribute('lang', 'fr');
	await expect(page.locator('.avis-langue')).toHaveCount(0);
});

test('une interface anglaise, traduction non publiée : le français et l’avis', async ({ page }) => {
	const avis = 'This text is shown in French, the authoritative version.';
	await simulerApi(page, (chemin) =>
		chemin.includes('/config/legal/') ? servi({ langue_interface: 'en', avis }) : undefined,
	);
	await page.goto('/mentions-legales');
	await attendreHydratation(page);
	const encart = page.locator('.avis-langue');
	await expect(encart).toHaveText(avis);
	await expect(encart).toHaveAttribute('lang', 'en');
	await expect(encart.locator('a')).toHaveCount(0);
	await expect(page.locator('.custom-content')).toHaveAttribute('lang', 'fr');
});

test('une traduction publiée : le lien vers le français, qui part avec ?langue=fr', async ({
	page,
}) => {
	const demandes: string[] = [];
	await simulerApi(page, (chemin, adresse) => {
		if (!chemin.includes('/config/legal/')) return undefined;
		demandes.push(adresse);
		return new URL(adresse).searchParams.get('langue') === 'fr'
			? servi({})
			: servi({
					langue: 'en',
					langue_interface: 'en',
					html: '<p>A legal text.</p>',
					avis: 'This courtesy translation is provided for information only: the French version is the authoritative one.',
					lien_version_qui_fait_foi: 'Read the French version',
				});
	});
	await page.goto('/politique-de-confidentialite');
	await attendreHydratation(page);
	await expect(page.locator('.custom-content')).toHaveAttribute('lang', 'en');
	await page.getByRole('link', { name: 'Read the French version' }).click();
	await expect(page.locator('.custom-content')).toContainText('Un texte légal.');
	await expect(page.locator('.avis-langue')).toHaveCount(0);
	expect(demandes.some((a) => a.endsWith('?langue=fr'))).toBe(true);
});
