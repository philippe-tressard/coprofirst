/*
 *  **Le stock des badges et des télécommandes** — Espace CS › Badges & télécommandes (#4370).
 *
 *  - avant le premier compte, l'écran dit « À initialiser », jamais 0 ;
 *  - l'initialisation envoie une case par bâtiment, et dit ce qu'elle laisse de côté ;
 *  - une ligne du stock montre SES badges dans la liste de tous les badges, où ils se
 *    corrigent (crayon) et se retirent (corbeille, administrateur seul) comme les autres ;
 *  - le courriel au syndic ne part qu'après relecture.
 *
 *  Codes, bâtiments et personnes fictifs.
 */
import type { Page, Request } from '@playwright/test';
import type { AccesAdmin, StockBadges } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { courriel, ligneStock } from './demandes-acces';
import { enregistrerUneFois } from './parc-acces';

const TC = { type: 'telecommande', batiment_id: null };

const A_INITIALISER: StockBadges = {
	lignes: [
		ligneStock('Télécommandes', { ...TC, nombre: 1 }),
		ligneStock('Vigik, bât. 1', { batiment_id: 1, nombre: 0, compte: false }),
		ligneStock('Vigik, bât. 2', { nombre: 0, compte: false }),
	],
	total_vigik: 0,
	a_initialiser: true,
	dernier_envoi_le: null,
};
const COMPTE: StockBadges = {
	lignes: [
		ligneStock('Télécommandes', { ...TC, nombre: 1, bas: true, en_attente: 1 }),
		ligneStock('Vigik, bât. 1', { batiment_id: 1 }),
		ligneStock('Vigik, bât. 2', { nombre: 0, bas: true }),
	],
	total_vigik: 5,
	a_initialiser: false,
	dernier_envoi_le: null,
};

const BADGE: AccesAdmin = {
	id: 8,
	code: '417D5920',
	statut: 'actif',
	chez_locataire: false,
	bail_id: null,
	lot_id: null,
	perimetre_cible: [],
	perimetre_libelle: '',
	lot_libelle: '',
	cree_le: '2026-11-02T08:00:00',
	personne_exterieure: null,
	peut_confier: false,
	note_occupant: null,
	modifie_le: null,
	porteur_nom: 'En stock',
	porteur_id: null,
	porteur_rang: 0,
	porteur_cle: 'stock',
	porteur_sans_compte: false,
	locataire_nom: null,
	prestataire_id: null,
	modifie_par_nom: null,
	exception_cs: false,
	commentaire: null,
};
const TELECOMMANDES = [
	BADGE,
	{
		...BADGE,
		id: 9,
		code: '417D5001',
		lot_id: 31,
		porteur_id: 12,
		porteur_nom: 'Paul MARTIN',
		porteur_cle: 'compte:12',
	},
];

