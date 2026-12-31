/*
 *  **La recherche du fil d'activité, sur la ligne « Portée »** (#4429, 31/12/2026).
 *
 *  Demandé à l'écran : « ajouter une recherche sur les 2/3 de l'espace vide en
 *  conservant la ligne ». Ce qu'on lit :
 *  1. la ligne reste UNE ligne au bureau, et l'aide ne déplace pas la liste ;
 *  2. au téléphone, la loupe ouvre le champ à la place des pastilles ;
 *  3. un dossier suit le serveur (une suite que la carte ne montre pas), toute autre
 *     carte ce qu'elle affiche — archives, urgences et épinglés compris ;
 *  4. un refus du serveur laisse le fil entier et le dit.
 *
 *  Données fictives.
 */
import type { Page, TestInfo } from '@playwright/test';
import type { FluxItem } from '../src/lib/api/types';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { attendreCibleTactile } from './cible-tactile';
import { attendreSansDefilementHorizontal } from './defilement';
import { maintenant } from './horloge';

const JOUR = 86400000;
const ilYA = (jours: number) => new Date(maintenant() - jours * JOUR).toISOString();

const carte = (
	id: string,
	titre: string,
	jours: number,
	plus: Partial<FluxItem> = {},
): FluxItem => ({
	id,
	type: 'annonce',
	date: ilYA(jours),
	cree_le: ilYA(jours),
	titre,
	badges: [],
	icon: '',
	meta: {},
	me_concerne: true,
	registre: 'fil',
	...plus,
});
const dossier = (id: number, titre: string, plus: Partial<FluxItem> = {}) =>
	carte(`tk_${id}`, titre, 1, {
		type: 'ticket_ouvert',
		meta: { ticket_id: id, affaire: { close: false } },
		...plus,
	});

const FIL = [
	dossier(1, 'Tache au plafond'),
	dossier(2, 'Porte du hall', { me_concerne: false }),
	carte('an_3', 'Vélo d’enfant à céder', 2, { detail: 'Très bon état, côté fuité réparé' }),
	carte('an_4', 'Étagère métallique', 3),
	carte('an_5', 'Plombier : la fuite de mars', 60, { me_concerne: false }),
	dossier(6, 'Eau dans la cage d’escalier', { registre: 'urgent' }),
];
/** Ce que le serveur répond à « fuite » : une suite du dossier 1, et l'urgence. */
const TROUVES = [
	{
		ticket_id: 1,
		ou: 'suite',
		date: ilYA(1),
		auteur: 'Paul DURAND',
		extrait: [
			{ texte: 'Le plombier confirme une ', surligne: false },
			{ texte: 'fuite', surligne: true },
		],
	},
	{ ticket_id: 6, ou: 'titre', extrait: [] },
];

async function accueil(page: Page, { avecPastille = true, refus = false } = {}) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/flux') return { items: FIL, sante: {}, delai_recent_jours: 30 };
		if (chemin === '/api/lots/mes-perimetres')
			return { batiments: avecPastille ? ['bat:1'] : [], desservis: [] };
		if (chemin === '/api/tickets/recherche') return TROUVES;
	});
	if (refus)
		await page.route('**/api/tickets/recherche*', (r) =>
			r.fulfill({ status: 503, json: { detail: 'Service indisponible' } }),
		);
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);
	await expect(page.getByText('Étagère métallique')).toBeVisible();
	if (avecPastille) await expect(rangee(page)).toBeVisible();
}

const rangee = (page: Page) => page.getByRole('group', { name: 'Portée', exact: true });
const champ = (page: Page) => page.getByRole('searchbox', { name: 'Recherche' });
const loupe = (page: Page) => page.getByRole('button', { name: 'Rechercher', exact: true });
const bandeau = (page: Page) => page.getByRole('region', { name: 'Urgence' });
/** Les cartes du FIL, sans celles du bandeau. */
const cartes = (page: Page) =>
	page.locator('.flux-groupes:not(.bandeau-registre .flux-groupes) .carte-liste');

const auTelephone = (info: TestInfo) => !!info.project.use.isMobile;

async function chercher(page: Page, info: TestInfo, texte: string) {
	if (auTelephone(info)) await loupe(page).click();
	await champ(page).fill(texte);
}

