/*
 *  **Ajouter une affaire datée à son agenda** (#3164, maquette H, 28/11/2026).
 *
 *  Le menu « Partager » d'une affaire porte « Ajouter à … » — l'agenda de l'appareil —
 *  et « Autre agenda… » quand l'affaire le SERT (`agenda_propose`) ; rien sinon. Les
 *  liens en ligne viennent du serveur (`GET /tickets/{id}/agenda`), jamais composés ici.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';

const DATEE = {
	id: 8,
	numero: 'TK-124291',
	titre: 'Coupure d’eau froide',
	description: 'Remplacement de la vanne.',
	categorie: 'maintenance',
	statut: 'en_cours',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	perimetre_cible: ['résidence'],
	public_cible: null,
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	natures: ['calendrier'],
	debut: '2027-01-14T08:00:00',
	fin: '2027-01-14T11:00:00',
	agenda_propose: true,
	cree_le: '2026-11-20T10:00:00',
	mis_a_jour_le: '2026-11-21T10:00:00',
};
const GOOGLE = 'https://calendar.google.com/calendar/render?action=TEMPLATE&text=essai';
const AGENDA = {
	titre: DATEE.titre,
	debut: DATEE.debut,
	fin: DATEE.fin,
	lieu: '',
	description: DATEE.description,
	lien: 'https://exemple.test/tickets/8',
	liens: {
		google: GOOGLE,
		outlook: 'https://outlook.live.com/calendar/0/action/compose?subject=essai',
		microsoft365: 'https://outlook.office.com/calendar/0/action/compose?subject=essai',
		yahoo: 'https://calendar.yahoo.com/?v=60&title=essai',
	},
};

async function ouvrirLeMenu(page: import('@playwright/test').Page, affaire: object) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets') return [affaire];
		if (chemin === '/api/tickets/8') return affaire;
		if (chemin === '/api/tickets/8/agenda') return AGENDA;
	});
	await page.goto('/tickets');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Partager l’affaire' }).first().click();
	return page.getByRole('dialog', { name: 'Partager cette affaire' });
}

test('affaire datée : l’agenda de l’appareil, puis les autres, par le serveur', async ({
	page,
}) => {
	const menu = await ouvrirLeMenu(page, DATEE);
	const defaut = menu.getByRole('link', { name: /^Ajouter à / });
	await expect(defaut).toBeVisible();
	//  L'agenda de l'appareil : le fichier (Apple, ordinateur) ou Google (Android).
	expect([`/api/tickets/8/agenda.ics`, GOOGLE]).toContain(await defaut.getAttribute('href'));

	await menu.getByRole('button', { name: 'Autre agenda…' }).click();
	await expect(menu.getByRole('link', { name: 'Outlook — Microsoft 365' })).toHaveAttribute(
		'href',
		AGENDA.liens.microsoft365,
	);
	await expect(menu.getByRole('link', { name: 'Yahoo Agenda' })).toHaveAttribute(
		'target',
		'_blank',
	);

	//  Échap ferme, et rend le focus à l'icône.
	await page.keyboard.press('Escape');
	await expect(menu).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Partager l’affaire' }).first()).toBeFocused();
});

test('affaire que le serveur ne propose pas : ni « Ajouter à », ni « Autre agenda »', async ({
	page,
}) => {
	const menu = await ouvrirLeMenu(page, { ...DATEE, agenda_propose: false });
	//  Cas zéro : le menu est bien ouvert, avec ses deux gestes de partage.
	await expect(menu.getByRole('button', { name: 'Copier le lien' })).toBeVisible();
	await expect(menu.getByRole('button', { name: 'Envoyer par courriel' })).toBeVisible();
	await expect(menu.getByRole('link', { name: /^Ajouter à / })).toHaveCount(0);
	await expect(menu.getByRole('button', { name: 'Autre agenda…' })).toHaveCount(0);
});

/*  Le CLIC, pas seulement l'adresse : le fichier est un lien de même origine, que le
 *  routeur de SvelteKit prendrait pour une page du site sans `rel="external"`. */
test('le fichier .ics se demande au serveur, hors du routeur du site', async ({ page }) => {
	const menu = await ouvrirLeMenu(page, DATEE);
	await page.route('**/api/tickets/8/agenda.ics', (route) =>
		route.fulfill({
			status: 200,
			contentType: 'text/calendar; charset=utf-8',
			body: 'BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n',
		}),
	);
	//  Il est l'agenda par défaut, ou dans « Autre agenda… » (Android : Google d'abord) —
	//  jamais aux deux : la liste dépliée, il y en a exactement un.
	await menu.getByRole('button', { name: 'Autre agenda…' }).click();
	const fichier = menu.locator('a[href$="/agenda.ics"]');
	await expect(fichier).toHaveCount(1);
	await expect(fichier).toHaveAttribute('rel', 'external');
	const demande = page.waitForRequest('**/api/tickets/8/agenda.ics');
	await fichier.click();
	expect((await demande).isNavigationRequest()).toBe(true);
});
