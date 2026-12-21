/*
 *  **Ce que l'occupant lit de son badge** — Mes lots & accès (21/12/2026).
 *
 *  > « pour les vigiks, peux tu afficher aussi le champ commentaire coté utilisateur »
 *
 *  Le commentaire du conseil reste à lui seul (`test_acces_note_occupant.py` tient que
 *  le serveur ne le sert pas) : l'occupant lit la NOTE que le conseil écrit pour lui, sur
 *  sa ligne, avec le lot, la date de la dernière modification et, pour le
 *  copropriétaire, « Chez le locataire » sur un badge remis. Le locataire, chez qui
 *  tous ses badges le sont, ne lit pas cette mention. Le conseil saisit les deux textes
 *  dans deux champs, et les deux partent.
 *
 *  Codes, lots et comptes fictifs.
 */
import type { Request } from '@playwright/test';
import type { AccesPorteur } from '../src/lib/api/acces';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { nouvelAccesAvecPorteur } from './parc-acces';

const NOTE = 'Reprogrammé : il ouvre désormais le local vélos.';

const BADGE: AccesPorteur = {
	id: 8,
	code: 'V-0008',
	statut: 'actif',
	chez_locataire: true,
	bail_id: 4,
	lot_id: 31,
	perimetre_cible: [],
	perimetre_libelle: '',
	lot_libelle: 'Appartement 931',
	cree_le: '2026-11-02T08:00:00',
	personne_exterieure: null,
	peut_confier: false,
	note_occupant: NOTE,
	modifie_le: '2026-12-17T09:30:00',
};
const SANS_NOTE: AccesPorteur = { ...BADGE, id: 9, code: 'V-0009', note_occupant: null };

test('Mes lots & accès : la note du conseil, le lot et la date se lisent sous le badge', async ({
	page,
}) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks') return [BADGE, SANS_NOTE];
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);

	const table = page.locator('table.table-acces').first();
	await expect(table.locator('thead th', { hasText: 'Lot' })).toHaveCount(1);
	await expect(table.getByText('Appartement 931').first()).toBeVisible();
	await expect(table.getByText('Modifié le 17/12/2026').first()).toBeVisible();
	//  Le copropriétaire lit la remise au locataire.
	await expect(table.getByText('Chez le locataire')).toHaveCount(2);

	//  Une seule ligne de note, sous SON badge.
	const note = table.locator('tr.ligne-note');
	await expect(note).toHaveCount(1);
	await expect(note).toContainText('Note du conseil syndical');
	await expect(note).toContainText(NOTE);
	await expect(note.locator('xpath=preceding-sibling::tr[1]')).toContainText('V-0008');
});

test('Mes lots & accès : le locataire ne lit pas « Chez le locataire » sur ses badges', async ({
	page,
}) => {
	const LOCATAIRE = { ...MEMBRE_CS, statut: 'locataire', role: 'résident', roles: ['résident'] };
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return LOCATAIRE;
		if (chemin === '/api/acces/mes-vigiks') return [BADGE];
	});
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);
	await expect(page.getByText('V-0008')).toBeVisible();
	await expect(page.locator('tr.ligne-note')).toContainText(NOTE);
	await expect(page.getByText('Chez le locataire')).toHaveCount(0);
});

test('Badges & TC : le conseil saisit la note pour l’occupant à part de son commentaire', async ({
	page,
}) => {
	const ecritures: Request[] = await nouvelAccesAvecPorteur(page, 'V-0078', () => undefined);
	//  La section est facultative, donc pliée : on la déplie.
	await page.getByRole('button', { name: /Commentaires/ }).click();
	await page.locator('#acces-note-occupant').fill(NOTE);
	await page.locator('#acces-commentaire').fill('Difficulté à la remise');
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();

	await expect.poll(() => ecritures.length).toBe(1);
	expect(ecritures[0].postDataJSON()).toMatchObject({
		note_occupant: NOTE,
		commentaire: 'Difficulté à la remise',
	});
});

//  Sur un téléphone, les cellules ne reviennent pas à la ligne : cinq colonnes tenues à
//  la largeur de l'écran se chevauchaient. Le tableau défile ; la note tient dans le
//  cadre VISIBLE, et « Chez le locataire » reste dans sa colonne.
test('Mes lots & accès : sur téléphone, le tableau défile et rien ne se chevauche', async ({
	page,
}) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/mes-vigiks') return [BADGE];
	});
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto('/mon-lot/badges');
	await attendreHydratation(page);
	const texte = page.locator('.ligne-note-texte');
	await expect(texte).toBeVisible();
	await expect
		.poll(() =>
			texte.evaluate((el) => {
				const cadre = el.closest('.table-wrap')!.getBoundingClientRect();
				const boite = el.getBoundingClientRect();
				const table = el.closest('table')!;
				const pastille = table.querySelector('.mes-acces-pastille')!.getBoundingClientRect();
				const cellule = table.querySelector('tbody td')!.getBoundingClientRect();
				return {
					tableDefile: table.getBoundingClientRect().width > cadre.width,
					dansLeCadre: boite.left >= cadre.left && boite.right <= cadre.right + 1,
					pastilleDansSaColonne: pastille.right <= cellule.right + 1,
				};
			}),
		)
		.toEqual({ tableDefile: true, dansLeCadre: true, pastilleDansSaColonne: true });
});
