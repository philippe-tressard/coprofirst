/*
 *  **Supprimer son compte depuis le profil** (#2699).
 *
 *  Le même geste que l'app iOS (règle 5.1.1 v de l'App Store). Ce test tient ce
 *  que l'écran MONTRE et ce qui PART : les conséquences servies par l'API sont
 *  lues avant de confirmer, la confirmation exige le mot de passe, la charge
 *  porte le mot de passe et le motif, le compte effacé renvoie à la connexion, et une
 *  demande d'avant le 28/12/2026 se retire.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { simulerAnglais } from './anglais';

const CHEMIN = '/api/auth/demande-suppression';
const CONSEQUENCES = [
	'Votre compte et vos données personnelles sont effacés.',
	'Ce que vous avez écrit dans la vie collective reste, sans votre nom.',
];
const DEMANDE = {
	id: 4,
	statut: 'ouverte',
	cree_le: '2026-11-12T10:00:00',
	traitee_le: null,
	delai_annonce_jours: 30,
};

/** Ouvre le profil ; l'API simulée rend `etat()` à chaque lecture et note les écritures. */
async function ouvrirProfil(page: Page, etat: () => unknown) {
	const ecritures: { methode: string; corps: unknown }[] = [];
	await simulerApi(page);
	await page.route(
		(url) => url.pathname === CHEMIN,
		async (route) => {
			const requete = route.request();
			if (requete.method() === 'GET') {
				return route.fulfill({ status: 200, json: etat() });
			}
			ecritures.push({ methode: requete.method(), corps: requete.postDataJSON() });
			return requete.method() === 'POST'
				? route.fulfill({
						status: 201,
						json: { ...DEMANDE, statut: 'traitee', compte_efface: true },
					})
				: route.fulfill({ status: 204, body: '' });
		},
	);
	await page.goto('/profil');
	await attendreHydratation(page);
	return ecritures;
}

test('la suppression montre ses conséquences, exige le mot de passe et mène à la connexion', async ({
	page,
}) => {
	const ecritures = await ouvrirProfil(page, () => ({
		demande: null,
		delai_annonce_jours: 30,
		consequences: CONSEQUENCES,
		raisons: [{ code: 'vente', libelle: 'Vente' }],
	}));

	await page.getByRole('button', { name: 'Supprimer mon compte' }).click();
	for (const phrase of CONSEQUENCES) await expect(page.getByText(phrase)).toBeVisible();
	const confirmer = page.getByRole('button', { name: 'Supprimer définitivement mon compte' });
	await expect(confirmer).toBeDisabled();

	await page.getByLabel('Votre mot de passe, pour confirmer').fill('secret-du-titulaire');
	await page.getByLabel('Raison (facultatif)').selectOption('vente');
	await page.getByLabel('Commentaire (facultatif)').fill('Je déménage');
	await confirmer.click();

	await expect(page).toHaveURL(/\/auth\/connexion/);
	expect(ecritures).toEqual([
		{
			methode: 'POST',
			corps: {
				mot_de_passe: 'secret-du-titulaire',
				effacement_immediat: true,
				raison: 'vente',
				motif: 'Je déménage',
			},
		},
	]);
});

test('une demande en cours se retire', async ({ page }) => {
	let demande: typeof DEMANDE | null = DEMANDE;
	const ecritures = await ouvrirProfil(page, () => ({
		demande,
		delai_annonce_jours: 30,
		consequences: CONSEQUENCES,
	}));

	await expect(page.getByText(/Demande de suppression envoyée le/)).toBeVisible();
	demande = null;
	await page.getByRole('button', { name: 'Retirer ma demande' }).click();

	await expect(page.getByRole('button', { name: 'Supprimer mon compte' })).toBeVisible();
	expect(ecritures.map((e) => e.methode)).toEqual(['DELETE']);
});

test('les droits se lisent en anglais, avec la réserve ; en français, sans elle', async ({
	page,
}) => {
	const reserve = '.avis-traduction';
	await ouvrirProfil(page, () => ({ demande: null, delai_annonce_jours: 30, consequences: [] }));
	await expect(page.locator('.texte-droits')).toContainText('Conformément au RGPD');
	await expect(page.locator(reserve)).toHaveCount(0);

	await page.unrouteAll({ behavior: 'ignoreErrors' });
	await simulerAnglais(page, MEMBRE_CS);
	await page.goto('/profil');
	await attendreHydratation(page);
	await expect(page.locator('.texte-droits')).toContainText('Under the GDPR');
	await expect(page.locator('.texte-droits').getByRole('link')).toHaveAttribute(
		'href',
		'/politique-de-confidentialite',
	);
	await expect(page.locator(reserve)).toHaveCount(1);
});
