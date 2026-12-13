/**
 *  L'assistant IA est-il disponible pour les formulaires ? — lu UNE fois,
 *  partagé par toutes les sections Description ouvertes (#985).
 *
 *  Chargé par `chargeUneFois` : les appels concurrents partagent la
 *  même promesse, et un échec n'est pas propagé — sans réponse, l'icône ✨ ne
 *  s'affiche pas, et le formulaire reste utilisable. C'est un confort
 *  d'affichage, pas une décision d'accès : celle-ci vit côté serveur.
 *
 *  🔴 Ne s'appelle QUE pour le conseil syndical et l'administration : la route
 *  refuse aux autres, et interroger pour recevoir un 403 serait une requête
 *  par formulaire ouvert, pour rien. L'appelant vérifie `$estModerateur` avant.
 */
import { writable } from 'svelte/store';
import { assistant as assistantApi } from '#lib/api/index.ts';
import { chargeUneFois } from '#lib/stores/charge-une-fois.ts';

export interface DisponibiliteAssistant {
	description: boolean;
}

/** `null` tant qu'on n'a pas demandé — ce n'est pas « indisponible ». */
export const assistantStore = writable<DisponibiliteAssistant | null>(null);

const magasin = chargeUneFois(
	() => assistantApi.disponible(),
	(d) => assistantStore.set(d),
	{
		//  Sans réponse, rien ne s'affiche : voir l'en-tête. L'échec est RETENU — une
		//  requête par section Description ouverte, pour rien, sinon.
		surEchec: () => assistantStore.set({ description: false }),
		retenirEchec: true,
	},
);

export const chargerAssistant = magasin.charger;

/** Après un enregistrement de l'administration : la disponibilité a pu changer. */
export function oublierAssistant(): void {
	magasin.oublier();
	assistantStore.set(null);
}
