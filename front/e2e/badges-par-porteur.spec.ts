/*
 *  **Le parc « Badges & TC » se plie par porteur** (arbitrage n° 139) — Espace CS.
 *
 *  Une ligne par porteur, repliée à l'arrivée ; dépliée, elle montre d'un coup ses badges ET
 *  ses télécommandes. Un seul porteur ouvert à la fois, sauf celui dont on corrige un badge ;
 *  seul à répondre, il s'ouvre sans clic. Trié par une autre colonne, le parc se lit en entier.
 *
 *  Codes, lots et porteurs fictifs.
 */
import type { Page } from '@playwright/test';
import type { AccesAdmin } from '../src/lib/api/acces';
import {
	attendreSansDefilementHorizontal,
	deplierEnBasSansDefiler,
	elargirLeTexte,
} from './defilement';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const acces = (id: number, code: string, champs: Partial<AccesAdmin>): AccesAdmin => ({
	id,
	code,
	statut: 'actif',
	chez_locataire: false,
	locataire_nom: null,
	bail_id: null,
	lot_id: 31,
	perimetre_cible: ['bat:3'],
	perimetre_libelle: 'Bâtiment 3',
	lot_libelle: 'Appartement 931',
	cree_le: '2026-11-02T08:00:00',
	personne_exterieure: null,
	peut_confier: false,
	porteur_nom: 'Alice MARTIN',
	porteur_id: 12,
	porteur_rang: 1,
	porteur_cle: 'compte:12',
	porteur_sans_compte: false,
	prestataire_id: null,
	modifie_le: null,
	modifie_par_nom: null,
	exception_cs: false,
	commentaire: null,
	note_occupant: null,
	...champs,
});
const ZOE = {
	porteur_nom: 'Zoé DURAND',
	porteur_id: 13,
	porteur_rang: 0,
	porteur_cle: 'compte:13',
};
const STOCK = {
	porteur_nom: 'En stock',
	porteur_id: null,
	lot_id: null,
	porteur_rang: 2,
	porteur_cle: 'stock',
};
const VIGIKS = [
	acces(1, 'V-0001', {}),
	acces(2, 'V-0002', ZOE),
	acces(3, 'V-0003', {}),
	acces(4, 'V-0004', STOCK),
];
//  Le même identifiant qu'un Vigik : c'est le type et l'identifiant qui font la ligne.
const TELECOMMANDES = [acces(1, 'T-0001', {})];

