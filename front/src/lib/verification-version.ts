/**
 * **Chercher une nouvelle version sans crier à la première coupure** (27/12/2026).
 *
 * `MajDisponible` demande au navigateur de relire `/sw.js` toutes les 30 minutes et
 * à chaque retour sur l'onglet. Un ordinateur qui sort de veille repasse au premier
 * plan AVANT son réseau — et `navigator.onLine` dit déjà vrai : la lecture échoue,
 * la suivante réussit. Ce rejet n'avait pas de destinataire ; Admin › Télémétrie le
 * relevait comme une panne (« Script …/sw.js load failed », trois fois le 27/12,
 * hors de tout déploiement).
 *
 * Il ne se tait pas pour autant : un `sw.js` cassé fige les onglets ouverts sur leur
 * version, sans rien afficher (26/07/2026). `ECHECS_AVANT_SIGNALEMENT` échecs de
 * SUITE, l'onglet sous les yeux de quelqu'un, partent donc au journal des erreurs.
 * Un onglet caché ne compte pas : un ordinateur en veille se réveille toute la nuit
 * sans réseau.
 *
 * 🔒 `e2e/verification-version.spec.ts`.
 */
import { signalerErreur } from '#lib/telemetry.ts';

export const ECHECS_AVANT_SIGNALEMENT = 3;
export const PREFIXE_CODE_VERSION = 'version-non-verifiee';

/**
 * Rend la fonction qui vérifie. Sa promesse ne rejette jamais. `chercher` est la
 * lecture elle-même (`registration.update()`).
 */
export function verificateurDeVersion(chercher: () => Promise<unknown>): () => Promise<void> {
	let echecs = 0;
	return async () => {
		// Hors ligne, la lecture échoue sans rien apprendre.
		if (!navigator.onLine) return;
		try {
			await chercher();
			echecs = 0;
		} catch (e) {
			if (document.visibilityState === 'hidden') return;
			echecs += 1;
			// Le nom seul : il distingue un réseau coupé (`TypeError`) d'un refus (`SecurityError`).
			if (echecs === ECHECS_AVANT_SIGNALEMENT)
				signalerErreur(`${PREFIXE_CODE_VERSION}:${e instanceof Error ? e.name : typeof e}`);
		}
	};
}
