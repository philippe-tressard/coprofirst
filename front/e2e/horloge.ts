/*
 *  **L'horloge des tests, et leur passage à une date avancée** (#3306, 10/12/2026).
 *
 *  ## Pourquoi
 *
 *  Un spec qui écrit ses données à une date figée (`'2026-11-09T…'`) sans fixer
 *  l'horloge du navigateur vieillit avec le calendrier : le jour où ses données
 *  franchissent un seuil d'âge de l'écran — trente jours avant les Archives
 *  (`#lib/archivage`), le plafond de chargement du tableau de bord, une échéance
 *  calculée à l'écran —, il échoue de lui-même. `echeance-gouttiere-fil` a ainsi
 *  bloqué toutes les PR le 09/12/2026, sur un lot qui n'y touchait pas : le rouge
 *  tombe des semaines plus tard, chez un autre.
 *
 *  ## Le passage à une date avancée
 *
 *  `E2E_AVANCE_JOURS=<n>` avance l'horloge de chaque page de n jours. Deux tranches
 *  de la CI jouent ainsi toute la suite, au bureau, deux ans plus tard
 *  (`.github/workflows/ci.yml`) : un spec qui dépend de l'âge de ses données y
 *  échoue dans la PR qui l'écrit. Le remède est dans le spec :
 *  `page.clock.setFixedTime(<le jour de ses données>)` dans un `test.beforeEach`,
 *  qui passe après cette fixture et l'emporte (`fil-rubriques-affaire.spec.ts`).
 *
 *  Un « maintenant » lu côté Node suit la même avance : `maintenant()`, ci-dessous.
 *
 *  Une valeur illisible est une ERREUR : l'ignorer jouerait à l'heure réelle, et
 *  le passage dirait vert sur ce qu'il n'a pas mesuré.
 */
import { test as base } from '@playwright/test';

/** Le décalage demandé, en jours ; `null` hors du passage à une date avancée. */
export function lireAvanceJours(valeur: string | undefined): number | null {
	if (valeur === undefined || valeur === '') return null;
	if (!/^[1-9][0-9]*$/.test(valeur)) {
		throw new Error(`E2E_AVANCE_JOURS doit être un nombre de jours positif, reçu « ${valeur} ».`);
	}
	return Number(valeur);
}

const AVANCE_JOURS = lireAvanceJours(process.env.E2E_AVANCE_JOURS);

/**
 * « Maintenant » tel que le voit le navigateur : l'heure réelle, avancée s'il le faut.
 * Un spec qui date ses données par rapport à l'instant présent (`il y a 3 jours`) ou
 * qui compare au jour de l'écran le lit ici, jamais par `Date.now()` ni `new Date()` :
 * l'heure de Node ne suit pas l'horloge avancée, et le spec mesurerait un écart
 * de deux ans au lieu de ce qu'il annonce.
 */
export function maintenant(): number {
	return Date.now() + (AVANCE_JOURS ?? 0) * 86_400_000;
}

/**
 * L'année de Paris de ce « maintenant », celle que l'écran affiche. `getFullYear()` lirait
 * celle du fuseau de Node — UTC en CI, en retard d'un an le 1er janvier jusqu'à une heure
 * du matin (#4462, 🔒 `npm run lint:dates`).
 * Pas `anneeDe()` de `#lib/date` : importer une valeur de `src/` casse la collecte des specs.
 */
export function anneeDeParis(): number {
	const format = new Intl.DateTimeFormat('en-CA', { year: 'numeric', timeZone: 'Europe/Paris' });
	return Number(format.format(maintenant()));
}

/**
 * Le `test` de base de `aides.ts` : l'horloge avancée, si elle est demandée.
 *
 * `avanceJours` est une option : un spec que TOUTE horloge simulée fausse, sans
 * rien de daté, s'en retire par `test.use({ avanceJours: null })`, avec sa raison
 * en commentaire (`garde-demarrage.spec.ts`).
 */
export const testAvecHorloge = base.extend<{ avanceJours: number | null; horlogeAvancee: void }>({
	avanceJours: [AVANCE_JOURS, { option: true }],
	horlogeAvancee: [
		async ({ page, avanceJours }, use) => {
			if (avanceJours !== null) await page.clock.setFixedTime(maintenant());
			await use();
		},
		{ auto: true },
	],
});
