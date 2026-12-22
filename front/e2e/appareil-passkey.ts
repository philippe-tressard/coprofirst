/*
 *  L'appareil d'une passkey, simulé (`navigator.credentials`) — pour les tests de navigateur
 *  des passkeys (#3775) : le Profil, la connexion, l'enregistrement obligatoire de
 *  l'administrateur. Ce que le serveur VÉRIFIE de sa réponse est éprouvé par
 *  `api/tests/test_passkeys.py`, avec de vraies réponses WebAuthn.
 */
import type { Page } from '@playwright/test';

export const DEFI = {
	rp: { id: '127.0.0.1', name: 'Résidence' },
	user: { id: 'cGFzc2tleQ', name: 'compte', displayName: 'Compte' },
	challenge: 'ZGVmaQ',
	rpId: '127.0.0.1',
	pubKeyCredParams: [{ type: 'public-key', alg: -7 }],
	userVerification: 'required',
};
/**  Ce que l'appareil simulé rend : le site le transmet sans y toucher. */
export const REPONSE = {
	id: 'cle-de-l-appareil',
	type: 'public-key',
	response: { signature: 'c2ln' },
};

export type Appareil = 'present' | 'annule' | 'autre-adresse' | 'absent';

/**  Pose l'appareil AVANT le chargement : présent, qui annule, ou navigateur sans passkeys. */
export async function poserAppareil(page: Page, appareil: Appareil) {
	await page.addInitScript(
		({ appareil, reponse }) => {
			if (appareil === 'absent') {
				Object.defineProperty(window, 'PublicKeyCredential', { value: undefined });
				return;
			}
			const refus = { annule: 'NotAllowedError', 'autre-adresse': 'SecurityError' } as const;
			const geste = () =>
				appareil === 'present'
					? Promise.resolve({ toJSON: () => reponse })
					: Promise.reject(new DOMException('Refus de l’appareil', refus[appareil]));
			//  Sans les conversions natives, le site emploie les siennes (`#lib/passkeys`).
			Object.defineProperty(window, 'PublicKeyCredential', { value: function () {} });
			Object.defineProperty(navigator, 'credentials', {
				value: { create: geste, get: geste },
			});
		},
		{ appareil, reponse: REPONSE },
	);
}
