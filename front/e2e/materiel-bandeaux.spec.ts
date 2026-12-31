/*
 *  **Espace CS › Matériel & clés : un bandeau par type, et le stock d'un consommable** (#4415).
 *
 *  Ce que l'écran promet : plusieurs types à l'arrivée, tout est plié ; un seul bandeau s'ouvre
 *  à la fois, les Archives comprises ; un type seul, ou une étiquette scannée, s'ouvre sans
 *  clic ; ce qu'on tapait survit au repli. Un consommable se prend en un appui et se
 *  réapprovisionne de ce qu'on AJOUTE ; il ne se confie pas ; corriger sa note ne renvoie pas
 *  un stock périmé. Les règles du stock sont au serveur :
 *  `api/tests/test_materiel_stock.py`.
 */
import type { Page } from '@playwright/test';
import type { ObjetCommun } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, test } from './aides';
import { simulerAnglais } from './anglais';
import {
	attendreSansDefilementHorizontal,
	deplierEnBasSansDefiler,
	elargirLeTexte,
} from './defilement';
import { ECRAN, fiche, objet, ouvrir } from './materiel-donnees';
import { releverEnvois } from './releves';

const CLE = objet(1);
const TONDEUSE = objet(2, { nature: 'materiel', repere: 'M-01', libelle: 'Tondeuse' });
const stock = (quantite: number, ajouts: Partial<ObjetCommun> = {}) =>
	objet(3, {
		nature: 'consommable',
		repere: 'S-01',
		libelle: 'Ampoule E27',
		quantite,
		disponibles: quantite,
		etat: quantite ? 'disponible' : 'epuise',
		...ajouts,
	});
const VIEILLE = objet(4, { libelle: 'Ancien portail', archivee: true });
const TOUT = [CLE, TONDEUSE, stock(4), VIEILLE];

const bandeau = (page: Page, nom: RegExp) => page.getByRole('button', { name: nom });
const CLES = /^🔑 Clés \d/u;
const MATERIEL = /^🧰 Matériel \d/u;
const CONSOMMABLES = /^💡 Consommables \d/u;
const ARCHIVES = /Archives/;

/** Les fiches qu'on voit, dans l'ordre. */
const visibles = (page: Page) =>
	page
		.locator('[id^="objet-"]:visible')
		.evaluateAll((fiches) => fiches.map((f) => Number(f.id.replace('objet-', ''))));

test('plusieurs types : tout est plié, puis un seul bandeau ouvert, Archives comprises', async ({
	page,
}) => {
	await ouvrir(page, TOUT);
	for (const nom of [CLES, MATERIEL, CONSOMMABLES, ARCHIVES])
		await expect(bandeau(page, nom)).toHaveAttribute('aria-expanded', 'false');
	await expect.poll(() => visibles(page)).toEqual([]);

	for (const [nom, id] of [
		[CLES, 1],
		[CONSOMMABLES, 3],
		[ARCHIVES, 4],
		[MATERIEL, 2],
	] as const) {
		await bandeau(page, nom).click();
		await expect(bandeau(page, nom)).toHaveAttribute('aria-expanded', 'true');
		await expect.poll(() => visibles(page)).toEqual([id]);
	}
	await bandeau(page, MATERIEL).click();
	await expect.poll(() => visibles(page)).toEqual([]);
});

test('ouvrir un bandeau sous une longue liste laisse son titre à l’écran @mise-en-page', async ({
	page,
}) => {
	const cles = Array.from({ length: 12 }, (_, i) => objet(i + 10, { repere: `C-${i + 10}` }));
	await ouvrir(page, [...cles, TONDEUSE, stock(4)]);
	await bandeau(page, CLES).click();
	await expect.poll(() => visibles(page)).toHaveLength(12);
	await bandeau(page, CONSOMMABLES).click();
	await expect.poll(() => visibles(page)).toEqual([3]);
	await expect(bandeau(page, CONSOMMABLES)).toBeInViewport({ ratio: 1 });
	await expect(fiche(page, 3)).toBeInViewport();
});

test('un bandeau seul s’ouvre sans faire défiler la page @mise-en-page', async ({ page }) => {
	const cles = Array.from({ length: 12 }, (_, i) => objet(i + 10, { repere: `C-${i + 10}` }));
	await ouvrir(page, cles);
	//  Au clic, sans ancre : une étiquette scannée ferait encore défiler la page pendant la mesure.
	await fiche(page, 10).getByRole('button', { name: /^C-10/ }).click();
	await deplierEnBasSansDefiler(bandeau(page, /^Qui l’a eu/), () =>
		expect(page.getByText('Personne ne l’a encore rendu')).toBeAttached(),
	);
});

