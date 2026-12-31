/*
 *  **Cinq écrans longs, pliés en bandeaux** (arbitrage n° 143) : l'annuaire du conseil, Admin ›
 *  Audit lots et Lots (`admin-lots.spec.ts`), la Fiche de la résidence et le carnet d'entretien.
 *
 *  Ce que chacun promet : plié à l'arrivée, un seul bandeau ouvert à la fois ; ce qui demande
 *  d'agir se lit SANS déplier ; ce qu'on tapait survit au repli ; et un lien vers un document
 *  ouvre la rubrique qui le porte — replié, il n'est pas rendu, et le lien ne mènerait à rien.
 */
import type { Page } from '@playwright/test';
import type { LienCompteLot } from '../src/lib/api';
import type { Carnet, EntreeCarnet } from '../src/lib/api/carnet';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { residence } from './residence-donnees';
import { bandeau, deplier } from './sections';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };
const deplies = (page: Page) => page.locator('#contenu .sr-entete[aria-expanded="true"]');

test.describe('Ma résidence › Fiche', () => {
	const RUBRIQUES = [
		[/Règles & Recommandations/, 'Couleur des volets'],
		[/Plans/, 'Plan de masse'],
		[/Règlement de copropriété/, 'Règlement de 1998'],
		[/Comptes-rendus d'AG/, 'PV AG 2025'],
		[/Diagnostics et Contrôles/, 'Amiante'],
	] as const;

	test('les cinq rubriques sont pliées, comptées, et une seule s’ouvre à la fois @mise-en-page', async ({
		page,
	}) => {
		await residence(page);
		//  L'identité, elle, reste ouverte.
		await expect(page.getByRole('heading', { name: /Résidence témoin/ })).toBeVisible();
		for (const [titre] of RUBRIQUES) await expect(bandeau(page, titre)).toHaveText(/1\s*▼/);
		await expect(deplies(page)).toHaveCount(0);
		for (const [titre, contenu] of RUBRIQUES) {
			await deplier(page, titre);
			await expect(page.getByText(contenu, { exact: true })).toBeVisible();
			await expect(deplies(page)).toHaveCount(1);
			await expect(bandeau(page, titre)).toBeInViewport();
		}
		await elargirLeTexte(page);
		await attendreSansDefilementHorizontal(page);
		for (const [titre] of RUBRIQUES.slice(0, -1)) {
			await deplier(page, titre);
			await attendreSansDefilementHorizontal(page);
		}
	});

	test('le lien vers un document ouvre sa rubrique, puis celui d’un rapport la sienne', async ({
		page,
	}) => {
		await residence(page, { adresse: '/residence#doc-3' });
		await expect(bandeau(page, /Comptes-rendus d'AG/)).toHaveAttribute('aria-expanded', 'true');
		await expect(page.locator('#doc-3')).toBeInViewport();
		//  Sans quitter l'écran : seule l'adresse change.
		await page.evaluate(() => (location.hash = '#diag-71'));
		await expect(bandeau(page, /Diagnostics et Contrôles/)).toHaveAttribute(
			'aria-expanded',
			'true',
		);
		await expect(page.locator('#diag-71')).toBeInViewport();
		await expect(deplies(page)).toHaveCount(1);
	});

	test('un dépôt commencé survit au repli', async ({ page }) => {
		await residence(page);
		const plans = await deplier(page, /Plans/);
		await plans.getByRole('button', { name: /Ajouter/ }).click();
		const titre = page
			.getByRole('group', { name: 'Ajouter un plan' })
			.getByRole('textbox', { name: /^Titre/ });
		await titre.fill('Plan des caves');
		await deplier(page, /Diagnostics et Contrôles/);
		await expect(titre).toBeHidden();
		await deplier(page, /Plans/);
		await expect(titre).toHaveValue('Plan des caves');
	});

	test('une rubrique qui n’a pas pu se lire le dit pliée, jamais « 0 »', async ({ page }) => {
		await simulerApi(page, (chemin) =>
			chemin === '/api/copropriete' ? { id: 1, nom: 'Résidence témoin' } : undefined,
		);
		await page.route('**/api/diagnostics/types', (route) =>
			route.fulfill({ status: 500, json: { detail: 'Panne' } }),
		);
		await page.goto('/residence');
		await attendreHydratation(page);
		await expect(bandeau(page, /Diagnostics et Contrôles/)).toContainText('Chargement impossible');
		await expect(bandeau(page, /Diagnostics et Contrôles/)).not.toContainText('0');
		//  Cas zéro : une rubrique lue et vide dit bien 0.
		await expect(bandeau(page, /Plans/)).toHaveText(/0\s*▼/);
	});
});

test.describe('Ma résidence › Carnet d’entretien', () => {
	const entree = (libelle: string, champs: Partial<EntreeCarnet> = {}): EntreeCarnet => ({
		date: '2026-03-01',
		libelle,
		origine: 'intervention',
		detail: '',
		categorie: null,
		categorie_libelle: '',
		equipement: 'ascenseur',
		perimetre: [],
		perimetre_libelle: 'Bât. 1',
		lien: `/interventions/${libelle.length}`,
		alerte: null,
		extrait: '',
		...champs,
	});
	const ASCENSEUR = [
		entree('Contrat à venir', { date: '2027-02-01', origine: 'contrat', a_venir: true }),
		entree('Révision des câbles', { alerte: 'visite attendue depuis 40 jours' }),
	];
	const SANS = [entree('Peinture du hall', { equipement: null, date: '2023-06-12' })];

	const carnet = (groupes: Carnet['groupes']): Carnet => ({
		total: groupes.flatMap((g) => g.entrees).length,
		entrees: groupes.flatMap((g) => g.entrees),
		groupes,
		annees: ['2026', '2023'],
	});
	const G_ASCENSEUR = {
		equipement: 'ascenseur',
		equipement_libelle: 'Ascenseur',
		entrees: ASCENSEUR,
	};
	const G_SANS = {
		equipement: null,
		equipement_libelle: 'Sans équipement rattaché',
		entrees: SANS,
	};

	async function ouvrir(page: Page) {
		await simulerApi(page);
		await page.route(
			(url) => url.pathname === '/api/carnet-entretien',
			(route) => {
				const annee = new URL(route.request().url()).searchParams.get('annee');
				return route.fulfill({
					json: carnet(annee === '2023' ? [G_SANS] : [G_ASCENSEUR, G_SANS]),
				});
			},
		);
		await page.goto('/residence/carnet');
		await attendreHydratation(page);
	}

	test('plié, un équipement dit sa dernière date et ses visites en retard @mise-en-page', async ({
		page,
	}) => {
		await ouvrir(page);
		const ascenseur = bandeau(page, /^Ascenseur/);
		//  La date du dernier fait PASSÉ : le contrat à venir ne la prend pas.
		await expect(ascenseur).toContainText('Le plus récent : 1 mars 2026');
		await expect(ascenseur).toContainText('1 visite attendue');
		await expect(bandeau(page, /^Sans équipement/)).toContainText('Le plus récent : 12 juin 2023');
		await expect(bandeau(page, /^Sans équipement/)).not.toContainText('visite');
		await expect(page.locator('.carte-liste')).toHaveCount(0);
		await elargirLeTexte(page);
		await attendreSansDefilementHorizontal(page);
		for (const titre of [/^Ascenseur/, /^Sans équipement/]) {
			await deplier(page, titre);
			await attendreSansDefilementHorizontal(page);
		}
	});

	test('un équipement à la fois, « sans équipement » compris ; seul, il s’ouvre sans clic', async ({
		page,
	}) => {
		await ouvrir(page);
		await deplier(page, /^Ascenseur/);
		await expect(page.locator('.carte-liste')).toHaveCount(2);
		await deplier(page, /^Sans équipement/);
		await expect(page.locator('.carte-liste')).toHaveCount(1);
		await bandeau(page, /^Sans équipement/).click();
		await expect(page.locator('.carte-liste')).toHaveCount(0);
		//  Replié à la main, puis une autre année : le seul équipement restant s'ouvre.
		await page.getByRole('group', { name: 'Année' }).getByRole('button', { name: /2023/ }).click();
		await expect(bandeau(page, /^Sans équipement/)).toHaveAttribute('aria-expanded', 'true');
		await expect(page.getByText('Peinture du hall')).toBeVisible();
	});
});

test.describe('Admin › Audit lots', () => {
	const lien = (
		id: number,
		user_id: number,
		user_nom: string,
		lot_nom: string,
		batiment: string,
	): LienCompteLot => ({
		user_lot_id: id,
		user_id,
		user_nom,
		user_statut: 'copropriétaire_résident',
		lot_id: id,
		lot_numero: String(900 + id),
		lot_nom,
		lot_type: 'appartement',
		lot_libelle_type: 'Appartement',
		batiment,
		type_lien: 'propriétaire',
	});
	const LIENS = [
		lien(1, 11, 'DUPONT Jean', 'Appartement 12 (lot 901)', 'Bât. 1'),
		lien(2, 11, 'DUPONT Jean', 'Parking 5 (lot 902)', '—'),
		lien(3, 12, 'DURAND Anne', 'Appartement 34 (lot 903)', 'Bât. 2'),
	];
	const bail = (bail_id: number, categorie: 'compte_probable' | 'sans_compte') => ({
		bail_id,
		lot: 'Appartement 34 (lot 903)',
		batiment: 'Bât. 2',
		locataire_nom: `MARTIN ${bail_id}`,
		locataire_email: null,
		date_entree: null,
		categorie,
		candidats: [],
	});
	const compte = (page: Page, nom: RegExp) => page.getByRole('button', { name: nom });

	async function ouvrir(page: Page) {
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/auth/me') return ADMIN;
			if (chemin === '/api/admin/audit/user-lots') return LIENS;
			if (chemin === '/api/admin/audit/baux-sans-locataire')
				return [bail(1, 'compte_probable'), bail(2, 'sans_compte'), bail(3, 'sans_compte')];
			if (chemin === '/api/admin/audit/reclassement-tickets')
				return { total_tickets: 4, propositions: [], par_categorie: {} };
		});
		await page.goto('/admin?onglet=audit_lots');
		await attendreHydratation(page);
	}

	test('les lots se lisent à côté du nom ; un seul bandeau ouvert, relevés compris @mise-en-page', async ({
		page,
	}) => {
		await ouvrir(page);
		await expect(compte(page, /^DUPONT Jean/)).toContainText(
			/Appartement 12 \(lot 901\) ·\s*Bât\. 1, Parking 5 \(lot 902\)/,
		);
		//  Le relevé ne compte que ce qu'il y a à rattraper, pas la situation ordinaire.
		await expect(bandeau(page, /^Baux sans compte/)).toContainText('1 rattachement manquant');
		await expect(bandeau(page, /^Catégories de dossiers/)).toHaveText(/0\s*▼/);
		await expect(page.locator('#contenu table')).toHaveCount(0);

		await compte(page, /^DUPONT Jean/).click();
		await expect(page.getByRole('button', { name: 'Supprimer les 2 associations' })).toBeVisible();
		await deplier(page, /^Baux sans compte/);
		await expect(page.getByRole('cell', { name: 'MARTIN 1' })).toBeVisible();
		await expect(deplies(page)).toHaveCount(1);
		await compte(page, /^DURAND Anne/).click();
		await expect(deplies(page)).toHaveCount(1);
		await expect(page.getByRole('button', { name: 'Supprimer les 1 associations' })).toBeVisible();
		await elargirLeTexte(page);
		await attendreSansDefilementHorizontal(page);
		await deplier(page, /^Baux sans compte/);
		await attendreSansDefilementHorizontal(page);
	});

	test('le seul compte trouvé s’ouvre sans clic', async ({ page }) => {
		await ouvrir(page);
		await page.locator('#audit-lots-recherche').fill('durand');
		await expect(compte(page, /^DURAND Anne/)).toHaveAttribute('aria-expanded', 'true');
		await compte(page, /^DURAND Anne/).click();
		await expect(deplies(page)).toHaveCount(0);
		await page.locator('#audit-lots-recherche').fill('parking');
		await expect(compte(page, /^DUPONT Jean/)).toHaveAttribute('aria-expanded', 'true');
	});
});

test.describe('Espace CS › Annuaire', () => {
	const FRANCAIS = {
		accueil: 'Bienvenue.',
		consignes: [{ titre: 'Vélos', contenu: 'Au sous-sol.' }],
		rendu: { accueil: 'Bienvenue.', consignes: ['Au sous-sol.'] },
		personnalisees: true,
	};
	const ANGLAIS = {
		...FRANCAIS,
		etat: 'proposee',
		perimee: false,
		servie: false,
		francais: FRANCAIS,
	};
	const FR = /^Consignes de la fiche arrivant(?! *,)/;
	const EN = /^Consignes de la fiche arrivant, en anglais/;

	test('les consignes sont pliées, la version à relire le dit, et une saisie survit', async ({
		page,
	}) => {
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/admin/consignes-arrivant') return FRANCAIS;
			if (chemin === '/api/admin/consignes-arrivant/anglais') return ANGLAIS;
		});
		await page.goto('/espace-cs/annuaire');
		await attendreHydratation(page);
		await expect(
			page.getByRole('heading', { name: 'Conseil Syndical', exact: true }),
		).toBeVisible();
		await expect(bandeau(page, EN)).toContainText('À relire');
		await expect(deplies(page)).toHaveCount(0);

		const francais = await deplier(page, FR);
		await francais.getByRole('button', { name: 'Modifier les consignes' }).click();
		const accueil = francais.getByRole('textbox', { name: /Phrase d’accueil/ });
		await accueil.fill('Bienvenue chez vous.');
		await deplier(page, EN);
		await expect(deplies(page)).toHaveCount(1);
		await expect(accueil).toBeHidden();
		await deplier(page, FR);
		await expect(accueil).toHaveValue('Bienvenue chez vous.');
	});
});
