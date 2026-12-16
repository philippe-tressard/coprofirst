/*
 *  **Une section d'écran, lue par son intitulé** — écrit une fois (#3450).
 *
 *  Neuf specs recopiaient la même lecture : la `section.section-formulaire` dont
 *  l'intitulé (`.section-titre-texte`) porte un texte, ou la `section.annuaire-section`
 *  dont le titre porte un nom. Une copie diverge comme une autre — l'une prenait
 *  `.section-formulaire` sans la balise, l'autre le titre exact ou non —, et le
 *  balisage de `SectionFormulaire` qui change se corrige ici, pas dans neuf specs.
 *  🔒 `npm run lint:sections-e2e` refuse la copie suivante.
 */
import type { Locator, Page } from '@playwright/test';

/** La page d'un lieu de recherche : elle-même, ou celle d'un locator. */
const pageDe = (dans: Page | Locator): Page => ('page' in dans ? dans.page() : dans);

/**
 *  La section d'un formulaire (`SectionFormulaire`) dont l'intitulé contient
 *  `titre` — une expression pour l'exiger entier (`/^Équipement$/`). `dans` restreint
 *  la recherche à un formulaire.
 */
export function sectionFormulaire(dans: Page | Locator, titre: string | RegExp): Locator {
	return dans.locator('section.section-formulaire', {
		has: pageDe(dans).locator('.section-titre-texte', { hasText: titre }),
	});
}

/** La section de l'annuaire du conseil dont le titre est exactement `titre`. */
export function sectionAnnuaire(page: Page, titre: string): Locator {
	return page.locator('section.annuaire-section', {
		has: page.getByRole('heading', { name: titre, exact: true }),
	});
}
