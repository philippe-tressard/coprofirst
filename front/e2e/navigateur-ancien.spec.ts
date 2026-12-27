/*
 *  **Un appareil ancien perd une fonction, jamais l'accès au site** (#4191, 27/12/2026).
 *
 *  Un résident sur iPad ne voyait plus que « Le site n'a pas pu s'afficher » : une regex que
 *  son Safari ne lisait pas faisait refuser le squelette entier. Trois choses tiennent ici :
 *
 *   1. sans les méthodes arrivées avec Safari 15.4, le site s'ouvre (`#lib/compat-navigateurs`) ;
 *   2. un ÉCRAN que le navigateur ne sait pas lire se dit à sa place : le menu reste, et les
 *      autres écrans s'ouvrent (`(app)/+error.svelte`) ;
 *   3. un navigateur d'avant le plancher reçoit une consigne qui sert, pas « rechargez ».
 *
 *  La syntaxe, elle, se mesure sur le bundle : `npm run lint:navigateurs-anciens`.
 */
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';

const connecte = (chemin: string) => (chemin === '/api/auth/me' ? MEMBRE_CS : undefined);

test('sans les méthodes de Safari 15.4, le site s’ouvre et ses écrans se lisent', async ({
	page,
}) => {
	await page.addInitScript(() => {
		const type = Object.getPrototypeOf(Uint8Array.prototype);
		for (const [cible, nom] of [
			[Object, 'hasOwn'],
			[Array.prototype, 'at'],
			[String.prototype, 'at'],
			[type, 'at'],
			[Array.prototype, 'findLast'],
			[type, 'findLast'],
		] as const)
			Reflect.deleteProperty(cible, nom);
		(window as unknown as { retirees: boolean }).retirees = !('hasOwn' in Object);
	});
	await simulerApi(page, connecte);
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);
	//  Cas zéro : les méthodes ont bien été retirées avant le code du site.
	expect(await page.evaluate(() => (window as unknown as { retirees: boolean }).retirees)).toBe(
		true,
	);
	await expect(page.locator('#contenu h1').first()).toBeVisible();
	//  Posées par le site, et justes aux bornes.
	expect(
		await page.evaluate(() => [
			[1, 2, 3].at(-1),
			[1, 2, 3].at(5) ?? null,
			'abc'.at(-2),
			[1, 2, 3, 4].findLast((n) => n % 2 === 1),
			Object.hasOwn({ a: 1 }, 'a'),
			Object.hasOwn({}, 'constructor'),
			Object.keys([7]).join(),
		]),
	).toEqual([3, null, 'b', 3, true, false, '0']);
});

test('un écran illisible se dit à sa place : le menu reste, un autre écran s’ouvre', async ({
	page,
}) => {
	await simulerApi(page, connecte);
	//  Ce que fait un vieux Safari d'une syntaxe inconnue : le module entier est refusé.
	await page.route(/\/src\/routes\/\(app\)\/annuaire\/\+page\.svelte/, (route) =>
		route.fulfill({ contentType: 'text/javascript', body: 'export default /(?<illisible/;' }),
	);
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);
	await page.evaluate(() => {
		const lien = document.createElement('a');
		lien.href = '/annuaire';
		lien.textContent = 'vers l’écran illisible';
		document.querySelector('#contenu')!.prepend(lien);
	});
	await page.getByRole('link', { name: 'vers l’écran illisible' }).click();

	await expect(page.locator('#contenu .code-erreur')).toContainText('erreur 500');
	await expect(page.locator('#contenu')).toContainText('La page n’a pas pu s’afficher');

	//  Le menu est là, et mène ailleurs — l'événement est envoyé : au téléphone, il est replié.
	await page.locator('.app-shell nav a[href="/tableau-de-bord"]').first().dispatchEvent('click');
	await expect(page.locator('.code-erreur')).toHaveCount(0);
	await expect(page.locator('#contenu h1').first()).toBeVisible();
});

test('un navigateur d’avant le plancher reçoit une consigne, sans perdre la page', async ({
	page,
}) => {
	await page.addInitScript(() => Reflect.deleteProperty(window, 'WeakRef'));
	await simulerApi(page, () => undefined);
	//  L'application ne démarre pas : son code n'arrive jamais.
	await page.route('**/.svelte-kit/generated/**/client/app.js*', () => {});
	await page.goto('/auth/connexion', { waitUntil: 'commit' });
	const alerte = page.getByRole('alert');
	await expect(alerte).toContainText('Ce navigateur est trop ancien pour ce site');
	await expect(alerte).toContainText('Mise à jour logicielle');
	await expect(page.locator('input#email')).toBeVisible();
});
