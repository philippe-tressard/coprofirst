/*
 *  **Chaque source d'import se réexporte à son format** — Admin › Imports (#4030).
 *
 *  Le lien suit la source choisie : un export des lots offert sous « Vigik » rendrait un
 *  fichier que l'import de l'écran refuserait. Le CONTENU du fichier est tenu côté API
 *  (`api/tests/test_export_imports.py`), qui le réinjecte dans son importeur.
 */
import { MEMBRE_CS, attendreHydratation, expect, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

const EXPORTS = [
	{ source: 'Lots', url: '/api/lots/admin/imports/export.xlsx', badges: false },
	{ source: 'Télécommandes', url: '/api/acces/admin/imports-export/telecommande', badges: true },
	{ source: 'Vigik', url: '/api/acces/admin/imports-export/vigik', badges: true },
	{
		source: 'État descriptif',
		url: '/api/lots/admin/etat-descriptif/export.xlsx',
		badges: false,
	},
];

test("le lien d'export suit la source, et dit ce que le format tait @mise-en-page", async ({
	page,
}) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin.endsWith('/stats')) return { total: 0 };
		//  `EtatDescriptif` : l'atelier parcourt ces listes. La liste vide d'office faisait
		//  tomber toute la page quand elle arrivait avant la fin du test (#4043).
		if (chemin === '/api/lots/admin/etat-descriptif')
			return { cles: [], lignes: [], constats: [], lettres_citees: [], batiments: [] };
	});
	await page.goto('/admin?onglet=imports');
	await attendreHydratation(page);

	const lien = page.getByRole('link', { name: "Exporter au format d'import" });
	for (const { source, url, badges } of EXPORTS) {
		await page.getByRole('radio', { name: source, exact: true }).check({ force: true });
		await expect(lien).toHaveAttribute('href', url);
		await expect(lien).toHaveAttribute('download', '');
		await expect(page.getByText("Les badges perdus n'y sont pas")).toHaveCount(badges ? 1 : 0);
		await expect(page.getByText("Une télécommande n'y dit pas sa place")).toHaveCount(
			source === 'Télécommandes' ? 1 : 0,
		);
	}

	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page);
});
