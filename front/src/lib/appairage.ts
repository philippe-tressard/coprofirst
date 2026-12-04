//  L'appairage d'une TV par son code court (RFC 8628, #3182) — la règle de saisie du code.
//  La règle du serveur est `auth/appairage_ecran.normaliser_code_court` : huit lettres,
//  tiret, espaces et casse libres.

/**  Les lettres d'un code tel qu'il est saisi : `bcdf-ghjk` → `BCDFGHJK`. */
export function lettresDuCode(saisi: string): string {
	return saisi.toUpperCase().replace(/[^A-Z]/g, '');
}

/**  La longueur d'un code complet (`appairage_ecran.LONGUEUR_CODE`). */
export const LONGUEUR_CODE = 8;

/**  Le temps qu'un appareil met à venir chercher son accès : il interroge toutes les
 *   5 secondes (`appairage_ecran.INTERVALLE`). La liste se relit une fois après. */
export const RELECTURE_APRES_APPAIRAGE_MS = 8000;
