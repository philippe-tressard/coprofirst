/**
 *  **Le nombre de suites d'un dossier se lit dans sa gouttière, sans l'ouvrir**
 *  (maquette B « Gouttière », choisie parmi cinq le 21/12/2026, #3853).
 *
 *  Au Fil comme dans Dossiers, sous le classement — et sous la vignette d'échéance
 *  quand le dossier est daté (n° 81). Le nombre est SERVI (`nombre_suites`, au Fil
 *  dans `meta.affaire`), jamais compté à l'écran.
 *
 *  Ce que rien d'autre ne verrait :
 *    • l'accord (« 1 suite », « 4 suites ») et le silence à zéro ;
 *    • l'ordre des étages de la colonne, que le créneau de `Gouttiere` décide ;
 *    • un compte qui sortirait de la colonne de cinq rem, ou de la ligne du téléphone.
 */
import type { Locator, Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { AFFAIRE } from './affaire-close-donnees';
import { attendreSansDefilementHorizontal } from './defilement';

const OUVERTE = {
	...AFFAIRE,
	statut: 'en_cours',
	statut_libelle: 'En cours',
	close: false,
	colonne_kanban: 'en_cours',
	synthese_validee: false,
};
const DOSSIERS = [
	{ ...OUVERTE, id: 42, numero: 'TK-142', titre: 'Fuite au plafond du parking', nombre_suites: 4 },
	{ ...OUVERTE, id: 43, numero: 'TK-143', titre: 'Ampoule du hall', nombre_suites: 1 },
	{ ...OUVERTE, id: 44, numero: 'TK-144', titre: 'Interphone muet', nombre_suites: 0 },
];

const LIGNE = {
	numero: 'TK-150',
	categorie: 'entretien',
	categorie_libelle: 'Entretien',
	statut: 'en_cours',
	close: false,
	priorite: 'normale',
	urgente: false,
	perimetre_cible: [],
	public_cible: null,
	reserve_perimetre: false,
	confidentiel: false,
	epingle: false,
	assiste_ia: false,
};
const carteDuFil = (id: number, titre: string, affaire: Record<string, unknown>) => ({
	id: `tk_${id}`,
	type: 'ticket_ouvert',
	date: '2026-10-21T08:00:00Z',
	titre,
	detail: 'Mise à jour',
	badges: [`#${LIGNE.numero}`, 'Entretien'],
	icon: '🛠️',
	meta: { ticket_id: id, perimetre_codes: [], affaire: { ...LIGNE, ...affaire } },
});
const FLUX = {
	items: [
		carteDuFil(50, 'Vérification incendie', {
			natures: ['calendrier'],
			debut: '2026-10-24T08:00:00Z',
			fin: null,
			echeance: { etat: 'a_venir', jours: 3, libelle: 'J-3', plusieurs_jours: false },
			nombre_suites: 12,
		}),
		carteDuFil(51, 'Porte du garage', { natures: ['activite'], nombre_suites: 0 }),
	],
	sante: {},
};

//  Le jour des données : passé le délai d'archivage, les cartes quitteraient la liste.
test.beforeEach(async ({ page }) => {
	await page.clock.setFixedTime(new Date('2026-10-21T12:00:00+02:00'));
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets') return DOSSIERS;
		if (chemin === '/api/flux') return FLUX;
	});
});

const gouttiere = (page: Page, titre: string): Locator =>
	page.locator('.carte-liste', { hasText: titre }).locator('.gouttiere');

/** La boîte de `interieur` tient dans celle de `cadre` (au pixel près). */
async function contenu(cadre: Locator, interieur: Locator): Promise<boolean> {
	const [c, i] = [await cadre.boundingBox(), await interieur.boundingBox()];
	if (!c || !i) return false;
	return i.x >= c.x - 1 && i.y >= c.y - 1 && i.x + i.width <= c.x + c.width + 1;
}

test('Dossiers : le nombre servi, accordé, et rien sans suite', async ({ page }) => {
	await page.goto('/tickets');
	await attendreHydratation(page);
	await expect(gouttiere(page, 'Fuite au plafond du parking').locator('.suites')).toHaveText(
		/4\s*suites/,
	);
	await expect(gouttiere(page, 'Ampoule du hall').locator('.suites')).toHaveText(/1\s*suite$/);
	await expect(gouttiere(page, 'Interphone muet').locator('.suites')).toHaveCount(0);

	const g = gouttiere(page, 'Fuite au plafond du parking');
	await expect.poll(() => contenu(g, g.locator('.suites'))).toBe(true);
	await attendreSansDefilementHorizontal(page);
});

test('Fil : sous le classement et sous l’échéance, dans la colonne', async ({ page }) => {
	await page.goto('/tableau-de-bord');
	await expect(page.locator('.flux-groupes .carte-liste')).toHaveCount(2);
	const g = gouttiere(page, 'Vérification incendie');
	await expect(g.locator('.suites')).toHaveText(/12\s*suites/);
	await expect(gouttiere(page, 'Porte du garage').locator('.suites')).toHaveCount(0);

	//  De haut en bas dans la colonne, de gauche à droite sur la ligne du téléphone :
	//  ce que c'est · quand ça se passe · combien de suites.
	const place = async (selecteur: string) => {
		const colonne = await g.boundingBox();
		const boite = await g.locator(selecteur).boundingBox();
		if (!colonne || !boite) return -1;
		return colonne.height > colonne.width ? boite.y : boite.x;
	};
	await expect
		.poll(async () => {
			const [nature, echeance, suites] = [
				await place('.g-nature'),
				await place('.echeance'),
				await place('.suites'),
			];
			return nature >= 0 && nature < echeance && echeance < suites;
		})
		.toBe(true);
	await expect.poll(() => contenu(g, g.locator('.suites'))).toBe(true);
	await attendreSansDefilementHorizontal(page);
});
