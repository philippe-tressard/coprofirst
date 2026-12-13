/**
 * **La recherche et les filtres de l'annuaire des prestataires** — sortis de
 * `#lib/prestataires` le 13/12/2026 (#3334), qui passait les 500 lignes
 * (`standards/02` §6) : le vocabulaire y reste, la recherche vit ici. Lus par
 * `OngletPrestataires` et `FiltresPrestataires`.
 */
import { contientTousLesMots, replier } from '#lib/texte.ts';
import { stripHtml } from '#lib/utils.ts';
import { equipLabel } from '#lib/equipements.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import { typePrestataireLabel } from '#lib/prestataires.ts';

/**  Les filtres de l'annuaire — une chaîne vide : pas de filtre.
 *
 *   🔴 Le filtre par ÉQUIPEMENT a cédé la place à la recherche libre le
 *   28/09/2026 (demandé à l'écran) : douze pastilles sur une rangée qui défilait,
 *   pour une information que la recherche trouve aussi — « ascenseur » retrouve
 *   le prestataire dont c'est l'équipement (`texteCherchable`). */
export interface FiltresPrestataires {
	type: string;
	contrat: string;
	recherche: string;
}

export function filtresVides(): FiltresPrestataires {
	return { type: '', contrat: '', recherche: '' };
}

/**  Un filtre au moins est-il posé ? — « Aucun prestataire pour ces critères ». */
export function filtresActifs(f: FiltresPrestataires): boolean {
	return !!(f.type || f.contrat || f.recherche.trim());
}

/**  Ce qu'on cherche d'un prestataire : tout ce que sa carte montre — nom,
 *   catégorie, équipement, coordonnées, contacts, description —, déplié par
 *   `replier` (sans accents ni casse).
 *
 *   ⚠️ La règle vit ICI et non au serveur, à la différence des affaires :
 *   l'annuaire est chargé en entier et n'a ni suites ni messages à lire. Elle
 *   ne cherche donc que dans ce que l'écran a déjà reçu. */
export interface PrestataireCherchable {
	nom?: string | null;
	specialite?: string | null;
	type_prestataire?: string | null;
	telephone?: string | null;
	email?: string | null;
	adresse?: string | null;
	description?: string | null;
	contacts?:
		| {
				prenom?: string | null;
				nom?: string | null;
				fonction?: string | null;
				telephone?: string | null;
				email?: string | null;
		  }[]
		| null;
}

export function texteCherchable(p: PrestataireCherchable, t?: Traduire): string {
	const categorie = p.type_prestataire ? typePrestataireLabel(p.type_prestataire) : '';
	const morceaux = [
		p.nom,
		p.specialite ? equipLabel(p.specialite) : '',
		//  La catégorie dans les deux langues (#3334) : la carte la montre traduite
		//  (`CartePrestataire`), le français reste cherchable. L'équipement, donnée de la
		//  copropriété, s'affiche et se cherche dans sa langue.
		categorie,
		categorie && t ? t(categorie) : '',
		p.telephone,
		p.email,
		p.adresse,
		p.description ? stripHtml(p.description) : '',
		...(p.contacts ?? []).flatMap((c) => [c.prenom, c.nom, c.fonction, c.telephone, c.email]),
	];
	return replier(morceaux.filter(Boolean).join(' '));
}

/**  Tous les mots, n'importe où — `contientTousLesMots` (`#lib/texte`), appliqué
 *   à une fiche. Une recherche vide laisse tout passer. */
export function correspondRecherche(
	p: PrestataireCherchable,
	recherche: string,
	t?: Traduire,
): boolean {
	return contientTousLesMots(texteCherchable(p, t), recherche);
}

/**  Les prestataires qui passent les filtres. « Sous contrat » se lit sur les
 *   CONTRATS (actifs : l'API n'en sert pas d'autres), jamais sur la fiche. */
export function filtrerPrestataires<
	P extends PrestataireCherchable & { id: number; type_prestataire?: string | null },
>(
	prestataires: P[],
	contrats: { prestataire_id: number }[],
	f: FiltresPrestataires,
	t?: Traduire,
): P[] {
	const sousContrat = new Set(contrats.map((c) => c.prestataire_id));
	return prestataires.filter(
		(p) =>
			(!f.type || p.type_prestataire === f.type) &&
			(!f.contrat || (f.contrat === 'sous_contrat') === sousContrat.has(p.id)) &&
			correspondRecherche(p, f.recherche, t),
	);
}