test('« Épuisé » isole les stocks à racheter', async ({ page }) => {
	await ouvrir(page, [...TOUT.filter((o) => o.id !== 3), stock(0), { ...stock(4), id: 5 }]);
	const suivi = page.getByRole('group', { name: 'Suivi' });
	await suivi.getByRole('button', { name: /^Épuisé/ }).click();
	await expect.poll(() => visibles(page)).toEqual([3]);
	await suivi.getByRole('button', { name: /^En panne ou introuvable/ }).click();
	await expect.poll(() => visibles(page)).toEqual([]);
});

test('l’étiquette scannée ouvre son bandeau et sa fiche', async ({ page }) => {
	await ouvrir(page, TOUT, { ancre: '#objet-3' });
	await expect(bandeau(page, CONSOMMABLES)).toHaveAttribute('aria-expanded', 'true');
	await expect(fiche(page, 3).locator('.carte-corps')).toBeVisible();
	await expect.poll(() => visibles(page)).toEqual([3]);

	//  Une seconde étiquette, sans quitter l'onglet : elle prend la place de la première.
	await page.evaluate(() => (location.hash = '#objet-2'));
	await expect(fiche(page, 2).locator('.carte-corps')).toBeVisible();
	await expect.poll(() => visibles(page)).toEqual([2]);
});

test('un type seul s’ouvre sans clic ; replié, un autre filtre le rouvre', async ({ page }) => {
	await ouvrir(page, TOUT);
	const type = page.getByRole('group', { name: 'Type' });
	await type.getByRole('button', { name: /Consommables/ }).click();
	await expect.poll(() => visibles(page)).toEqual([3]);
	await bandeau(page, CONSOMMABLES).last().click();
	await expect.poll(() => visibles(page)).toEqual([]);
	await type.getByRole('button', { name: /Matériel/ }).click();
	await expect.poll(() => visibles(page)).toEqual([2]);
});

test('une correction commencée survit au repli de son bandeau', async ({ page }) => {
	await ouvrir(page, TOUT, { ancre: '#objet-1' });
	await fiche(page, 1).getByRole('button', { name: 'Corriger la fiche' }).click();
	await fiche(page, 1).getByLabel(/^Nom/).fill('Local vélos');
	await bandeau(page, MATERIEL).click();
	await expect.poll(() => visibles(page)).toEqual([2]);
	await bandeau(page, CLES).click();
	await expect(fiche(page, 1).getByLabel(/^Nom/)).toHaveValue('Local vélos');
});

test('« J’en prends » retire un, jusqu’à « Épuisé » ; rien ne se confie', async ({ page }) => {
	await ouvrir(page, [stock(1)], { reponses: { '/api/materiel/3/consommer': stock(0) } });
	const envois = releverEnvois(page, '/api/materiel');
	await expect(fiche(page, 3)).toContainText('1 en stock');
	await fiche(page, 3).getByRole('button', { name: 'J’en prends' }).click();
	await expect(page.locator('.toast')).toContainText('S-01 : le stock est épuisé');
	await expect(fiche(page, 3)).toContainText('Épuisé');
	await expect(fiche(page, 3).getByRole('button', { name: 'J’en prends' })).toHaveCount(0);
	expect(envois.map((e) => e.quoi)).toEqual(['POST /api/materiel/3/consommer']);

	await fiche(page, 3).getByRole('button', { name: /^S-01/ }).click();
	await expect(fiche(page, 3).getByRole('button', { name: 'Réapprovisionner' })).toBeVisible();
	for (const nom of ['Confier à…', 'Je prends', 'Introuvable', 'En panne'])
		await expect(fiche(page, 3).getByRole('button', { name: nom })).toHaveCount(0);
});

test('« Réapprovisionner » envoie ce qu’on ajoute, dans la limite du stock', async ({ page }) => {
	await ouvrir(page, [stock(4)], {
		ancre: '#objet-3',
		reponses: { '/api/materiel/3/reapprovisionner': stock(14) },
	});
	const envois = releverEnvois<{ quoi: string; corps: Record<string, unknown> }>(
		page,
		'/api/materiel',
	);
	await fiche(page, 3).getByRole('button', { name: 'Réapprovisionner' }).click();
	const combien = fiche(page, 3).getByLabel(/^Combien en ajouter/);
	const ajouter = fiche(page, 3).getByRole('button', { name: 'Ajouter au stock' });
	await expect(ajouter).toBeDisabled();
	for (const refuse of ['0', '996', '2.5']) {
		await combien.fill(refuse);
		await expect(ajouter).toBeDisabled();
	}
	await combien.fill('10');
	await ajouter.click();
	await expect(fiche(page, 3)).toContainText('14 en stock');
	expect(envois.map((e) => e.corps)).toEqual([{ nombre: 10 }]);
	await expect(combien).toHaveCount(0);
});

