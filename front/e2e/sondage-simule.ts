/*
 *  Un sondage de la LISTE simulé (`GET /sondages`, `SondageRead`), et le clic au pointeur
 *  que ses tests de carte emploient (#3828, #3829) — écrits une fois pour les deux specs.
 */
import type { Locator, Page } from '@playwright/test';
import { expect } from './aides';

/** Une ligne de `GET /sondages`, ouverte, dont le compte simulé (`MEMBRE_CS`) est l'auteur. */
export function ligneSondage<T extends object>(sur: T) {
	return {
		id: 7,
		question: 'Faut-il repeindre le hall ?',
		description: null as string | null,
		cloture_le: '2027-04-30T10:00:00',
		cloture_forcee: false,
		resultats_publics: true,
		auteur_id: 1,
		cree_le: '2026-05-01T10:00:00',
		perimetre_cible: ['résidence'],
		public_cible: ['résidents'],
		nb_votants: 4,
		cloture: false,
		archivee: false,
		assiste_ia: false,
		...sur,
	};
}

/** Clique au pointeur, au centre de la zone : ce qui la RECOUVRE reçoit le clic — un
 *  `locator.click()` viserait l'élément lui-même et ne dirait rien de ce qui le couvre. */
export async function cliquerAuCentre(page: Page, zone: Locator) {
	const boite = await zone.boundingBox();
	expect(boite, 'la zone visée est affichée').not.toBeNull();
	await page.mouse.click(boite!.x + boite!.width / 2, boite!.y + boite!.height / 2);
}
