/*
 *  **Profil › Mes TV** (#3182) — appairer sa TV, la voir, la retirer.
 *
 *  Le même parcours que l'app iOS et Android, ouvert à tout profil. Ce test tient ce
 *  que l'écran MONTRE et ce qui PART : la saisie du code se normalise (huit lettres,
 *  tiret et casse libres), l'écran dit ce que la TV lira avant qu'on confirme, la
 *  charge ne porte que le code et le nom, et le retrait se confirme puis part.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const SALON = {
	id: 7,
	nom: 'Salon',
	cree_le: '2026-11-20T18:00:00',
	vu_le: '2026-11-29T08:30:00',
	expire_le: '2026-12-29T08:30:00',
};

/** Ouvre le profil ; l'API simulée rend `liste()` à chaque lecture et note les écritures. */
async function ouvrirProfil(page: Page, liste: () => unknown[]) {
	const ecritures: { methode: string; chemin: string; corps: unknown }[] = [];
	await simulerApi(page);
	await page.route(
		(url) => url.pathname.startsWith('/api/televisions'),
		async (route) => {
			const requete = route.request();
			const chemin = new URL(requete.url()).pathname;
			if (requete.method() === 'GET') return route.fulfill({ status: 200, json: liste() });
			ecritures.push({ methode: requete.method(), chemin, corps: requete.postDataJSON() });
			return requete.method() === 'POST'
				? route.fulfill({ status: 201, json: { nom: 'Chambre' } })
				: route.fulfill({ status: 204, body: '' });
		},
	);
	await page.goto('/profil');
	await attendreHydratation(page);
	return ecritures;
}

test('la TV s’appaire par son code et son nom, et l’écran dit ce qu’elle lira', async ({
	page,
}) => {
	const ecritures = await ouvrirProfil(page, () => []);
	const carte = page.locator('section', { has: page.getByRole('heading', { name: 'Mes TV' }) });
	await expect(carte.getByText('Aucune TV appairée pour le moment.')).toBeVisible();

	await carte.getByRole('button', { name: 'Appairer une TV' }).click();
	await expect(
		carte.getByText(/Toute personne devant l'écran verra ce que vous voyez/),
	).toBeVisible();
	const enregistrer = carte.getByRole('button', { name: 'Enregistrer' });
	await carte.getByLabel(/Code affiché par la TV/).fill('bcdf-ghj');
	await carte.getByLabel(/Nom de la TV/).fill(' Chambre ');
	await expect(enregistrer).toBeDisabled();
	await carte.getByLabel(/Code affiché par la TV/).fill('bcdf ghjk');
	await enregistrer.click();

	await expect(page.getByText(/« Chambre » est appairée/)).toBeVisible();
	expect(ecritures).toEqual([
		{
			methode: 'POST',
			chemin: '/api/televisions',
			corps: { code_court: 'BCDFGHJK', nom: 'Chambre' },
		},
	]);
});

test('une TV se lit avec sa dernière lecture, et se retire après confirmation', async ({
	page,
}) => {
	let liste: unknown[] = [SALON];
	const ecritures = await ouvrirProfil(page, () => liste);
	const carte = page.locator('section', { has: page.getByRole('heading', { name: 'Mes TV' }) });
	await expect(carte.getByText('📺 Salon')).toBeVisible();
	await expect(carte.getByText(/Dernière lecture :/)).toBeVisible();

	liste = [];
	await carte.getByRole('button', { name: 'Retirer la TV Salon' }).click();
	await page.getByRole('dialog').getByRole('button', { name: 'Retirer' }).click();

	await expect(carte.getByText('Aucune TV appairée pour le moment.')).toBeVisible();
	expect(ecritures).toEqual([{ methode: 'DELETE', chemin: '/api/televisions/7', corps: null }]);
});
