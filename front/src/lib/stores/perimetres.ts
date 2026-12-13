/**
 * Arborescence des périmètres — chargée une fois, partagée partout.
 *
 * Le front portait sa propre table de libellés (`PERIMETRE_LABELS` dans
 * `lib/utils.ts`), arrêtée à `bat:4` quand l'API allait jusqu'à `bat:9`. Elle
 * vient maintenant de la base, où l'administration l'édite.
 *
 * Ce module est le SEUL à connaître l'API des périmètres. Le rendu, lui, vit dans
 * `lib/perimetres.ts`, qui n'importe rien : c'est ce qui permet à
 * `perimetreLabel()` de rester synchrone au milieu d'un gabarit.
 */
import { writable } from 'svelte/store';
import { perimetres as perimetresApi } from '#lib/api/index.ts';
import { definirPerimetres, type Perimetre } from '#lib/perimetres/index.ts';
import { chargeUneFois } from '#lib/stores/charge-une-fois.ts';

export const perimetresStore = writable<Perimetre[]>([]);

const magasin = chargeUneFois(
	() => perimetresApi.list(),
	(liste: Perimetre[]) => {
		definirPerimetres(liste);
		perimetresStore.set(liste);
	},
);

/**
 * Charge l'arborescence si elle ne l'est pas déjà ; les appels concurrents
 * partagent la même promesse (`chargeUneFois`).
 *
 * Un échec n'est pas propagé : sans arborescence, `perimetreLabel()` retombe sur
 * son libellé calculé et l'application reste utilisable. C'est un affichage, pas
 * une décision d'accès — celles-ci se prennent côté serveur, où l'arbre illisible
 * refuse au lieu d'élargir.
 */
export const chargerPerimetres = magasin.charger;

/**
 * Relit l'arborescence — l'écran d'administration, au montage et après chaque écriture.
 *
 * ⚠️ PROPAGE son échec (#3455, récidive de #816) : il l'avalait, et l'onglet
 * annonçait « Aucun périmètre » en invitant à recréer ce qui existe.
 */
export const rechargerPerimetres: () => Promise<Perimetre[]> = magasin.recharger;
