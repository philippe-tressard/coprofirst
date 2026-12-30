/**
 * Ce que la LISTE des baux montre et cherche (#4364) : le lieu de chaque lot, le bailleur à
 * nommer, les personnes qui répondent à la recherche. `#lib/bail` porte les règles d'un bail,
 * et le regroupement par personne (`parPersonne`) que ces fonctions reçoivent.
 */
import type { Bail, MonLot } from '#lib/api/index.ts';
import type { GroupeDeBaux } from '#lib/bail.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import { lotSitue } from '#lib/nom-lot.ts';
import { contientTousLesMots } from '#lib/texte.ts';

type Loue = Pick<Bail, 'bailleur_nom_affiche'>;

/**  Le nom situé de chaque lot, par identifiant — lu une fois pour toute la liste. */
export function lieuxDesLots(
	lots: readonly Pick<MonLot, 'id' | 'batiment_situation' | 'nom_du_lot'>[],
): Map<number, string> {
	return new Map(lots.map((l) => [l.id, lotSitue(l.batiment_situation, l.nom_du_lot)]));
}

/**  Les bailleurs de ces baux, chacun une fois ; `''` pour celui que personne ne connaît. */
export function bailleursDe(baux: readonly Loue[]): string[] {
	return [...new Set(baux.map((b) => b.bailleur_nom_affiche ?? ''))];
}

/**  Le ou les bailleurs en une phrase. Un nom qui manque se DIT : une ligne vide se lirait
 *   comme un oubli de l'écran. */
export function phraseBailleur(baux: readonly Loue[], t: Traduire): string {
	const noms = bailleursDe(baux).filter(Boolean);
	if (!noms.length) return t('Bailleur non renseigné');
	return noms.length === 1
		? t('Bailleur : {nom}', { nom: noms[0] })
		: t('Bailleurs : {noms}', { noms: noms.join(', ') });
}

/**
 * Les personnes qui répondent à la recherche, chacune avec TOUS ses lots : n'en garder que le
 * lot trouvé ferait croire qu'elle n'en loue qu'un. Un téléphone se cherche comme il est écrit
 * ou d'un seul tenant.
 */
export function chercherPersonnes(
	groupes: GroupeDeBaux<Bail>[],
	lieux: ReadonlyMap<number, string>,
	recherche: string,
): GroupeDeBaux<Bail>[] {
	if (!recherche.trim()) return groupes;
	return groupes.filter(({ baux }) =>
		contientTousLesMots(
			baux.flatMap((b) => [
				b.locataire_nom_affiche,
				b.bailleur_nom_affiche,
				lieux.get(b.lot_id),
				b.locataire_email,
				b.locataire_telephone,
				b.locataire_telephone?.replace(/\D/g, ''),
			]),
			recherche,
		),
	);
}
