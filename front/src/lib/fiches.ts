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
/** Le compte qui dit avoir acheté ce lot : la vente s'ouvre, ses réponses reprises (#4130). */
export const ACHETEUR = 'acheteur';

/** Ce qu'on lit d'une adresse — celle de `$lieu.url` est en lecture seule. */
type Adresse = Pick<URL, 'pathname' | 'search'>;

/** La fiche que l'adresse désigne — `null` : la recherche. Un identifiant illisible aussi. */
export function ficheDemandee(params: Pick<URLSearchParams, 'get'>): FicheDesignee | null {
	const reference = params.get('sans-compte') ?? '';
	if (/^(bail|fichier)-\d+$/.test(reference)) return { type: 'sans-compte', id: reference };
	for (const type of ['personne', 'lot'] as const) {
		const id = entierDe(params, type);
		if (id) return { type, id };
	}
	return null;
}

function adresse(url: Adresse, fiche?: { type: TypeFiche; id: number | string }): string {
	const params = new URLSearchParams(url.search);
	for (const cle of [...TYPES, ACHETEUR]) params.delete(cle);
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

/** Ce compte dit avoir acheté ce lot : la fiche du lot, la vente déjà ouverte. */
export const lienDeVente = (compteId: number, lotId: number): string =>
	`${lienDeFiche('lot', lotId)}&${ACHETEUR}=${compteId}`;

export const acheteurDemande = (params: Pick<URLSearchParams, 'get'>): number | null =>
	entierDe(params, ACHETEUR);

/** Ce locataire dit être arrivé : le nouveau bail, lui et sa date déjà repris. */
export const lienDuBail = (compteId: number, lotId?: number): string =>
	`${routeOnglet('espace-cs', 'baux')}?locataire=${compteId}${lotId ? `&lot=${lotId}` : ''}`;

/** Un identifiant de l'adresse — `null` : absent, ou illisible. */
export function entierDe(params: Pick<URLSearchParams, 'get'>, cle: string): number | null {
	const id = Number(params.get(cle));
	return Number.isInteger(id) && id > 0 ? id : null;
}

/** Le lot allumé sur le plan des lots (#3855) : la fiche y mène, chaque case ramène ici. */
export const lienDuPlan = (lotId: number): string =>
	`${routeOnglet('espace-cs', 'plan-lots')}?lot=${lotId}`;
