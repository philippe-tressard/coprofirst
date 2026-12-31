/**
 * **Attendre une réponse, mais pas indéfiniment** (#4408) — pour une question dont la
 * réponse AIDE un geste sans lui être nécessaire : le nom à écrire dans une annonce, le
 * rapprochement que l'enregistrement refait de toute façon. Un serveur qui accepte la
 * demande et ne répond plus laissait le bouton « Enregistrement… » sans fin.
 *
 * La demande n'est pas annulée : sa réponse, si elle vient, reste prise par qui l'a posée.
 */

/** Au-delà de la relance d'une lecture (2 s, `#lib/api/client`), qui répond souvent. */
export const ATTENTE_MAX_MS = 4000;

/** La réponse, ou `repli` si elle n'est pas arrivée à temps. Un échec reste un échec. */
export function attendreAuPlus<T>(reponse: Promise<T>, repli: T): Promise<T> {
	let minuteur: ReturnType<typeof setTimeout>;
	const delai = new Promise<T>((rendre) => {
		minuteur = setTimeout(() => rendre(repli), ATTENTE_MAX_MS);
	});
	return Promise.race([reponse, delai]).finally(() => clearTimeout(minuteur));
}