async function ouvrir(
	page: Page,
	stock: StockBadges,
	reponses: (chemin: string) => unknown = () => undefined,
) {
	const ecritures: Request[] = [];
	page.on('request', (r) => {
		if (r.url().includes('/api/acces/') && r.method() !== 'GET') ecritures.push(r);
	});
	await simulerApi(page, (chemin) => {
		const reponse = reponses(chemin);
		if (reponse !== undefined) return reponse;
		if (chemin === '/api/acces/stock') return stock;
		if (chemin === '/api/acces/admin/telecommandes') return TELECOMMANDES;
		return undefined;
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
	const bloc = page.locator('section.card', {
		has: page.getByRole('heading', { name: 'Stock', exact: true }),
	});
	await expect(bloc.locator('.ligne-cliquable')).toHaveCount(3);
	return { bloc, ecritures };
}

test('avant le premier compte : « À initialiser », jamais 0 ni une alerte', async ({ page }) => {
	const { bloc } = await ouvrir(page, A_INITIALISER);
	const vigik = bloc.getByRole('button', { name: /Vigik, bât\. 2/ });
	await expect(vigik).toContainText('À initialiser');
	await expect(vigik.locator('strong')).toHaveCount(0);
	await expect(bloc).not.toContainText('C’est le moment de commander');
});

test('initialiser : une case par bâtiment, les codes écartés se disent @mise-en-page', async ({
	page,
}) => {
	const VERDICT = {
		entrees: [
			{
				type: 'vigik',
				batiment_id: 2,
				nouveaux: ['V-2101'],
				ecartes: [{ code: 'V-1001', motif: 'attribue', precision: 'Paul MARTIN' }],
			},
		],
		stock: null,
	};
	let enregistre = false;
	const { bloc, ecritures } = await ouvrir(page, A_INITIALISER);
	await page.route(
		(u) => u.pathname === '/api/acces/stock',
		(route) => {
			if (route.request().method() !== 'POST') return route.fallback();
			enregistre = !route.request().postDataJSON().verifier;
			return route.fulfill({ json: { ...VERDICT, stock: enregistre ? COMPTE : null } });
		},
	);
	await bloc.getByRole('button', { name: 'Initialiser le stock' }).click();
	await bloc.getByLabel('Vigik, bât. 2').fill('V-2101\nV-1001');
	await expect(bloc).toContainText('V-1001 est déjà au nom de Paul MARTIN');
	expect(enregistre).toBe(false);
	await attendreSansDefilementHorizontal(page);

	await bloc.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => enregistre).toBe(true);
	//  Le bâtiment laissé vide part aussi : il est compté, à zéro.
	expect(ecritures.at(-1)!.postDataJSON()).toEqual({
		verifier: false,
		entrees: [
			{ type: 'vigik', batiment_id: 1, codes: '' },
			{ type: 'vigik', batiment_id: 2, codes: 'V-2101\nV-1001' },
		],
	});
	await expect(bloc.getByRole('button', { name: '+ Ajouter au stock' })).toBeVisible();
	await expect(bloc).toContainText('C’est le moment de commander');
	await expect(bloc).toContainText('Vigik, bât. 2 : 0 restant');
});

test('une ligne du stock montre ses badges : le crayon y corrige, sans leur inventer de lot', async ({
	page,
}) => {
	const { bloc, ecritures } = await ouvrir(page, COMPTE);
	//  Le parc arrive plié par porteur : la ligne du stock le montre déplié.
	await page.getByRole('button', { name: /^Paul MARTIN/ }).click();
	await expect(page.getByRole('row', { name: /417D5001/ })).toBeVisible();
	await bloc.getByRole('button', { name: /^Télécommandes/ }).click();
	await expect(page.getByRole('row', { name: /417D5001/ })).toHaveCount(0);
	const rangee = page.getByRole('row', { name: /417D5920/ });
	await expect(rangee).toContainText('En stock');
	//  La corbeille reste à l'administrateur.
	await expect(rangee.getByRole('button', { name: 'Supprimer définitivement' })).toHaveCount(0);

	await rangee.getByRole('button', { name: 'Corriger cet accès' }).click();
	await expect(
		page.getByRole('button', { name: 'Personne : il est en stock', exact: true }),
	).toHaveClass(/active/);
	await page.locator('#acces-code').fill('417D5929');
	const parti = (await enregistrerUneFois(page, ecritures)) as Record<string, unknown>;
	expect(new URL(ecritures[0].url()).pathname).toBe('/api/acces/admin/telecommande/8');
	expect(parti).toMatchObject({ code: '417D5929' });
	expect([parti.lot_id, parti.porteur_id, parti.prestataire_id].filter((v) => v)).toEqual([]);
});

test('l’administrateur retire un badge en stock, après confirmation', async ({ page }) => {
	const { ecritures } = await ouvrir(page, COMPTE, (chemin) =>
		chemin === '/api/auth/me' ? { ...MEMBRE_CS, role: 'admin', roles: ['admin'] } : undefined,
	);
	await page.getByRole('button', { name: /^En stock\s*1/ }).click();
	await page
		.getByRole('row', { name: /417D5920/ })
		.getByRole('button', { name: 'Supprimer définitivement' })
		.click();
	expect(ecritures).toEqual([]);
	await page.getByRole('dialog').getByRole('button', { name: 'Supprimer' }).click();
	await expect.poll(() => ecritures.map((r) => r.method())).toEqual(['DELETE']);
	expect(new URL(ecritures[0].url()).pathname).toBe('/api/acces/admin/telecommande/8');
});

test('le stock part au syndic après relecture seulement', async ({ page }) => {
	const { bloc, ecritures } = await ouvrir(page, COMPTE, (chemin) => {
		if (chemin === '/api/acces/stock/apercu')
			return courriel('Stock de badges et télécommandes', ['syndic@exemple.test']);
		if (chemin === '/api/acces/stock/envoi')
			return { ...COMPTE, dernier_envoi_le: '2026-12-30T09:00:00' };
	});
	await bloc.getByRole('button', { name: 'Envoyer le stock au syndic' }).click();
	const fenetre = page.getByRole('dialog');
	await expect(fenetre).toContainText('syndic@exemple.test');
	expect(ecritures).toEqual([]);
	await fenetre.getByRole('button', { name: 'Confirmer et envoyer' }).click();
	await expect(bloc).toContainText('Envoyé au syndic le 30 déc. 2026');
	expect(ecritures.map((r) => new URL(r.url()).pathname)).toEqual(['/api/acces/stock/envoi']);
});