test('un dossier suit le serveur, une autre carte ce qu’elle montre', async ({ page }, info) => {
	await accueil(page);
	await chercher(page, info, 'fuite');
	//  Le dossier 1 par sa suite, l'annonce par son texte, l'archive de 60 jours à
	//  plat, l'urgence du bandeau aussi. Ni la porte, ni l'étagère.
	await expect(cartes(page)).toHaveCount(4);
	const trouve = cartes(page).filter({ hasText: 'Tache au plafond' });
	await expect(trouve.locator('.pastille-trouve')).toHaveText('Trouvé dans une suite');
	await expect(trouve.locator('mark')).toHaveText('fuite');
	await expect(cartes(page).filter({ hasText: 'Plombier : la fuite de mars' })).toBeVisible();
	await expect(page.getByRole('button', { name: /Archives/ })).toHaveCount(0);
	await expect(page.getByRole('status').filter({ hasText: '4 éléments trouvés' })).toHaveCount(1);

	await champ(page).fill('');
	await expect(page.locator('.pastille-trouve')).toHaveCount(0);
	await expect(page.getByRole('button', { name: /Archives/ })).toBeVisible();
	await expect(cartes(page)).toHaveCount(4);
	await expect(cartes(page).filter({ hasText: 'Porte du hall' })).toBeVisible();
});

test('sans accents ni majuscules, sur ce que la carte montre', async ({ page }, info) => {
	await accueil(page);
	await chercher(page, info, 'ETAGERE metal');
	//  Les deux dossiers du serveur, et la seule annonce qui porte les deux mots.
	await expect(cartes(page).filter({ hasText: 'Étagère métallique' })).toBeVisible();
	await expect(cartes(page).filter({ hasText: 'Vélo' })).toHaveCount(0);
});

test('la même carte, en tête et trouvée, ne se déplie qu’à un endroit', async ({ page }, info) => {
	await accueil(page);
	await chercher(page, info, 'fuite');
	const auFil = cartes(page).filter({ hasText: 'Eau dans la cage' });
	await auFil.getByText('Eau dans la cage').click();
	await expect(auFil.locator('.carte-corps')).toHaveCount(1);
	await expect(bandeau(page).locator('.carte-corps')).toHaveCount(0);
	await bandeau(page).getByText('Eau dans la cage').click();
	await expect(bandeau(page).locator('.carte-corps')).toHaveCount(1);
	await expect(auFil.locator('.carte-corps')).toHaveCount(0);
});

test('rien de trouvé : l’écran le dit, avec le mot cherché', async ({ page }, info) => {
	await accueil(page);
	await page.route('**/api/tickets/recherche*', (r) => r.fulfill({ json: [] }));
	await chercher(page, info, 'girafe');
	await expect(page.getByRole('heading', { name: 'Rien pour « girafe »' })).toBeVisible();
	await expect(cartes(page)).toHaveCount(0);
});

test('un refus du serveur laisse le fil entier, et le dit', async ({ page }, info) => {
	await accueil(page, { refus: true });
	await expect(cartes(page)).toHaveCount(4);
	await chercher(page, info, 'fuite');
	await expect(page.getByRole('alert').filter({ hasText: "n'a pas abouti" })).toBeVisible();
	//  Les mêmes quatre : deux dossiers, deux annonces, l'archive restant repliée.
	await expect(cartes(page)).toHaveCount(4);
	await expect(cartes(page).filter({ hasText: 'Porte du hall' })).toBeVisible();
});

test('au bureau : une seule ligne, calée à droite, et l’aide ne déplace rien @mise-en-page', async ({
	page,
}, info) => {
	test.skip(auTelephone(info), 'la ligne du bureau');
	await accueil(page);
	await expect(loupe(page)).toBeHidden();
	//  L'apparition des sections glisse de 8 px : on mesure une page posée.
	await expect(page.locator('.section-reveal').last()).toHaveCSS('opacity', '1');
	await expect(page.locator('.section-reveal.delai-7')).toHaveCSS('opacity', '1');
	const pastilles = (await rangee(page).boundingBox())!;
	const cadre = (await page.locator('.recherche-cadre').boundingBox())!;
	const premiere = (await cartes(page).first().boundingBox())!;
	const milieu = (b: { y: number; height: number }) => b.y + b.height / 2;
	expect(Math.abs(milieu(pastilles) - milieu(cadre)), 'même ligne').toBeLessThan(4);
	expect(Math.abs(cadre.x + cadre.width - (premiere.x + premiere.width))).toBeLessThan(2);
	//  Les deux tiers de ce que les pastilles laissent (la gouttière du champ comprise).
	const libre = premiere.x + premiere.width - (pastilles.x + pastilles.width);
	expect(cadre.width / libre).toBeGreaterThan(0.58);
	expect(cadre.width / libre).toBeLessThan(0.7);

	const aide = page.locator('#recherche-fil-aide');
	await expect(aide).toBeHidden();
	await champ(page).focus();
	await expect(aide).toBeVisible();
	expect((await cartes(page).first().boundingBox())!.y, 'la liste n’a pas bougé').toBe(premiere.y);
	await expect(champ(page)).toHaveAccessibleDescription(/^Cherche dans : dossiers/);

	//  La plus petite largeur du bureau : l'aide reste au-dessus de la carte, et la
	//  rangée entière se voit.
	await page.setViewportSize({ width: 768, height: 700 });
	const basAide = (await aide.boundingBox())!;
	const carteEtroite = (await cartes(page).first().boundingBox())!;
	expect(basAide.y + basAide.height).toBeLessThanOrEqual(carteEtroite.y);
	await expect
		.poll(() => rangee(page).evaluate((r) => r.scrollWidth - r.clientWidth))
		.toBeLessThanOrEqual(1);
});

