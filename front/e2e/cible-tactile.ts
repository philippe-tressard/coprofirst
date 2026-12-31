/**
 *  La seule mesure d'une cible tactile : 44 × 44 px au doigt (`standards/11` §10, #4451).
 *
 *  🔴 Le 31/12/2026, `recherche-fil.spec.ts` a lu 43,99997 pour un bouton de 44 px et fait
 *  tomber une PR qui ne touchait pas l'écran. `boundingBox()` rend un flottant : la
 *  position d'un élément dans la page suffit à en déplacer les dernières décimales.
 *
 *  **La tolérance est d'un demi-pixel** : bien plus qu'une erreur d'arrondi, moins que le
 *  plus petit écart qu'une règle de style puisse écrire en pixels entiers. 43 px reste
 *  refusé — `cible-tactile.spec.ts` l'éprouve.
 *
 *  Le pendant à la souris (« la règle tactile ne déborde pas sur le bureau ») prend la
 *  même tolérance, dans l'autre sens : 43,99997 y est une cible de 44, donc une faute.
 *
 *  🔒 `npm run lint:cible-tactile` refuse une comparaison à 44 écrite ailleurs.
 */
import { expect } from './aides';

const CIBLE = 44;
const TOLERANCE = 0.5;

/** Ce que rend `boundingBox()` ; `null` quand l'élément n'est pas rendu. */
type Boite = { width: number; height: number } | null | undefined;

function rendue(boite: Boite, nom: string) {
	expect(boite, `${nom} : pas rendu, rien à mesurer`).toBeTruthy();
	return boite!;
}

/** Au doigt : la hauteur atteint 44 px ; la largeur aussi, pour un bouton icône. */
export function attendreCibleTactile(boite: Boite, nom: string, { largeur = false } = {}) {
	const { width, height } = rendue(boite, nom);
	expect(height, `${nom} : hauteur de la cible tactile`).toBeGreaterThanOrEqual(CIBLE - TOLERANCE);
	if (largeur)
		expect(width, `${nom} : largeur de la cible tactile`).toBeGreaterThanOrEqual(CIBLE - TOLERANCE);
}

/** À la souris : la hauteur reste sous celle d'une cible tactile. */
export function attendreSousLaCibleTactile(boite: Boite, nom: string) {
	const { height } = rendue(boite, nom);
	expect(height, `${nom} : la règle tactile déborde sur le bureau`).toBeLessThan(CIBLE - TOLERANCE);
}
