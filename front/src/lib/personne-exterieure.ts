/**
 * La PERSONNE EXTÉRIEURE qui a en main un badge du lot (#3777, 20/12/2026) —
 * l'infirmière, le proche, l'artisan venu chez un résident : ni compte ni fiche du
 * carnet. « Aidant » est le compte d'une délégation (glossaire) : à l'écran,
 * « personne extérieure ».
 *
 * La saisie vit ici, une fois, pour les deux écrans qui la font : le conseil
 * (`FormulaireAcces`) et le copropriétaire du lot (`ConfierBadge`, Mes lots & accès).
 * Les règles — lot exigé, une main à la fois, fiche effacée quand le badge change de
 * mains — sont au serveur (`utils/acces_personne_exterieure`).
 */

import type { PersonneExterieure, PersonneExterieureSaisie } from '#lib/api/acces.ts';

/** Les longueurs du serveur (`models/acces.py`) : une fonction et un nom, pas un dossier. */
export const FONCTION_MAX = 80;
export const NOM_PERSONNE_MAX = 120;
export const TELEPHONE_MAX = 30;
export const COURRIEL_MAX = 254;

/** Des fonctions proposées à la saisie — une aide, jamais une liste fermée. */
export const FONCTIONS_SUGGEREES = [
	'Infirmier ou infirmière',
	'Aide à domicile',
	'Auxiliaire de vie',
	'Proche',
	'Artisan',
] as const;

export function personneVierge(): PersonneExterieureSaisie {
	return { fonction: '', nom: '', telephone: '', courriel: '' };
}

/** La saisie de la fiche servie — pour la corriger ; vierge si le lecteur ne la lit pas. */
export function saisieDePersonne(p: PersonneExterieure | null): PersonneExterieureSaisie {
	if (!p || p.masquee) return personneVierge();
	return {
		fonction: p.fonction,
		nom: p.nom,
		telephone: p.telephone ?? '',
		courriel: p.courriel ?? '',
	};
}

/** Il manque la fonction ou le nom : les deux seuls champs requis. */
export function personneIncomplete(p: PersonneExterieureSaisie): boolean {
	return !p.fonction.trim() || !p.nom.trim();
}