async function ouvrir(page: Page, repondre?: (chemin: string) => unknown, porteurs = 3) {
	await simulerApi(page, (chemin) => {
		const reponse = repondre?.(chemin);
		if (reponse !== undefined) return reponse;
		if (chemin === '/api/acces/admin/vigiks') return VIGIKS;
		if (chemin === '/api/acces/admin/telecommandes') return TELECOMMANDES;
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	await expect(page.locator('tr.bc-porteur')).toHaveCount(porteurs);
}

const porteur = (page: Page, nom: string) =>
	page.locator('tr.bc-porteur').getByRole('button', { name: nom });
const codes = (page: Page) => page.locator('td.bc-code');

test('replié à l’arrivée ; un porteur montre d’un coup badges et télécommandes', async ({
	page,
}) => {
	await ouvrir(page);
	//  Par NOM de famille : Zoé DURAND avant Alice MARTIN, le stock à la fin.
	await expect(page.locator('tr.bc-porteur')).toContainText([
		/Zoé DURAND\s*1/,
		/Alice MARTIN\s*3/,
		/En stock\s*1/,
	]);
	await expect(codes(page)).toHaveCount(0);

	await porteur(page, 'Alice MARTIN').click();
	await expect(porteur(page, 'Alice MARTIN')).toHaveAttribute('aria-expanded', 'true');
	await expect(codes(page)).toHaveText(['V-0001', 'V-0003', 'T-0001']);

	//  Un seul à la fois, et le second clic replie.
	await porteur(page, 'Zoé DURAND').click();
	await expect(codes(page)).toHaveText(['V-0002']);
	await expect(porteur(page, 'Alice MARTIN')).toHaveAttribute('aria-expanded', 'false');
	await porteur(page, 'Zoé DURAND').click();
	await expect(codes(page)).toHaveCount(0);
});

test('deux porteurs au même nom affiché ont chacun leur ligne', async ({ page }) => {
	const homonyme = { porteur_id: 15, porteur_cle: 'compte:15', lot_libelle: 'Appartement 940' };
	const demandes: string[] = [];
	await ouvrir(
		page,
		(chemin) => {
			if (chemin === '/api/acces/admin/vigik/6') {
				demandes.push(chemin);
				return acces(6, 'V-0006', homonyme);
			}
			if (chemin === '/api/acces/admin/vigiks') return [...VIGIKS, acces(6, 'V-0006', homonyme)];
		},
		4,
	);
	//  Même nom, même rang : l'un n'emporte ni les badges ni l'ouverture de l'autre.
	const [alice, autre] = [0, 1].map((i) => porteur(page, 'Alice MARTIN').nth(i));
	await expect(alice).toContainText(/Alice MARTIN\s*3/);
	await expect(autre).toContainText(/Alice MARTIN\s*1/);
	await autre.click();
	await expect(codes(page)).toHaveText(['V-0006']);
	await expect(alice).toHaveAttribute('aria-expanded', 'false');
	await alice.click();
	await expect(codes(page)).toHaveText(['V-0001', 'V-0003', 'T-0001']);
	await expect(autre).toHaveAttribute('aria-expanded', 'false');

	//  Le badge enregistré se retrouve chez LE SIEN, pas chez son homonyme.
	await autre.click();
	await page.getByRole('button', { name: 'Corriger cet accès' }).click();
	await page.locator('#acces-code').fill('V-0006');
	await alice.click();
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect(codes(page)).toHaveText(['V-0006']);
	expect(demandes).toHaveLength(1);
});

test('une recherche qui n’en laisse qu’un l’ouvre sans clic', async ({ page }) => {
	await ouvrir(page);
	await page.locator('#bc-recherche').fill('T-0001');
	await expect(codes(page)).toHaveText(['T-0001']);
	//  Replié à la main, il se rouvre à la recherche suivante.
	await porteur(page, 'Alice MARTIN').click();
	await expect(codes(page)).toHaveCount(0);
	await page.locator('#bc-recherche').fill('V-0003');
	await expect(codes(page)).toHaveText(['V-0003']);
});

test('trié par une autre colonne, le parc se lit en entier ; par porteur, il se replie', async ({
	page,
}) => {
	await ouvrir(page);
	const trier = (nom: string) =>
		page.getByRole('columnheader', { name: nom }).getByRole('button').click();
	await trier('Code');
	await expect(page.locator('tr.bc-porteur')).toHaveCount(0);
	await expect(codes(page)).toHaveText(['T-0001', 'V-0001', 'V-0002', 'V-0003', 'V-0004']);
	await trier('Porteur');
	await expect(page.locator('tr.bc-porteur')).toHaveCount(3);
	await expect(codes(page)).toHaveCount(0);
});

test('une correction garde son porteur ouvert, et le badge se retrouve chez le nouveau', async ({
	page,
}) => {
	let corrige = false;
	await ouvrir(page, (chemin) => {
		const chezZoe = acces(3, 'V-0003', ZOE);
		if (chemin === '/api/acces/admin/vigik/3') {
			corrige = true;
			return chezZoe;
		}
		if (chemin === '/api/acces/admin/vigiks' && corrige)
			return VIGIKS.map((v) => (v.id === 3 ? chezZoe : v));
	});
	await porteur(page, 'Alice MARTIN').click();
	await page
		.getByRole('row', { name: /V-0003/ })
		.getByRole('button', { name: 'Corriger cet accès' })
		.click();
	await page.locator('#acces-code').fill('V-0003');

	//  Lire un autre porteur n'emporte pas la saisie.
	await porteur(page, 'En stock').click();
	await expect(codes(page)).toHaveText(['V-0001', 'V-0003', 'T-0001', 'V-0004']);
	await expect(page.locator('#acces-code')).toHaveValue('V-0003');

	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect(porteur(page, 'Zoé DURAND')).toHaveAttribute('aria-expanded', 'true');
	await expect(codes(page)).toHaveText(['V-0002', 'V-0003']);
});

test('ouvrir un porteur ne fait défiler que si un autre s’est replié @mise-en-page', async ({
	page,
}) => {
	const parc = Array.from({ length: 30 }, (_, i) =>
		acces(i + 100, `V-${i + 100}`, {
			porteur_nom: `Logement ${i + 100}`,
			porteur_id: i + 100,
			porteur_cle: `compte:${i + 100}`,
		}),
	);
	const long = Array.from({ length: 40 }, (_, i) => acces(i + 200, `V-${i + 200}`, {}));
	await ouvrir(
		page,
		(chemin) => (chemin === '/api/acces/admin/vigiks' ? [...long, ...parc] : undefined),
		31,
	);
	await deplierEnBasSansDefiler(porteur(page, 'Logement 115'), () =>
		expect(codes(page)).toHaveText(['V-115']),
	);

	//  Un long porteur se replie au-dessus : celui qu'on touche reste sous les yeux.
	await porteur(page, 'Alice MARTIN').click();
	await expect(codes(page)).toHaveCount(41);
	await porteur(page, 'Logement 120').click();
	await expect(codes(page)).toHaveText(['V-120']);
	await expect(porteur(page, 'Logement 120')).toBeInViewport({ ratio: 1 });
});

test('la ligne d’un porteur tient dans l’écran, et se touche @mise-en-page', async ({
	page,
}, info) => {
	await ouvrir(page, (chemin) =>
		chemin === '/api/acces/admin/vigiks'
			? [
					...VIGIKS,
					acces(5, 'V-0005', {
						porteur_nom: 'Jean-Baptiste MARTIN-LEROY, Camille MARTIN-LEROY, Paul MARTIN-LEROY',
						porteur_id: 14,
						porteur_rang: 0,
						porteur_cle: 'compte:14',
					}),
				].filter((v) => v.id !== 2)
			: undefined,
	);
	await elargirLeTexte(page);
	await porteur(page, 'Alice MARTIN').click();
	await expect(codes(page)).toHaveCount(3);
	await attendreSansDefilementHorizontal(page);
	const cible = info.project.use.isMobile ? 44 : 0;
	await expect
		.poll(() =>
			page.locator('.bc-plier').evaluateAll(
				(boutons, haut) =>
					boutons.map((b) => {
						const cadre = b.closest('.table-wrap')!.getBoundingClientRect();
						const boite = b.getBoundingClientRect();
						return {
							dansLeCadre: boite.left >= cadre.left - 1 && boite.right <= cadre.right + 1,
							touchable: boite.height >= haut,
						};
					}),
				cible,
			),
		)
		.toEqual(Array(3).fill({ dansLeCadre: true, touchable: true }));
});
