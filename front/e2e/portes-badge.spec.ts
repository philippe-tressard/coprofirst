/*
 *  **Les portes d'un badge** — Espace CS › Badges & accès (#2217).
 *
 *  « Proposer, jamais poser » : les portes que les lots justifient s'affichent avec
 *  leur raison, ne cochent rien d'elles-mêmes, et ne partent dans la requête que si
 *  le conseil les REPREND — ce que l'écran montre est ce qui part. Les écarts entre
 *  les badges et leurs lots se lisent en tête du parc, ceux des télécommandes à part ;
 *  l'exception du conseil et son commentaire partent avec l'accès (18/12/2026).
 *
 *  Lots, codes et comptes fictifs.
 */
import type { Page } from '@playwright/test';
import type { ChoixAcces, LotPourBadge, PorteProposee } from '../src/lib/api/acces';
import type { ConstatPatrimoine } from '../src/lib/api/etat-descriptif';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const LOTS: LotPourBadge[] = [
	{ id: 31, libelle: 'Lot 931', type: 'appartement', coproprietaire: null },
];
const CHOIX: Record<string, ChoixAcces> = {
	vigik: { codes: ['residence', 'bat:1', 'bat:4'], suit_le_lot: true },
	telecommande: { codes: [], suit_le_lot: false },
};
const PROPOSITION: PorteProposee[] = [
	{ code: 'bat:1', raison: 'votre logement' },
	{ code: 'bat:4', raison: 'dessert votre place' },
];
const CONSTATS: ConstatPatrimoine[] = [
	{
		code: 'badge_manque',
		gravite: 'avertissement',
		message: "Badge qui n'ouvre pas une circulation de ses lots.",
		lots: ['931'],
		objets: [],
	},
];

const CONSTATS_TC: ConstatPatrimoine[] = [
	{
		code: 'tc_sans_acces_fixe',
		gravite: 'avertissement',
		message: "Télécommande active qui n'ouvre pas tous les accès fixes des télécommandes.",
		lots: ['941'],
		objets: ['télécommande TC-0003'],
	},
];

async function ouvrir(page: Page) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/admin/choix-acces') return CHOIX;
		if (chemin === '/api/acces/admin/imports-lots') return LOTS;
		if (chemin.startsWith('/api/acces/admin/portes-proposees')) return PROPOSITION;
		if (chemin === '/api/acces/admin/constats-badges') return CONSTATS;
		if (chemin === '/api/acces/admin/constats-telecommandes') return CONSTATS_TC;
		if (chemin === '/api/acces/admin/vigik') return { id: 1, code: 'V-931' };
	});
	await page.goto('/espace-cs/badges');
	await attendreHydratation(page);
}

/** Ouvre « Enregistrer un accès », saisit le code, choisit le lot et déplie « Accès ». */
async function saisirUnBadge(page: Page, code: string) {
	await ouvrir(page);
	await page.getByRole('button', { name: 'Enregistrer un accès' }).click();
	await page.locator('#acces-code').fill(code);
	await page.getByRole('combobox').filter({ hasText: '— aucun lot —' }).selectOption('31');
	await page.getByRole('button', { name: /^Accès/ }).click();
}

/** Enregistre la saisie et rend le corps de la requête partie — ce que l'écran a envoyé. */
async function enregistrerEtLire(page: Page) {
	const envoi = page.waitForRequest(
		(r) => r.url().endsWith('/api/acces/admin/vigik') && r.method() === 'POST',
	);
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	return (await envoi).postDataJSON();
}

test('les écarts entre les badges et leurs lots se lisent en tête du parc', async ({ page }) => {
	await ouvrir(page);
	await expect(page.getByText('Écarts entre les badges et leurs lots')).toBeVisible();
	await expect(page.getByText("Badge qui n'ouvre pas une circulation de ses lots.")).toBeVisible();
});

test('la proposition ne coche rien : elle part seulement si le conseil la reprend', async ({
	page,
}) => {
	await saisirUnBadge(page, 'V-931');

	const encart = page.locator('.proposition');
	await expect(encart).toContainText('dessert votre place');
	await expect(encart).toContainText('votre logement');

	await encart.getByRole('button', { name: 'Reprendre la proposition' }).click();
	await expect(encart.getByRole('button', { name: 'Proposition reprise' })).toBeDisabled();

	const corps = await enregistrerEtLire(page);
	expect(corps.perimetre_cible).toEqual(['bat:1', 'bat:4']);
});

test('sans reprise, rien de la proposition ne part', async ({ page }) => {
	await saisirUnBadge(page, 'V-932');
	await expect(page.locator('.proposition')).toContainText('dessert votre place');

	const corps = await enregistrerEtLire(page);
	expect(corps.perimetre_cible ?? []).toEqual([]);
});

test('les écarts des télécommandes se lisent à part, sous ceux des badges', async ({ page }) => {
	await ouvrir(page);
	await expect(page.getByText('Écarts entre les télécommandes et leurs accès fixes')).toBeVisible();
	await expect(
		page.getByText("Télécommande active qui n'ouvre pas tous les accès fixes des télécommandes."),
	).toBeVisible();
	//  Une TC sans lot se cite par son code, jamais sous « Lot » (#3702).
	await expect(page.getByText('Lot 941 · télécommande TC-0003')).toBeVisible();
	await expect(page.getByText('Lot télécommande')).toHaveCount(0);
});

test("l'exception du conseil et son commentaire partent dans la requête (18/12/2026)", async ({
	page,
}) => {
	await saisirUnBadge(page, 'V-933');
	await page.getByRole('checkbox', { name: 'Exception décidée par le conseil syndical' }).check();
	await page.getByRole('button', { name: /^Commentaire/ }).click();
	await page.locator('#acces-commentaire').fill('  portillon refusé  ');

	const corps = await enregistrerEtLire(page);
	expect(corps.exception_cs).toBe(true);
	expect(corps.commentaire).toBe('portillon refusé');
});
