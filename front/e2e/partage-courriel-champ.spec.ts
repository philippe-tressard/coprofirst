/*
 *  **« L'envoyer par courriel » demande l'adresse** (03/10/2026, signalé à
 *  l'écran : « envoyé par mail ne demande pas l'email »).
 *
 *  Le clic remplace le bouton par le champ ; le bouton quitte alors le DOM AVANT
 *  que l'événement n'atteigne `clicDehors` (fenêtre), qui ne le retrouvait plus
 *  dans la bulle et la FERMAIT. Le champ n'apparaissait jamais.
 */
import { attendreHydratation, expect, simulerApi, test } from './aides';

const AFFAIRE = {
	id: 8,
	numero: 'TK-124291',
	titre: 'Bruit nocturne',
	description: 'Musique tard le soir.',
	categorie: 'nuisance',
	statut: 'en_cours',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	perimetre_cible: ['résidence'],
	public_cible: null,
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	natures: ['activite'],
	cree_le: '2026-09-20T10:00:00',
	mis_a_jour_le: '2026-09-21T10:00:00',
};

const ANNONCE = {
	id: 3,
	titre: 'Vélo enfant',
	description: 'Bon état',
	type_annonce: 'don',
	statut: 'en_cours',
	categorie: 'divers',
	prix: null,
	negotiable: false,
	photos: [],
	perimetre_cible: [],
	public_cible: [],
	auteur_prenom: 'Jeanne',
	auteur_nom: 'MARTIN',
	auteur_affiche: 'Jeanne MARTIN',
	gratuit: true,
	auteur_email: null,
	est_auteur: false,
	archivee: false,
	cree_le: '2026-09-26T10:00:00',
};

/*  Le 🔗 d'une publication (ici une annonce) : depuis #3164, l'affaire a son menu
 *  « Partager », et le piège du `composedPath` vit dans les DEUX. */
test('« L’envoyer par courriel » ouvre le champ adresse et le garde ouvert', async ({
	page,
	context,
}) => {
	await context.grantPermissions(['clipboard-read', 'clipboard-write']).catch(() => {});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/annonces') return [ANNONCE];
	});
	await page.goto('/annonces');
	await attendreHydratation(page);
	await page
		.getByRole('button', { name: /Copier le lien/ })
		.first()
		.click();
	await page.getByRole('button', { name: /L’envoyer par courriel/ }).click();
	await expect(page.getByRole('textbox', { name: 'Adresse du destinataire' })).toBeVisible();
	await expect(page.getByRole('textbox', { name: 'Adresse du destinataire' })).toBeFocused();
});

test('menu « Partager » d’une affaire : « Envoyer par courriel » ouvre le champ', async ({
	page,
}) => {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets') return [AFFAIRE];
		if (chemin === '/api/tickets/8') return AFFAIRE;
	});
	await page.goto('/tickets');
	await attendreHydratation(page);
	await page.locator('.carte-liste').first().getByText(AFFAIRE.titre).click();
	await page.getByRole('button', { name: 'Partager le dossier' }).first().click();
	await page.getByRole('button', { name: 'Envoyer par courriel' }).click();
	await expect(page.getByRole('textbox', { name: 'Adresse du destinataire' })).toBeVisible();
	await expect(page.getByRole('textbox', { name: 'Adresse du destinataire' })).toBeFocused();
});