test('au bureau : la pastille retenue compte ce qui est trouvé', async ({ page }, info) => {
	test.skip(auTelephone(info), 'au téléphone, le champ a pris la place des pastilles');
	await accueil(page);
	await champ(page).fill('fuite');
	await expect(rangee(page).locator('.compte')).toHaveText('4');
	//  Les deux filtres s'ajoutent : l'archive d'un autre bâtiment s'en va.
	await rangee(page)
		.getByRole('button', { name: /Ce qui me concerne/ })
		.click();
	await expect(rangee(page).locator('.compte')).toHaveText('3');
});

//  Les deux règles du compteur, ensemble : au repos, les Archives n'y entrent que
//  dépliées ; en recherche, elles sont à plat, donc comptées même repliées.
test('au bureau : le compteur suit les Archives, puis la recherche qui les couvre', async ({
	page,
}, info) => {
	test.skip(auTelephone(info), 'au téléphone, le champ a pris la place des pastilles');
	await accueil(page);
	const compte = rangee(page).locator('.compte');
	const archives = page.getByRole('button', { name: /Archives/ });
	const ancienne = cartes(page).filter({ hasText: 'Plombier : la fuite de mars' });
	await expect(compte).toHaveText('4');

	await champ(page).fill('mars');
	await expect(ancienne).toBeVisible();
	await expect(archives).toHaveCount(0);
	//  Les deux dossiers du serveur, et l'archive repliée l'instant d'avant.
	await expect(compte).toHaveText('3');
	await champ(page).fill('');
	await expect(ancienne).toHaveCount(0);
	await expect(compte).toHaveText('4');

	await archives.click();
	await expect(compte).toHaveText('5');
	await champ(page).fill('mars');
	await expect(compte).toHaveText('3');
	await champ(page).fill('');
	await expect(ancienne).toBeVisible();
	await expect(compte).toHaveText('5');
});

test('au téléphone : la loupe ouvre le champ, ✕ le vide et ramène les pastilles @mise-en-page', async ({
	page,
}, info) => {
	test.skip(!auTelephone(info), 'la loupe du téléphone');
	await accueil(page);
	await expect(champ(page)).toBeHidden();
	const pastilles = (await rangee(page).boundingBox())!;
	const bouton = (await loupe(page).boundingBox())!;
	attendreCibleTactile(bouton, 'la loupe', { largeur: true });
	expect(bouton.x).toBeGreaterThanOrEqual(pastilles.x + pastilles.width);

	await loupe(page).click();
	await expect(champ(page)).toBeFocused();
	await expect(rangee(page)).toBeHidden();
	await champ(page).fill('fuite');
	await expect(page.locator('.pastille-trouve').first()).toBeVisible();
	await attendreSansDefilementHorizontal(page);

	await page.getByRole('button', { name: 'Fermer la recherche' }).click();
	await expect(rangee(page)).toBeVisible();
	await expect(champ(page)).toBeHidden();
	await expect(page.locator('.pastille-trouve')).toHaveCount(0);
});

test('sans « Ce qui me concerne », le champ est seul sur la ligne', async ({ page }) => {
	await accueil(page, { avecPastille: false });
	await expect(rangee(page)).toHaveCount(0);
	await expect(loupe(page)).toHaveCount(0);
	await champ(page).fill('fuite');
	await expect(cartes(page)).toHaveCount(4);
});
