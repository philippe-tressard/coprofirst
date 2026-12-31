/*
 *  **Retirer sa photo de profil** (#4351) : le geste n'est offert que s'il y en a une, la
 *  photo quitte l'écran aussitôt — l'aperçu d'un fichier qu'on vient de choisir compris —, et
 *  un refus du serveur la laisse en place.
 */
import type { Page } from '@playwright/test';
import type { User } from '/src/lib/api/index.ts';
import { attendreHydratation, boiteStable, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreCibleTactile } from './cible-tactile';
import { attendreSansDefilementHorizontal } from './defilement';

const PHOTO = '/uploads/avatars/temoin.webp';
const PIXEL = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==',
	'base64',
);

const changer = (page: Page) => page.getByRole('button', { name: 'Changer la photo' }).last();
const retirer = (page: Page) => page.getByRole('button', { name: 'Retirer la photo' });
const apercu = (page: Page) => page.getByRole('img', { name: 'Aperçu' });

async function ouvrir(page: Page, photo: string | undefined, statut = 204) {
	const retraits: string[] = [];
	const personne = { ...MEMBRE_CS, photo_url: photo } as Partial<User>;
	await page.route('**/uploads/avatars/**', (r) =>
		r.fulfill({ contentType: 'image/png', body: PIXEL }),
	);
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return personne;
		if (chemin === '/api/uploads/avatar') return { url: PHOTO };
	});
	await page.route('**/api/uploads/avatar', (r) => {
		if (r.request().method() !== 'DELETE') return r.fallback();
		retraits.push(r.request().url());
		return statut === 204
			? r.fulfill({ status: 204 })
			: r.fulfill({ status: statut, json: { detail: 'Refus témoin' } });
	});
	await page.goto('/profil');
	await attendreHydratation(page);
	await expect(changer(page)).toBeVisible();
	return retraits;
}

test('sans photo, rien à retirer', async ({ page }) => {
	await ouvrir(page, undefined);
	await expect(retirer(page)).toHaveCount(0);
});

test('la photo quitte l’écran, et les initiales reviennent à l’accueil', async ({ page }) => {
	const retraits = await ouvrir(page, PHOTO);
	await expect(apercu(page)).toHaveAttribute('src', PHOTO);

	await retirer(page).click();

	await expect(page.getByText('Photo de profil retirée')).toBeVisible();
	await expect(apercu(page)).toHaveCount(0);
	await expect(retirer(page)).toHaveCount(0);
	//  Le bouton pressé a disparu : le clavier reprend sur son voisin.
	await expect(changer(page)).toBeFocused();
	expect(retraits).toHaveLength(1);

	//  Sans recharger : `/auth/me` rendrait encore la photo témoin.
	await page.locator('a[href="/tableau-de-bord"]').first().dispatchEvent('click');
	await expect(page).toHaveURL(/tableau-de-bord/);
	await expect(page.locator('.hero-avatar .avatar')).toHaveText(/^\p{Lu}{1,2}$/u);
	await expect(page.locator('.hero-avatar img')).toHaveCount(0);
});

test('la photo qu’on vient d’envoyer se retire, puis se rechoisit', async ({ page }) => {
	await ouvrir(page, undefined);
	const portrait = { name: 'portrait.png', mimeType: 'image/png', buffer: PIXEL };
	const fichier = page.locator('input[type="file"]').first();
	await fichier.setInputFiles(portrait);
	await expect(retirer(page)).toBeEnabled();

	await retirer(page).click();

	await expect(apercu(page)).toHaveCount(0);
	//  Le champ est vidé : sans cela, le navigateur ne signale pas le même fichier rechoisi.
	await expect(fichier).toHaveValue('');
	await fichier.setInputFiles(portrait);
	await expect(retirer(page)).toBeEnabled();
});

test('un refus laisse la photo et le dit', async ({ page }) => {
	await ouvrir(page, PHOTO, 409);

	await retirer(page).click();

	await expect(page.getByText('Refus témoin')).toBeVisible();
	await expect(apercu(page)).toHaveAttribute('src', PHOTO);
	await expect(retirer(page)).toBeFocused();
});

test('quitter l’écran pendant le retrait ne casse rien', async ({ page }) => {
	await ouvrir(page, PHOTO);
	let repondre = () => {};
	const attente = new Promise<void>((ok) => (repondre = ok));
	await page.route('**/api/uploads/avatar', async (r) => {
		await attente;
		await r.fulfill({ status: 204 });
	});
	await retirer(page).click();
	await page.locator('a[href="/tableau-de-bord"]').first().dispatchEvent('click');
	await expect(page.locator('.hero-avatar img')).toHaveCount(1);

	repondre();

	//  Le retrait aboutit ; une exception de la page ferait échouer le test (`./aides`).
	await expect(page.locator('.hero-avatar img')).toHaveCount(0);
	await expect(page.getByText('Photo de profil retirée')).toBeVisible();
});

test('les deux gestes tiennent côte à côte, à la taille du doigt @mise-en-page', async ({
	page,
	hasTouch,
}) => {
	await ouvrir(page, PHOTO);
	const [c, r] = [await boiteStable(changer(page)), await boiteStable(retirer(page))];
	if (!c || !r) throw new Error('gestes non rendus');
	expect(Math.abs(c.y - r.y)).toBeLessThanOrEqual(1);
	expect(r.x).toBeGreaterThan(c.x + c.width);
	if (hasTouch) {
		attendreCibleTactile(c, '« Changer »');
		attendreCibleTactile(r, '« Retirer »');
	}
	await attendreSansDefilementHorizontal(page);
});
