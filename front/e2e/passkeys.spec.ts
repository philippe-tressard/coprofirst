/*
 *  **Les passkeys** (#3775) — en ajouter une au Profil, la retirer, entrer avec.
 *
 *  Une passkey s'ajoute au mot de passe, qui reste valable ; rien n'oblige à en créer
 *  une. Ce test tient ce que l'écran MONTRE et ce qui PART : l'ajout redemande le mot de
 *  passe et envoie la réponse de l'appareil telle quelle, le retrait prévient que les
 *  autres appareils seront déconnectés, la connexion n'envoie aucune adresse, et un geste
 *  annulé sur l'appareil ne s'affiche pas comme une erreur.
 *
 *  L'appareil est simulé (`navigator.credentials`) : ce que le serveur VÉRIFIE de sa
 *  réponse — défi, origine, signature — est éprouvé par `api/tests/test_passkeys.py`,
 *  avec de vraies réponses WebAuthn.
 */
import type { Page } from '@playwright/test';
import type { Passkey } from '../src/lib/api/passkeys';
import { attendreHydratation, expect, MEMBRE_CS, test } from './aides';
import { simulerRessource } from './ressource-simulee';

const TELEPHONE: Passkey = {
	id: 4,
	nom: 'Mon téléphone',
	cree_le: '2026-12-01T18:00:00',
	utilisee_le: '2026-12-19T08:30:00',
};
const DEFI = {
	rp: { id: '127.0.0.1', name: 'Résidence' },
	user: { id: 'cGFzc2tleQ', name: 'compte', displayName: 'Compte' },
	challenge: 'ZGVmaQ',
	rpId: '127.0.0.1',
	pubKeyCredParams: [{ type: 'public-key', alg: -7 }],
	userVerification: 'required',
};
/**  Ce que l'appareil simulé rend : le site le transmet sans y toucher. */
const REPONSE = { id: 'cle-de-l-appareil', type: 'public-key', response: { signature: 'c2ln' } };

type Appareil = 'present' | 'annule' | 'autre-adresse' | 'absent';

