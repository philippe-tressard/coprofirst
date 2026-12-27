/**
 *  Attendre la fin de la frappe, et n'écouter que la DERNIÈRE réponse
 *  (`standards/15` §5) : la mécanique des recherches au serveur, écrite une fois.
 *  Une réponse lente à « fui » ne doit pas écraser celle de « fuite ».
 */

/** Le temps de finir un mot avant d'interroger le serveur. */
export const DELAI_FRAPPE_MS = 250;

export function dernierAppel() {
	let minuterie: ReturnType<typeof setTimeout> | undefined;
	let numero = 0;

	/** Oublie l'appel en attente ou en vol : sa réponse ne sera pas écoutée. */
	function annuler() {
		clearTimeout(minuterie);
		numero++;
	}

	function lancer<T>(
		appel: () => Promise<T>,
		reussi: (reponse: T) => void,
		echoue: (erreur: unknown) => void,
		delai = DELAI_FRAPPE_MS,
	) {
		annuler();
		const mien = numero;
		minuterie = setTimeout(async () => {
			try {
				const reponse = await appel();
				if (mien === numero) reussi(reponse);
			} catch (e) {
				if (mien === numero) echoue(e);
			}
		}, delai);
	}

	return { lancer, annuler };
}
