/**
 *  La recherche dans le fil d'activité de l'accueil (#4429, 31/12/2026).
 *
 *  Le fil mêle deux familles de cartes, et chacune a UNE règle :
 *
 *  - une carte de dossier ou d'actualité (`meta.ticket_id`) suit le SERVEUR, la
 *    recherche de la page Dossiers (`#lib/recherche-affaires`) : lui seul lit les
 *    suites, les messages et les pièces jointes. La juger aussi sur son texte
 *    dirait deux choses du même dossier d'un écran à l'autre ;
 *  - toute autre carte (annonce, sondage, document…) se cherche dans ce qu'elle
 *    MONTRE, pliée puis dépliée (`contientTousLesMots`).
 *
 *  Les deux se jugent sur le terme auquel le serveur a répondu, jamais sur la
 *  frappe : la liste change en une fois, et non en deux temps.
 */
import type { CorrespondanceAffaire, FluxItem } from '#lib/api/index.ts';
import { classeDuFlux } from '#lib/flux.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import type { EtatRecherche } from '#lib/recherche-affaires.ts';
import { contientTousLesMots } from '#lib/texte.ts';
import { stripHtml } from '#lib/utils.ts';

/** Ce que le corps ou l'en-tête d'une carte lit dans `meta`, en texte. */
const TEXTES_META = [
	'evol_contenu',
	'evol_auteur',
	'description',
	'auteur',
	'perimetre_libelle',
	'lieu',
	'prestataire',
	'statut_libelle',
	'fichier_nom',
] as const;

const dossierDe = (item: FluxItem): number | null =>
	typeof item.meta?.ticket_id === 'number' ? item.meta.ticket_id : null;

/** Le texte qu'une carte montre — `pastilles` : ses badges, tels que l'écran les rend. */
export function textesDeLaCarte(item: FluxItem, pastilles: string[], t: Traduire): string[] {
	const meta = item.meta ?? {};
	return [
		item.titre,
		item.detail ?? '',
		classeDuFlux(item, t)?.libelle ?? '',
		...pastilles,
		...TEXTES_META.map((cle) => String(meta[cle] ?? '')),
		stripHtml(String(meta.full_html ?? '')),
	];
}

/** Une recherche a-t-elle répondu ? Un refus du serveur laisse le fil entier, et le dit. */
export const rechercheActive = (etat: EtatRecherche): boolean => etat.resultats !== null;

/** Les cartes trouvées, dans l'ordre du fil ; toutes, tant qu'aucune recherche n'a répondu. */
export function cartesTrouvees(
	items: FluxItem[],
	{ terme, resultats }: EtatRecherche,
	pastillesDe: (item: FluxItem) => string[],
	t: Traduire,
): FluxItem[] {
	if (!resultats) return items;
	const dossiers = new Set(resultats.map((r) => r.ticket_id));
	return items.filter((item) => {
		const dossier = dossierDe(item);
		return dossier !== null
			? dossiers.has(dossier)
			: contientTousLesMots(textesDeLaCarte(item, pastillesDe(item), t), terme);
	});
}

/** Ce qui a fait trouver le dossier d'une carte — « Trouvé dans une suite ». */
export function correspondanceDe(
	item: FluxItem,
	resultats: CorrespondanceAffaire[] | null,
): CorrespondanceAffaire | null {
	const dossier = dossierDe(item);
	if (!resultats || dossier === null) return null;
	return resultats.find((r) => r.ticket_id === dossier) ?? null;
}
