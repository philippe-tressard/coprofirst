/**
 * **L'ordre et le pliage du parc « Badges & TC »** — ce que `BadgesCopropriete` montre, et que
 * `TableParcAcces` rend.
 *
 * Classée par porteur — l'ordre d'arrivée —, la liste se plie : une ligne par porteur, ses
 * badges et ses télécommandes dessous, d'un seul tenant (31/12/2026). Classée par une autre
 * colonne, elle se lit en entier : « les derniers modifiés » ou « les places dans l'ordre »
 * n'ont pas de réponse porteur par porteur.
 */
import type { AccesAdmin } from '#lib/api/index.ts';
import type { ColonneParc } from '#lib/types-acces.ts';

/** Le type est porté par la LIGNE : on cherche un code sans savoir de quel objet il s'agit. */
export type LigneParc = AccesAdmin & { type: string };

/** Un porteur et ce qu'il détient ; `cle: null` = la liste entière, que rien ne plie. Le nom
 *  se lit, la clé reconnaît : deux homonymes ont le même nom. */
export interface GroupeParc {
	cle: string | null;
	nom: string;
	lignes: LigneParc[];
}

/** Ni lot, ni détenteur, ni prestataire : personne à nommer. */
const sansPorteur = (a: AccesAdmin) => !a.lot_id && !a.porteur_id && !a.prestataire_id;

/** Celui-là attend en stock — perdu ou suspendu, il n'y est pas. */
export const enStock = (a: AccesAdmin) => sansPorteur(a) && a.statut === 'actif';

/**  La valeur comparée pour une ligne, hors « Porteur ».
 *
 *   ⚠️ L'accès se trie sur les CODES, pas sur le libellé : le libellé dépend de l'arbre, qui
 *   peut n'être pas encore chargé — l'ordre changerait alors sous les yeux. */
function cle(a: LigneParc, colonne: ColonneParc): string {
	if (colonne === 'type') return a.type ?? '';
	if (colonne === 'lot') return a.lot_libelle ?? '';
	if (colonne === 'acces') return (a.perimetre_cible ?? []).join(' ');
	if (colonne === 'statut') return a.statut ?? '';
	//  Un instant ISO se range comme une chaîne ; jamais modifié = vide, en tête.
	if (colonne === 'modifie') return a.modifie_le ?? '';
	return a.code ?? '';
}

/**
 * PURE. Les lignes dans l'ordre d'une colonne.
 *
 * 🔴 « Porteur » classe sur le NOM DE FAMILLE, pas sur la chaîne affichée : `porteur_nom` vaut
 * « Alain FAURE », et trier dessus rangeait Alain à la lettre A (15/09/2026). Le RANG vient du
 * serveur (`porteur_rang`, #2522) : l'app iOS classe de même sans recomposer la règle. Un badge
 * sans personne à nommer reste à la fin dans les deux sens.
 * 🔴 Ce test lisait `porteur_id` (qui l'a en main) : trié, tout badge posé sur un lot retombait
 * dans l'ordre des codes (16/12/2026).
 *
 * Ailleurs, `localeCompare` avec `sensitivity` pour que « Ébert » se range après « Dupont », et
 * `numeric` pour que la place 2 passe avant la 10 (#3975).
 */
export function trierParc(
	lignes: readonly LigneParc[],
	colonne: ColonneParc,
	croissant: boolean,
): LigneParc[] {
	const ordre = croissant ? 1 : -1;
	return [...lignes].sort((x, y) => {
		if (colonne === 'porteur') {
			if (sansPorteur(x) !== sansPorteur(y)) return sansPorteur(x) ? 1 : -1;
			return ordre * (x.porteur_rang - y.porteur_rang);
		}
		return (
			ordre *
			cle(x, colonne).localeCompare(cle(y, colonne), 'fr', { sensitivity: 'base', numeric: true })
		);
	});
}

/**
 * PURE. Les lignes DÉJÀ TRIÉES, rangées sous leur porteur quand c'est lui qui les classe. La clé
 * SERVIE fait le groupe (`porteur_cle`, #4424), jamais le nom : deux homonymes ont chacun leur
 * ligne. Deux conjoints sur un lot et l'un d'eux seul sur un autre sont deux porteurs.
 */
export function grouperParc(lignes: LigneParc[], colonne: ColonneParc): GroupeParc[] {
	if (colonne !== 'porteur') return [{ cle: null, nom: '', lignes }];
	const parCle = new Map<string, LigneParc[]>();
	for (const ligne of lignes) {
		const deja = parCle.get(ligne.porteur_cle);
		if (deja) deja.push(ligne);
		else parCle.set(ligne.porteur_cle, [ligne]);
	}
	return [...parCle].map(([cle, siennes]) => ({
		cle,
		nom: siennes[0].porteur_nom,
		lignes: siennes,
	}));
}
