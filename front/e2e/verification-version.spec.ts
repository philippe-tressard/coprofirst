/*
 *  **Une vérification de version qui échoue ne passe pas pour une panne** (27/12/2026).
 *
 *  Admin › Télémétrie relevait « Script …/sw.js load failed » : le rejet de
 *  `registration.update()`, sans destinataire, au réveil d'un ordinateur dont le
 *  réseau n'était pas revenu. Un échec isolé se tait ; des échecs de suite se
 *  signalent, sinon un `sw.js` réellement cassé ne laisserait plus aucune trace.
 *
 *  Le service worker n'existe pas en `vite dev` : le module se joue dans la page, et
 *  l'exception de page qu'un rejet perdu lèverait fait échouer le `test` des aides.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, test } from './aides';
import { lotsEnvoyes, viderLaFile } from './mesure-audience';

/** Joue une suite de lectures — vrai : elle réussit — et rend les codes signalés. */
async function codesSignales(page: Page, lectures: boolean[], etat = 'visible') {
	const recus = await lotsEnvoyes(page);
	await page.goto('/auth/connexion');
	await attendreHydratation(page);
	await page.evaluate(
		async ({ lectures, etat }) => {
			const { verificateurDeVersion } = await import('/src/lib/verification-version.ts');
			const { signalerErreur } = await import('/src/lib/telemetry.ts');
			Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => etat });
			const suite = [...lectures];
			const verifier = verificateurDeVersion(() =>
				suite.shift()
					? Promise.resolve()
					: Promise.reject(new TypeError('Script https://exemple.test/sw.js load failed')),
			);
			for (let i = 0; i < lectures.length; i++) await verifier();
			//  Le témoin : sans lui, « rien reçu » ne se distinguerait pas de « rien envoyé ».
			signalerErreur('temoin');
		},
		{ lectures, etat },
	);
	await viderLaFile(page);
	const codes = () => recus.filter((e) => e.action === 'erreur').map((e) => e.detail);
	await expect.poll(codes).toContain('temoin');
	return codes().filter((c) => c !== 'temoin');
}

test('des échecs isolés, suivis d’une réussite, ne signalent rien', async ({ page }) => {
	expect(await codesSignales(page, [false, false, true, false, false])).toEqual([]);
});

test('trois échecs de suite se signalent, une seule fois', async ({ page }) => {
	expect(await codesSignales(page, [false, false, false, false, false])).toEqual([
		'version-non-verifiee:TypeError',
	]);
});

test('un onglet caché ne compte pas ses échecs', async ({ page }) => {
	expect(await codesSignales(page, [false, false, false, false], 'hidden')).toEqual([]);
});
