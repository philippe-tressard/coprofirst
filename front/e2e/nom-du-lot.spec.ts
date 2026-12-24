/*
 *  **Un lot se nomme par sa porte ou sa place, puis son numéro** (#3975).
 *
 *  « Bât. 1 / Logement 321 (lot 312) », « Parking 50 (lot 490) », « Cave (lot 417) » quand la
 *  porte n'est pas connue. Le nom est servi (`nom_du_lot`) ; ici, les écrans qu'aucun autre
 *  spec n'ouvre : la demande d'accès, l'audit des associations, le profil — et la largeur du
 *  téléphone, puisque le nom est plus long que le numéro seul.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { BAIL, BAILLEUR } from './bail-donnees';
import { chargesSimulees } from './charges-simulees';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { lot } from './lot-donnees';

const annexe = (id: number, numero: string, type: string, nom: string) =>
	lot({
		id,
		numero,
		type,
		nature: type,
		type_appartement: null,
		batiment_id: null,
		batiment_nom: null,
		batiment_situation: null,
		est_logement_de_reference: false,
		libelle_nature: nom.split(' ')[0],
		nom_du_lot: nom,
	});

const LOTS = [
	lot({ id: 1, numero: '312', numero_usage: '321', nom_du_lot: 'Logement 321 (lot\u00a0312)' }),
	annexe(2, '490', 'parking', 'Parking 50 (lot\u00a0490)'),
	annexe(3, '417', 'cave', 'Cave (lot\u00a0417)'),
];
/** Un nom courant remplace la nature ET la porte dans le nom servi : elle se lit dessous. */
const LOCAL = {
	...annexe(4, '12', 'cave', 'Local à vélos (lot\u00a012)'),
	nom_courant: 'Local à vélos',
	numero_usage: '7',
};

async function ouvrir(page: Page, compte: object, adresse: string, lots = LOTS) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return compte;
		if (chemin === '/api/lots/mes-lots') return lots;
		if (chemin === '/api/lots/mes-charges') return chargesSimulees(lots);
		if (chemin === '/api/bailleur/mes-baux') return [BAIL];
		if (chemin === '/api/admin/audit/user-lots')
			return LOTS.map((l) => ({
				user_lot_id: l.id,
				user_id: 30,
				user_nom: 'Claire BAILLEUR',
				user_statut: 'copropriétaire_bailleur',
				lot_id: l.id,
				lot_numero: l.numero,
				lot_nom: l.nom_du_lot,
				lot_type: l.type,
				lot_libelle_type: l.libelle_type,
				batiment: l.batiment_nom ?? '—',
				type_lien: 'propriétaire',
			}));
	});
	await page.goto(adresse);
	await attendreHydratation(page);
}

test('« Nouvel accès » propose chaque lot sous son nom entier @mise-en-page', async ({ page }) => {
	await ouvrir(page, BAILLEUR, '/mon-lot/badges');
	await page.getByRole('button', { name: /Nouvel accès/ }).click();
	await expect(page.getByLabel('Lot concerné').getByRole('option')).toHaveText([
		'— Sélectionner —',
		'Bât. 1 / Logement 321 (lot 312)',
		'Parking 50 (lot 490)',
		'Cave (lot 417)',
	]);
	await attendreSansDefilementHorizontal(page);
});

test('« Mes lots » nomme chaque lot, sans défiler en largeur @mise-en-page', async ({ page }) => {
	await ouvrir(page, BAILLEUR, '/mon-lot');
	const cartes = page.locator('.lot-possede-card');
	await expect(cartes.filter({ hasText: 'Parking 50 (lot 490)' })).toHaveCount(1);
	await expect(cartes.filter({ hasText: 'Cave (lot 417)' })).toHaveCount(1);
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'Mes lots');
});

test('un lot au nom courant garde sa porte sur sa carte @mise-en-page', async ({ page }) => {
	await ouvrir(page, BAILLEUR, '/mon-lot', [...LOTS, LOCAL]);
	const carte = page.locator('.lot-possede-card').filter({ hasText: 'Local à vélos (lot 12)' });
	await expect(carte).toContainText('Porte ou place 7');
	//  Ailleurs la porte est déjà dans le nom : elle ne se dit pas deux fois.
	await expect(page.getByText(/Porte ou place \d/)).toHaveCount(1);
});

test('l’audit trouve un lot par sa place comme par son numéro @mise-en-page', async ({ page }) => {
	const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };
	await ouvrir(page, ADMIN, '/admin?onglet=audit_lots');
	const lignes = page.getByRole('row').filter({ hasText: /\(lot\s\d+\)/ });
	await expect(lignes).toHaveCount(3);
	//  Le nom ne chevauche pas la colonne voisine : il passe à la ligne au téléphone.
	const nom = lignes.first().locator('.nom-lot');
	expect(await nom.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
	const champ = page.locator('#audit-lots-recherche');
	for (const mots of ['parking 50', '490']) {
		await champ.fill(mots);
		await expect(lignes).toHaveCount(1);
		await expect(lignes).toContainText('Parking 50 (lot 490)');
	}
	await attendreSansDefilementHorizontal(page);
});

test('le profil nomme les lots, et le logement dont on saisit l’étage @mise-en-page', async ({
	page,
}) => {
	await ouvrir(page, BAILLEUR, '/profil');
	await expect(page.locator('.ligne-lot').first()).toHaveText(
		/Bât\. 1 \/ Logement 321 \(lot\s312\)\s+·\sT3/,
	);
	await expect(page.getByLabel('Bât. 1 / Logement 321 (lot 312)')).toBeVisible();
	await attendreSansDefilementHorizontal(page);
});
