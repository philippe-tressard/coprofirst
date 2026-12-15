/**
 * Une **liste lue depuis l'API**, avec son attente et son échec — les trois
 * ensemble, jamais l'un sans les autres.
 *
 * ## Pourquoi un module (#3459, 13/12/2026)
 *
 * La page d'administration tenait cinq listes de cette façon — comptes en
 * attente, commandes d'accès, demandes de modification de profil, demandes de
 * suppression de compte (#2699), utilisateurs —, chacune en trois variables et une
 * fonction de chargement aux mêmes quatre lignes. La page collait à son plafond de
 * 500 lignes, et chaque file de plus y ajoutait sa copie.
 *
 * ## Ce que l'écriture recopiée avait déjà coûté
 *
 * - les comptes en attente (#816) : un `try/finally` SANS `catch` — une session
 *   expirée ou un 500 rejetait la promesse dans le vide, la liste restait à `[]`,
 *   et l'écran annonçait « Aucun compte en attente ». Pas même un toast ;
 * - les utilisateurs (#1459) : le même `try/finally`, que `lint:catch-vide` ne
 *   pouvait pas voir faute de `catch` ;
 * - les demandes de profil : un `catch` vide, commenté « ignore » — la forme la
 *   plus explicite du défaut : l'échec était écrit, lu, et jeté.
 *
 * `essayer` (`#lib/chargement`) rend `[valeur, erreur]`, jamais l'un sans l'autre ;
 * ce module ne fait que le tenir avec son attente.
 *
 * ## Usage
 *
 * ```svelte
 * const comptes = listeChargee(() => adminApi.comptesEnAttenteEnrichis());
 * // …
 * <Onglet bind:comptes={$comptes.liste} comptesLoading={$comptes.chargement} … />
 * ```
 *
 * Le magasin est écrivable : un écran lié (`bind:`) retire de la liste ce qu'il
 * vient de traiter, sans la relire.
 *
 * ⚠️ Ce n'est pas `chargeUneFois` (`#lib/stores/charge-une-fois`) : celui-là sert une
 * donnée de RÉFÉRENCE partagée par tout le site, lue une fois ; une liste chargée
 * appartient à l'écran qui la crée, se relit à sa demande et montre son attente.
 */
import { writable, type Writable } from 'svelte/store';
import { essayer } from '#lib/chargement.ts';

interface EtatDeListe<T> {
	liste: T[];
	/** Vrai dès la création : la liste n'a pas encore été lue. */
	chargement: boolean;
	/** Non vide = on n'a PAS pu regarder. Distinct de « la liste est vide ». */
	erreur: string;
}

export function listeChargee<T>(
	lire: () => Promise<T[]>,
): Writable<EtatDeListe<T>> & { charger: () => Promise<void> } {
	const etat = writable<EtatDeListe<T>>({ liste: [], chargement: true, erreur: '' });
	async function charger() {
		etat.update((e) => ({ ...e, chargement: true }));
		const [liste, erreur] = await essayer(lire(), [] as T[]);
		etat.set({ liste, chargement: false, erreur });
	}
	return { ...etat, charger };
}
