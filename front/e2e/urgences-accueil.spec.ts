/*
 *  **Une urgence de l'accueil est une carte du fil, et ne se lit qu'une fois**
 *  (29/12/2026, arbitrage n° 129, #4331).
 *
 *  Signalé à l'écran : le bandeau « Urgence » avait son propre rendu — ni date, ni
 *  classement, ni pastilles, ni auteur —, au-dessus d'un dossier épinglé qui les
 *  disait tous ; et la même urgence revenait plus bas, dans le fil.
 *
 *  Le second défaut a un piège que ce fichier tient : le bandeau est plafonné. Une
 *  urgence qu'il ne montre pas RESTE au fil, sans quoi elle ne paraîtrait nulle part.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { maintenant } from './horloge';

const AUTEUR = 'Reine DURAND';

/** Une urgence servie : le registre vient de l'API (`FluxItem.registre`, #3169). */
const urgence = (id: number, titre: string) => ({
	id: `tk_${id}`,
	type: 'ticket_ouvert',
	date: new Date(maintenant() - id * 60000).toISOString(),
	titre,
	detail: 'Eau au 2e étage',
	badges: [`#TK-10900${id}`, 'Panne', 'urgent'],
	icon: '🛠️',
	meta: {
		ticket_id: id,
		numero: `TK-10900${id}`,
		auteur: AUTEUR,
		affaire: {
			numero: `TK-10900${id}`,
			categorie: 'panne',
			statut: 'ouvert',
			statut_libelle: 'Ouvert',
			priorite: 'haute',
			urgente: true,
			perimetre_cible: ['bat:1'],
			public_cible: null,
			reserve_perimetre: false,
			confidentiel: false,
			epingle: false,
			assiste_ia: false,
		},
	},
	registre: 'urgent',
});
const FUITE = urgence(1, 'Fuite dans la cage d’escalier');

async function accueil(page: Page, items: object[], mesPerimetres?: object) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/flux') return { items, sante: {} };
		if (chemin === '/api/lots/mes-perimetres') return mesPerimetres;
	});
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);
}

const bandeau = (page: Page) => page.getByRole('region', { name: 'Urgence' });
const cartes = (page: Page) => page.locator('.flux-groupes .carte-liste');

test('l’urgence a le format d’une carte de dossier : date, classement, pastilles, auteur', async ({
	page,
}) => {
	await accueil(page, [FUITE]);
	const carte = bandeau(page).locator('.carte-liste');
	await expect(carte).toHaveCount(1);
	await expect(carte).toHaveClass(/\burgent\b/);
	const date = await page.evaluate(async (iso) => {
		const { fmtDateCompacte } = await import('/src/lib/date.ts');
		return fmtDateCompacte(iso);
	}, FUITE.date);
	//  `toHaveText` normalise les espaces, insécables comprises.
	await expect(carte.locator('.gouttiere time')).toHaveText(date.replace(/\s+/g, ' '));
	await expect(carte.locator('.ec-tags')).toContainText('⚡ Urgent');
	await expect(carte.locator('.ec-tags')).toContainText('#TK-109001');
	await expect(carte.locator('.ec-tags')).toContainText(`✍️ ${AUTEUR}`);
});

test('l’urgence du bandeau ne revient pas dans le fil', async ({ page }) => {
	await accueil(page, [FUITE]);
	await expect(bandeau(page).getByText(FUITE.titre)).toBeVisible();
	await expect(cartes(page).filter({ hasText: FUITE.titre })).toHaveCount(1);
});

test('au-delà de trois, l’urgence que le bandeau ne montre pas reste au fil', async ({ page }) => {
	const titres = ['Fuite au 1er', 'Ascenseur bloqué', 'Porte forcée', 'Odeur de gaz'];
	await accueil(
		page,
		titres.map((titre, i) => urgence(i + 1, titre)),
	);
	await expect(bandeau(page).locator('.carte-liste')).toHaveCount(3);
	await expect(bandeau(page).getByText(titres[3])).toHaveCount(0);
	//  Chacune une fois sur la page, la quatrième comprise.
	for (const titre of titres)
		await expect(cartes(page).filter({ hasText: titre }), titre).toHaveCount(1);
});

test('la quatrième urgence, épinglée, prend le bandeau « Épinglé »', async ({ page }) => {
	const titres = ['Fuite au 1er', 'Ascenseur bloqué', 'Porte forcée', 'Odeur de gaz'];
	const items = titres.map((titre, i) => urgence(i + 1, titre));
	//  Épinglées : la première, que le bandeau « Urgence » montre, et la quatrième.
	items[0].meta.affaire.epingle = true;
	items[3].meta.affaire.epingle = true;
	await accueil(page, items);
	const epingle = page.getByRole('region', { name: 'Épinglé' });
	await expect(epingle.locator('.carte-liste')).toHaveCount(1);
	await expect(epingle.getByText(titres[3])).toBeVisible();
	await expect(bandeau(page).getByText(titres[0])).toBeVisible();
	//  Chacune une seule fois sur la page.
	for (const titre of titres)
		await expect(cartes(page).filter({ hasText: titre }), titre).toHaveCount(1);
});