test('une saisie trop grande dit combien on peut encore ajouter', async ({ page }) => {
	await ouvrir(page, [stock(990)], { ancre: '#objet-3' });
	await fiche(page, 3).getByRole('button', { name: 'Réapprovisionner' }).click();
	const combien = fiche(page, 3).getByLabel(/^Combien en ajouter/);
	const limite = fiche(page, 3).getByRole('alert');
	for (const possible of ['', '9']) {
		await combien.fill(possible);
		await expect(limite).toHaveCount(0);
	}
	await combien.fill('20');
	await expect(limite).toHaveText('9 au plus : un stock ne dépasse pas 999 pièces.');
	await expect(combien).toHaveAccessibleDescription(/^9 au plus/);
	await expect(fiche(page, 3).getByRole('button', { name: 'Ajouter au stock' })).toBeDisabled();
	await combien.fill('9');
	await expect(limite).toHaveCount(0);
	await expect(fiche(page, 3).getByRole('button', { name: 'Ajouter au stock' })).toBeEnabled();
});

test('corriger une note ne renvoie pas le stock ; corriger le stock, si', async ({ page }) => {
	await ouvrir(page, [stock(4, { note: 'Culot à vis' })], {
		ancre: '#objet-3',
		reponses: { '/api/materiel/3': stock(4) },
	});
	const envois = releverEnvois<{ quoi: string; corps: Record<string, unknown> }>(
		page,
		'/api/materiel',
	);
	const corriger = async (champ: RegExp, valeur: string) => {
		await fiche(page, 3).getByRole('button', { name: 'Corriger la fiche' }).click();
		await expect(fiche(page, 3)).toContainText('ce total remplace le stock');
		await fiche(page, 3).getByLabel(champ).fill(valeur);
		await fiche(page, 3).getByRole('button', { name: 'Enregistrer' }).click();
		await expect(fiche(page, 3).getByRole('button', { name: 'Enregistrer' })).toHaveCount(0);
	};
	await corriger(/^Nom/, 'Ampoule E14');
	await corriger(/^En stock/, '0');
	expect(envois.map((e) => e.quoi)).toEqual(Array(2).fill('PATCH /api/materiel/3'));
	expect(envois[0].corps).toMatchObject({ libelle: 'Ampoule E14' });
	expect(envois[0].corps).not.toHaveProperty('quantite');
	expect(envois[1].corps).toMatchObject({ quantite: 0 });
});

test('en anglais, les bandeaux et le stock se lisent en anglais', async ({ page }) => {
	await simulerAnglais(page, MEMBRE_CS, (chemin) =>
		chemin === '/api/materiel' ? [CLE, stock(4)] : undefined,
	);
	await page.goto(ECRAN);
	await attendreHydratation(page);
	await bandeau(page, /^💡 Consumables \d/u).click();
	await expect(fiche(page, 3)).toContainText('4 in stock');
	await expect(fiche(page, 3).getByRole('button', { name: 'I’m taking one' })).toBeVisible();
	await fiche(page, 3).getByRole('button', { name: /^S-01/ }).click();
	await fiche(page, 3).getByRole('button', { name: 'Restock' }).click();
	await fiche(page, 3)
		.getByLabel(/^How many to add/)
		.fill('996');
	await expect(fiche(page, 3).getByRole('alert')).toHaveText(
		'995 at most: a stock cannot go above 999 items.',
	);
});

test('bandeaux et stock tiennent dans la page @mise-en-page', async ({ page }) => {
	await ouvrir(
		page,
		[
			...TOUT.filter((o) => o.id !== 3),
			stock(999, {
				libelle: 'Ampoules à vis des cages d’escalier, sous-sols et locaux poubelles',
				rangement: 'Local technique, deuxiemeetageredelarmoireforteaufonddugaragedusoussol',
			}),
		],
		{ ancre: '#objet-3' },
	);
	await fiche(page, 3).getByRole('button', { name: 'Réapprovisionner' }).click();
	await fiche(page, 3)
		.getByLabel(/^Combien en ajouter/)
		.fill('1');
	await expect(fiche(page, 3).getByRole('alert')).toContainText('0 au plus');
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'stock déplié, « Réapprovisionner » ouvert');
});