/**  Pose l'appareil AVANT le chargement : présent, qui annule, ou navigateur sans passkeys. */
async function poserAppareil(page: Page, appareil: Appareil) {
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

/**  L'API des passkeys, simulée : rend `liste()` aux lectures et note les écritures. */
const simulerPasskeys = (page: Page, liste: () => Passkey[] = () => []) =>
	simulerRessource(page, '/api/auth/passkeys', liste, ({ methode, chemin }, route) => {
		if (methode === 'DELETE') return route.fulfill({ status: 204, body: '' });
		if (chemin.endsWith('/defi')) return route.fulfill({ status: 200, json: DEFI });
		return chemin.endsWith('/connexion')
			? route.fulfill({ status: 200, json: MEMBRE_CS })
			: route.fulfill({ status: 201, json: { ...TELEPHONE, id: 5, utilisee_le: null } });
	});

const carte = (page: Page) =>
	page.locator('section', { has: page.getByRole('heading', { name: 'Passkeys' }) });

test('une passkey s’ajoute avec le mot de passe, et la réponse de l’appareil part telle quelle', async ({
	page,
}) => {
	await poserAppareil(page, 'present');
	const ecritures = await simulerPasskeys(page);
	await page.goto('/profil');
	await attendreHydratation(page);
	await expect(carte(page).getByText('Aucune passkey pour le moment.')).toBeVisible();
	await expect(carte(page).getByText(/rien ne vous oblige à en créer une/)).toBeVisible();

	await carte(page).getByRole('button', { name: 'Ajouter une passkey' }).click();
	const enregistrer = carte(page).getByRole('button', { name: 'Enregistrer' });
	await carte(page)
		.getByLabel(/Nom de la passkey/)
		.fill(' Mon téléphone ');
	await expect(enregistrer).toBeDisabled();
	await carte(page).locator('#passkey-mot-de-passe').fill('Mot-De-Passe-2026');
	await enregistrer.click();

	await expect(page.getByText(/« Mon téléphone » est enregistrée/)).toBeVisible();
	await expect(carte(page).getByText('Pas encore utilisée')).toBeVisible();
	expect(ecritures).toEqual([
		{
			methode: 'POST',
			chemin: '/api/auth/passkeys/defi',
			corps: { mot_de_passe: 'Mot-De-Passe-2026' },
		},
		{
			methode: 'POST',
			chemin: '/api/auth/passkeys',
			corps: { nom: 'Mon téléphone', reponse: REPONSE },
		},
	]);
});

test('un geste annulé sur l’appareil n’enregistre rien, et l’écran le dit', async ({ page }) => {
	await poserAppareil(page, 'annule');
	const ecritures = await simulerPasskeys(page);
	await page.goto('/profil');
	await attendreHydratation(page);

	await carte(page).getByRole('button', { name: 'Ajouter une passkey' }).click();
	await carte(page)
		.getByLabel(/Nom de la passkey/)
		.fill('Ordinateur');
	await carte(page).locator('#passkey-mot-de-passe').fill('Mot-De-Passe-2026');
	await carte(page).getByRole('button', { name: 'Enregistrer' }).click();

	await expect(page.getByText(/Le geste a été annulé sur l’appareil/)).toBeVisible();
	expect(ecritures.map((e) => e.chemin)).toEqual(['/api/auth/passkeys/defi']);
});

test('une passkey se retire après une confirmation qui annonce la déconnexion des autres appareils', async ({
	page,
}) => {
	await poserAppareil(page, 'present');
	let liste = [TELEPHONE];
	const ecritures = await simulerPasskeys(page, () => liste);
	await page.goto('/profil');
	await attendreHydratation(page);
	await expect(carte(page).getByText('Mon téléphone')).toBeVisible();
	await expect(carte(page).getByText(/Dernière connexion :/)).toBeVisible();

	liste = [];
	await carte(page).getByRole('button', { name: 'Retirer la passkey Mon téléphone' }).click();
	const boite = page.getByRole('dialog');
	await expect(boite.getByText(/Vos autres appareils seront déconnectés/)).toBeVisible();
	await expect(
		boite.getByText(/vos TV et montres devront être appairées de nouveau/),
	).toBeVisible();
	await expect(boite.getByText(/Votre mot de passe reste valable/)).toBeVisible();
	await boite.getByRole('button', { name: 'Retirer' }).click();

	await expect(carte(page).getByText('Aucune passkey pour le moment.')).toBeVisible();
	expect(ecritures).toEqual([{ methode: 'DELETE', chemin: '/api/auth/passkeys/4', corps: null }]);
});

test('sans passkeys dans le navigateur, le Profil le dit et la connexion ne les offre pas', async ({
	page,
}) => {
	await poserAppareil(page, 'absent');
	await simulerPasskeys(page, () => [TELEPHONE]);
	await page.goto('/profil');
	await attendreHydratation(page);
	//  La liste reste : on peut toujours retirer.
	await expect(carte(page).getByText('Mon téléphone')).toBeVisible();
	await expect(carte(page).getByText(/Ce navigateur ne propose pas les passkeys/)).toBeVisible();
	await expect(carte(page).getByRole('button', { name: 'Ajouter une passkey' })).toHaveCount(0);

	await page.goto('/auth/connexion');
	await attendreHydratation(page);
	await expect(page.getByRole('button', { name: 'Se connecter', exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Se connecter avec une passkey' })).toHaveCount(0);
});

test('entrer par passkey n’envoie aucune adresse, et mène où mène le mot de passe', async ({
	page,
}) => {
	await poserAppareil(page, 'present');
	const ecritures = await simulerPasskeys(page);
	await page.goto('/auth/connexion');
	await attendreHydratation(page);
	//  Le mot de passe reste offert, et premier.
	await expect(page.getByRole('button', { name: 'Se connecter', exact: true })).toBeVisible();

	await page.getByRole('button', { name: 'Se connecter avec une passkey' }).click();

	await expect(page).not.toHaveURL(/\/auth\/connexion/);
	expect(ecritures).toEqual([
		{ methode: 'POST', chemin: '/api/auth/passkeys/connexion/defi', corps: null },
		{ methode: 'POST', chemin: '/api/auth/passkeys/connexion', corps: { reponse: REPONSE } },
	]);
});

test('une fenêtre de passkey fermée à la connexion ne s’affiche pas comme une erreur', async ({
	page,
}) => {
	await poserAppareil(page, 'annule');
	const ecritures = await simulerPasskeys(page);
	await page.goto('/auth/connexion');
	await attendreHydratation(page);

	const bouton = page.getByRole('button', { name: 'Se connecter avec une passkey' });
	await bouton.click();

	await expect(bouton).toBeEnabled();
	await expect(page.locator('.alert-error')).toHaveCount(0);
	await expect(page).toHaveURL(/\/auth\/connexion/);
	expect(ecritures.map((e) => e.chemin)).toEqual(['/api/auth/passkeys/connexion/defi']);
});

test('ouvert à une autre adresse que celle du site, le refus du navigateur se dit', async ({
	page,
}) => {
	await poserAppareil(page, 'autre-adresse');
	await simulerPasskeys(page);
	await page.goto('/auth/connexion');
	await attendreHydratation(page);

	await page.getByRole('button', { name: 'Se connecter avec une passkey' }).click();

	await expect(page.locator('.alert-error')).toContainText(
		'Ce navigateur refuse les passkeys à cette adresse',
	);
});
