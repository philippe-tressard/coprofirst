/**
 * Les ADRESSES des fiches du conseil (#3780) — écrites une fois, pour la recherche, les
 * deux fiches et leurs renvois de l'une à l'autre.
 *
 * Une fiche n'a pas de route à elle : elle vit dans l'onglet Espace CS › Fiches, désignée
 * par un paramètre (`?personne=12`, `?lot=34`, `?sans-compte=fichier-34` — une référence,
 * jamais un nom) — une adresse hors d'un onglet déclaré
 * rendrait une 404 (`ongletDepuisChemin`). Les FILTRES de la recherche restent dans
 * l'adresse pendant qu'on lit une fiche : « ‹ Retour » y ramène, telle qu'on l'a quittée.
 */
import type { FichePersonne, FicheSansCompte, MaFiche } from '#lib/api/index.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import { routeOnglet } from '#lib/routes-onglets.ts';

export type TypeFiche = 'personne' | 'lot' | 'sans-compte';

/** Une fiche désignée : le numéro d'un compte ou d'un lot, la référence d'une personne sans compte. */
export type FicheDesignee =
	{ type: 'personne' | 'lot'; id: number } | { type: 'sans-compte'; id: string };

/** Une section d'une fiche — ce que le sommaire et la section elle-même lisent. */
export interface SectionDeFiche {
	code: string;
	titre: string;
	/** Combien de lignes elle porte — absent : une section qui ne se compte pas. */
	compte?: number;
}

/** Les premières sections de la fiche d'une personne, inscrite ou sans compte. */
export const sectionsDeLaPersonne = (
	fiche: Pick<FichePersonne | FicheSansCompte | MaFiche, 'lots' | 'baux'>,
	t: Traduire,
): SectionDeFiche[] => [
	{ code: 'identite', titre: t('Identité et contact') },
	{ code: 'lots', titre: t('Lots et liens'), compte: fiche.lots.length },
	{ code: 'baux', titre: t('Baux'), compte: fiche.baux.length },
];

const TYPES: readonly TypeFiche[] = ['personne', 'lot', 'sans-compte'];

/** Ce qu'on lit d'une adresse — celle de `$lieu.url` est en lecture seule. */
type Adresse = Pick<URL, 'pathname' | 'search'>;

/** La fiche que l'adresse désigne — `null` : la recherche. Un identifiant illisible aussi. */
export function ficheDemandee(params: Pick<URLSearchParams, 'get'>): FicheDesignee | null {
	const reference = params.get('sans-compte') ?? '';
	if (/^(bail|fichier)-\d+$/.test(reference)) return { type: 'sans-compte', id: reference };
	for (const type of ['personne', 'lot'] as const) {
		const id = Number(params.get(type));
		if (Number.isInteger(id) && id > 0) return { type, id };
	}
	return null;
}

function adresse(url: Adresse, fiche?: { type: TypeFiche; id: number | string }): string {
	const params = new URLSearchParams(url.search);
	for (const type of TYPES) params.delete(type);
	if (fiche) params.set(fiche.type, String(fiche.id));
	const suite = params.toString();
	return suite ? `${url.pathname}?${suite}` : url.pathname;
}

/** Vers une fiche, depuis l'adresse courante : les filtres de la recherche suivent. */
export const versFiche = (url: Adresse, type: TypeFiche, id: number | string): string =>
	adresse(url, { type, id });

/** Retour à la recherche, ses filtres tels qu'on les avait laissés. */
export const versRecherche = (url: Adresse): string => adresse(url);

/** L'adresse qu'on COPIE : la fiche seule, sans les filtres de celui qui la lisait. */
export const lienDeFiche = (type: TypeFiche, id: number | string): string =>
	`${routeOnglet('espace-cs', 'fiches')}?${type}=${id}`;

/** Le lot allumé sur le plan des lots (#3855) : la fiche y mène, chaque case ramène ici. */
export const lienDuPlan = (lotId: number): string =>
	`${routeOnglet('espace-cs', 'plan-lots')}?lot=${lotId}`;