test('sous « Ce qui me concerne », aucune urgence n’est introuvable', async ({ page }) => {
	const titres = ['Fuite au 1er', 'Ascenseur bloqué', 'Porte forcée', 'Odeur de gaz'];
	const ailleurs = (item: object) => ({ ...item, me_concerne: false });
	const ordinaire = ailleurs({ ...urgence(5, 'Ampoule du hall voisin'), registre: 'fil' });
	await accueil(page, [...titres.map((t, i) => ailleurs(urgence(i + 1, t))), ordinaire], {
		batiments: ['bat:4'],
		desservis: [],
	});
	const pastille = page.getByRole('button', { name: /Ce qui me concerne/ });
	await pastille.click();
	//  Cas zéro : le filtre agit — la carte ordinaire d'un autre bâtiment s'efface.
	await expect(cartes(page).filter({ hasText: 'Ampoule du hall voisin' })).toHaveCount(0);
	for (const titre of titres)
		await expect(cartes(page).filter({ hasText: titre }), titre).toHaveCount(1);
	//  … et la pastille compte ce que le fil montre : la quatrième urgence.
	await expect(pastille.locator('.compte')).toHaveText('1');
});

test('l’urgence que le bandeau ne montre pas ne vieillit pas hors du fil', async ({ page }) => {
	//  Une ACTUALITÉ : un dossier ouvert échappait déjà à l'âge (`estNonResolu`), pas elle.
	const ilYA = (jours: number) => new Date(maintenant() - jours * 86400000).toISOString();
	const actualite = (id: number, titre: string, jours: number) => ({
		...urgence(id, titre),
		type: 'publication',
		date: ilYA(jours),
	});
	await accueil(page, [
		urgence(1, 'Fuite au 1er'),
		urgence(2, 'Ascenseur bloqué'),
		urgence(3, 'Porte forcée'),
		actualite(4, 'Code d’accès changé', 40),
		actualite(5, 'Eau non potable', 400),
	]);
	//  Visibles sans ouvrir les Archives.
	for (const titre of ['Code d’accès changé', 'Eau non potable'])
		await expect(cartes(page).filter({ hasText: titre }), titre).toBeVisible();
});

test('au clavier : la carte se déplie, et son lien mène au dossier', async ({ page }) => {
	await accueil(page, [FUITE]);
	const carte = bandeau(page).locator('.carte-liste');
	await carte.locator('.ec-titre-btn').focus();
	await page.keyboard.press('Enter');
	await expect(carte).toHaveClass(/expanded/);
	await expect(carte.locator('.carte-corps a[href="/tickets?open=TK-109001"]')).toBeVisible();
});

/*  Une ACTUALITÉ urgente garde la mise en forme de sa description (24/10/2026),
 *  désormais dans le corps déplié, comme toute actualité du fil. */
test('une actualité urgente dépliée garde sa mise en forme, assainie', async ({ page }) => {
	await accueil(page, [
		{
			id: 'tk_8',
			type: 'publication',
			date: new Date(maintenant()).toISOString(),
			titre: 'Nouveau code de l’ascenseur',
			detail: 'Le code est 0000.',
			badges: [],
			icon: '📰',
			meta: {
				ticket_id: 8,
				urgente: true,
				full_html: '<p>Le code est <strong>0000</strong>.</p><script>window.__xss = 1</script>',
			},
			registre: 'urgent',
		},
	]);
	const carte = bandeau(page).locator('.carte-liste');
	await carte.locator('.flux-detail').click();
	await expect(carte.locator('.carte-corps strong', { hasText: '0000' })).toBeVisible();
	await expect(carte.locator('script')).toHaveCount(0);
});

test('une actualité en texte simple garde ses retours à la ligne une fois dépliée', async ({
	page,
}) => {
	await accueil(page, [
		{
			id: 'tk_9',
			type: 'publication',
			date: new Date(maintenant()).toISOString(),
			titre: 'Coupure d’eau',
			detail: 'De 9 h à 12 h',
			badges: [],
			icon: '📰',
			meta: { ticket_id: 9, urgente: true, full_html: 'De 9 h à 12 h\nBâtiments 1 et 2' },
			registre: 'urgent',
		},
	]);
	const carte = bandeau(page).locator('.carte-liste');
	await carte.locator('.flux-detail').click();
	await expect(carte.locator('.flux-full-content br')).toHaveCount(1);
});
