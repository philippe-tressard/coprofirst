/*
 *  **La teinte d'un badge du fil est SERVIE** (#3325).
 *
 *  Le serveur traduit les badges du fil dans la langue du lecteur et calcule leur
 *  teinte (`utils/badges_fil`). Le site comparait le texte français (`badgeClass`) :
 *  « In progress » passait en bleu là où « En cours » était orange. On lit ici que la
 *  carte porte la teinte reçue, quel que soit le texte.
 *
 *  Données fictives.
 */
import type { FluxItem } from '../src/lib/api/types';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const element = (id: string, type: string, texte: string, teinte: string): FluxItem => ({
	id,
	type,
	date: '2026-12-13T09:00:00',
	cree_le: '2026-12-13T09:00:00',
	titre: `Carte ${id}`,
	badges: [texte],
	etiquettes: [{ texte, teinte }],
	icon: '',
	meta: {},
	registre: 'fil',
});

test('un badge servi en anglais garde la teinte que le serveur lui donne', async ({ page }) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/flux')
			return {
				items: [
					element('ev_1', 'evenement', 'In progress', 'badge-orange'),
					element('sond_2', 'sondage_clos', 'Closed', 'badge-gray'),
				],
				sante: {},
				delai_recent_jours: 30,
			};
	});
	await page.goto('/tableau-de-bord');
	await attendreHydratation(page);
	await expect(page.locator('.badge', { hasText: /^In progress$/ })).toHaveClass(
		/\bbadge-orange\b/,
	);
	await expect(page.locator('.badge', { hasText: /^Closed$/ })).toHaveClass(/\bbadge-gray\b/);
});
