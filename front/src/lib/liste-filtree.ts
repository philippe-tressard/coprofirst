/**
 *  **Une liste que le SERVEUR filtre** (#4428) : un texte cherché, des critères, et
 *  l'état de sa lecture. Écrite une fois pour les courriels des dossiers et l'historique
 *  des envois ; l'attente de la frappe et la dernière réponse seule : `dernier-appel`.
 *
 *  La liste affichée RESTE pendant qu'on cherche : la vider à chaque frappe ferait sauter
 *  l'écran. `chargement` ne vaut donc que pour la première lecture.
 */
import { writable } from 'svelte/store';
import { DELAI_FRAPPE_MS, dernierAppel } from '#lib/dernier-appel.ts';
import { messageErreur } from '#lib/erreurs.ts';

export interface EtatListeFiltree<R> {
	/** `null` tant que rien n'a répondu, ou après un échec. */
	recu: R | null;
	chargement: boolean;
	erreur: string;
}

export function listeFiltree<C extends { q: string }, R>(
	lire: (criteres: C) => Promise<R>,
	repli: () => string,
) {
	const etat = writable<EtatListeFiltree<R>>({ recu: null, chargement: true, erreur: '' });
	const dernier = dernierAppel();
	let courants: C | undefined;

	function lancer(criteres: C, delai: number) {
		courants = criteres;
		dernier.lancer(
			() => lire(criteres),
			(recu) => etat.set({ recu, chargement: false, erreur: '' }),
			(e) => etat.set({ recu: null, chargement: false, erreur: messageErreur(e, repli()) }),
			delai,
		);
	}

	return {
		subscribe: etat.subscribe,
		/** On attend la fin d'une frappe ; une pastille choisie part tout de suite. */
		demander: (criteres: C) =>
			lancer(criteres, courants && courants.q !== criteres.q ? DELAI_FRAPPE_MS : 0),
		/** Relit la même demande — après un geste, ou au bouton de rafraîchissement. */
		recharger: () => {
			if (courants) lancer(courants, 0);
		},
		/** À la sortie de l'écran : une réponse en vol ne sera pas écoutée. */
		annuler: dernier.annuler,
	};
}

/** Les critères non vides en requête d'adresse, `?` compris — vide sans critère. */
export function requeteDe(criteres: Record<string, string>): string {
	const params = new URLSearchParams();
	for (const [cle, valeur] of Object.entries(criteres))
		if (valeur.trim()) params.set(cle, valeur.trim());
	const suite = params.toString();
	return suite ? `?${suite}` : '';
}
