/**
 * Un PASSAGE OBLIGÉ : un compte que l'API n'ouvre qu'après un geste, et l'écran qui y mène.
 *
 * Deux à ce jour, même forme côté serveur — un champ servi sur le compte, un refus 403
 * `detail.code` partout ailleurs, une table de routes admises :
 * - le mot de passe temporaire (#3019, `#lib/mot-de-passe-temporaire`) ;
 * - la passkey de l'administrateur inscrit après le lot 1b (#3775, `#lib/passkey-obligatoire`).
 *
 * L'écran suit le CHAMP (la connexion, le squelette `(app)`) ; le refus, s'il arrive quand
 * même — un onglet resté ouvert, une page montée avant que le compte soit lu —, y mène
 * aussi, par le client (`api/client.ts`).
 */

import { cheminCourant, estCibleInterne } from '#lib/redirection.ts';

/** Ce `detail` d'une réponse en erreur est-il le refus de ce motif ? */
export function estRefusDeMotif(detail: unknown, motif: string): boolean {
	return !!detail && typeof detail === 'object' && (detail as { code?: unknown }).code === motif;
}

/**
 * Mène à l'écran du passage, en gardant la destination : le `?next=` de la mire, ou la page
 * demandée. Après lui, on reprend où l'on allait (`destinationApresConnexion`). Une
 * navigation COMPLÈTE : ce que la page quittée avait chargé ne la suit pas.
 */
export function menerAuPassage(chemin: string): void {
	if (typeof window === 'undefined') return;
	const ici = window.location.pathname;
	if (ici === chemin) return;
	const destination = cheminCourant();
	const suite = ici.startsWith('/auth/')
		? window.location.search
		: estCibleInterne(destination)
			? `?next=${encodeURIComponent(destination)}`
			: '';
	window.location.assign(chemin + suite);
}
