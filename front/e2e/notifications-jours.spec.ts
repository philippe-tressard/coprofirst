/*
 *  **« Aujourd'hui » et « Hier » suivent le calendrier de Paris** (#4173).
 *
 *  La page rangeait sous « Aujourd'hui » les 24 dernières heures : une alerte de la
 *  veille à 15 h 37, lue à minuit passé, y restait, alors que le fil disait « Hier ».
 *  L'heure est fixée, et l'appareil est à New York : seul le jour de Paris compte.
 */
import type { Page } from '@playwright/test';
import { expect, simulerApi, test } from './aides';
import { ouvrirFilSimule } from './fil-simule';

test.use({ timezoneId: 'America/New_York' });

async function ouvrir(page: Page, maintenant: string, instants: string[]) {
	await page.clock.setFixedTime(new Date(maintenant));
	await simulerApi(page, (api) => {
		if (api !== '/api/notifications') return;
		return instants.map((cree_le, i) => ({
			id: i + 1,
			type: 'system',
			titre: `Avis ${i + 1}`,
			corps: '',
			lien: null,
			lue: true,
			urgente: false,
			cree_le,
		}));
	});
	await page.goto('/notifications');
	await expect(page.locator('.notif-row')).toHaveCount(instants.length);
}

/** Les sections dans l'ordre, chacune suivie des dates de ses alertes. */
const lues = (page: Page) => page.locator('h2.section-title, .date-notif').allTextContents();

test('trois sections, au jour de Paris', async ({ page }) => {
	//  Le 27 à 00:10 à Paris.
	await ouvrir(page, '2026-12-26T23:10:00Z', [
		'2026-12-26T23:05:00Z', // 00:05, le 27
		'2026-12-26T22:50:00Z', // 23:50, vingt minutes plus tôt : la veille
		'2026-12-25T23:01:00Z', // 00:01, le 26
		'2026-12-25T22:59:00Z', // 23:59, le 25
	]);
	expect(await lues(page)).toEqual([
		"Aujourd'hui",
		'00:05',
		'Hier',
		'23:50',
		'00:01',
		'Plus anciennes',
		'25/12/2026',
	]);
});

for (const [nom, maintenant, hier, avant] of [
	//  Le 25 octobre 2026 dure 25 heures ; le 29 mars, 23.
	['l’heure d’hiver', '2026-10-25T22:55:00Z', '2026-10-23T22:05:00Z', '2026-10-23T21:55:00Z'],
	['l’heure d’été', '2026-03-29T21:55:00Z', '2026-03-27T23:05:00Z', '2026-03-27T22:55:00Z'],
]) {
	test(`le jour du passage à ${nom}, la veille reste la veille`, async ({ page }) => {
		await ouvrir(page, maintenant, [hier, avant]);
		const [premier, heure, second] = await lues(page);
		expect([premier, heure, second]).toEqual(['Hier', '00:05', 'Plus anciennes']);
	});
}

test('un appareil dont l’horloge retarde garde sous « Aujourd’hui » ce qui vient d’arriver', async ({
	page,
}) => {
	//  23:59 pour l'appareil, 00:00:30 pour le serveur.
	await ouvrir(page, '2026-12-26T22:59:00Z', ['2026-12-26T23:00:30Z']);
	expect(await lues(page)).toEqual(["Aujourd'hui", '00:00']);
});

test('le fil dit le même jour que la page', async ({ page }) => {
	await page.clock.setFixedTime(new Date('2026-12-26T23:10:00Z'));
	const element = (id: string, date: string) => ({
		id,
		type: 'evenement',
		date,
		cree_le: date,
		titre: id,
		badges: [],
		etiquettes: [],
		icon: '',
		meta: {},
		registre: 'fil',
	});
	const items = [element('a', '2026-12-26T23:05:00Z'), element('b', '2026-12-26T22:50:00Z')];
	await ouvrirFilSimule(page, { items, sante: {}, delai_recent_jours: 30 }, 2);
	await expect(page.locator('.flux-day-label')).toHaveText(["Aujourd'hui", 'Hier']);
});
