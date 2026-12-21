/*
 *  **Le commentaire d'un accès prend sa ligne, pas une colonne** — Espace CS ›
 *  Badges & TC (18/12/2026).
 *
 *  Une colonne « Commentaire » prenait la place des autres pour des lignes qui, le
 *  plus souvent, n'en ont pas. Le commentaire passe sous l'accès, sur toute la
 *  largeur du tableau, et seulement s'il est rempli ; le filet de l'accès passe
 *  sous lui. La spec tient les quatre faits : plus d'en-tête, une ligne pour le
 *  badge commenté et aucune pour l'autre, la pleine largeur, le filet.
 *
 *  Codes, lots et porteurs fictifs.
 */
import type { AccesAdmin } from '../src/lib/api/acces';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const BADGE: AccesAdmin = {
	id: 7,
	code: 'V-0007',
	statut: 'actif',
	chez_locataire: false,
	bail_id: null,
	lot_id: 31,
	perimetre_cible: ['bat:3'],
	perimetre_libelle: 'Bâtiment 3',
	lot_libelle: 'Appartement 931',
	cree_le: '2026-11-02T08:00:00',
	personne_exterieure: null,
	peut_confier: false,
	porteur_nom: 'Jean-Baptiste MARTIN-LEROY',
	porteur_id: 12,
	porteur_rang: 0,
	porteur_sans_compte: false,
	prestataire_id: null,
	modifie_le: '2026-12-17T09:30:00',
	modifie_par_nom: null,
	exception_cs: false,
	commentaire: 'Remis en main propre au gardien, à restituer au départ.',
	note_occupant: null,
};
const SANS_COMMENTAIRE: AccesAdmin = { ...BADGE, id: 8, code: 'V-0008', commentaire: '  ' };

test('Badges & TC : le commentaire vit sous son accès, sur toute la largeur', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/vigiks') return [BADGE, SANS_COMMENTAIRE];
	});
	await page.setViewportSize({ width: 1100, height: 900 });
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);

	const table = page.locator('table.table-parc');
	await expect(table.locator('thead th', { hasText: 'Commentaire' })).toHaveCount(0);

	//  Une seule ligne de commentaire : un commentaire blanc n'en ouvre pas.
	const commentaire = table.locator('tr.ligne-note');
	await expect(commentaire).toHaveCount(1);
	await expect(commentaire).toContainText(BADGE.commentaire!);

	//  Elle suit la ligne de SON accès, et la cellule couvre toute la largeur.
	const precedente = commentaire.locator('xpath=preceding-sibling::tr[1]');
	await expect(precedente).toContainText('V-0007');
	//  Mesuré dans un `poll` : la mise en page peut encore bouger (#1830).
	await expect
		.poll(() =>
			commentaire.evaluate((tr) => {
				const td = tr.querySelector('td')!;
				const ligneAcces = tr.previousElementSibling as HTMLElement;
				return {
					pleineLargeur:
						Math.round(td.getBoundingClientRect().width) ===
						Math.round(tr.getBoundingClientRect().width),
					filetAcces: getComputedStyle(ligneAcces.querySelector('td')!).borderBottomWidth,
					filetCommentaire: getComputedStyle(td).borderBottomWidth,
				};
			}),
		)
		.toEqual({ pleineLargeur: true, filetAcces: '0px', filetCommentaire: '1px' });
});

//  Sur un téléphone, le tableau défile : la cellule prend la largeur du tableau,
//  le texte, celle du cadre VISIBLE — il ne sort pas de l'écran.
test('Badges & TC : sur téléphone, le commentaire tient dans le cadre visible', async ({
	page,
}) => {
	const long = {
		...BADGE,
		commentaire: 'Badge abîmé, à remplacer au prochain passage. '.repeat(12),
	};
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/vigiks') return [long];
	});
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	const texte = page.locator('.ligne-note-texte');
	await expect(texte).toBeVisible();
	await expect
		.poll(() =>
			texte.evaluate((el) => {
				const cadre = el.closest('.table-wrap')!.getBoundingClientRect();
				const boite = el.getBoundingClientRect();
				const table = el.closest('table')!.getBoundingClientRect();
				return {
					tableDefile: table.width > cadre.width,
					dansLeCadre: boite.left >= cadre.left && boite.right <= cadre.right + 1,
				};
			}),
		)
		.toEqual({ tableDefile: true, dansLeCadre: true });
});
