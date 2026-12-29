/*
 *  **Une entreprise intervient aussi hors du bâti** (#4344, 29/12/2026).
 *
 *  « Accès & accueil » et « Nuisance & propreté » admettent un intervenant, mais
 *  n'entrent pas au carnet d'entretien : l'Équipement y reste éteint. Les deux
 *  sections se décidaient ensemble ; une charge qui les confondrait encore
 *  perdrait le prestataire choisi sans un mot.
 */
import { enregistrer, ouvrirNouvelleAffaire, retenirLesEnvois } from './affaire-neuve';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { sectionFormulaire } from './sections';

const PRESTATAIRES = [{ id: 3, nom: 'Plomberie Témoin', specialite: null, actif: true }];

const DOSSIER = {
	id: 62,
	numero: 'TK-A00062',
	titre: 'Étiquettes de boîte aux lettres',
	description: 'À refaire.',
	categorie: 'nuisance',
	statut: 'ouvert',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	perimetre_cible: ['résidence'],
	public_cible: [],
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	natures: ['activite'],
	peut_repondre: true,
	peut_changer_etat: true,
	peut_changer_prestataires: true,
	prestataire_ids: [],
	cree_le: '2026-12-20T10:00:00',
	mis_a_jour_le: '2026-12-20T10:00:00',
};

//  La liste reste vide : le dossier créé y entrerait deux fois sous le même id.
const servir = (chemin: string) => {
	if (chemin === '/api/prestataires') return PRESTATAIRES;
	if (chemin === '/api/tickets/62') return DOSSIER;
};

for (const nature of [/Interphone, boîte aux lettres/, /Bruit, odeurs, stationnement/]) {
	test(`${nature.source} : l'intervenant se choisit et part, l'équipement reste éteint`, async ({
		page,
	}) => {
		const { formulaire, envois } = await ouvrirNouvelleAffaire(page, nature, {
			creee: DOSSIER,
			reponses: servir,
		});
		await formulaire.getByRole('textbox', { name: /^Titre/ }).fill('Étiquettes à refaire');
		await formulaire.getByRole('textbox', { name: /^Description/ }).fill('Deux noms à changer.');
		await expect(sectionFormulaire(page, 'Équipement')).toContainText('liseré doré');

		const intervenant = sectionFormulaire(page, 'Intervenant');
		await intervenant.locator('button.section-pliee').click();
		await intervenant.locator('select').first().selectOption('3');

		expect(await enregistrer(page, formulaire, envois)).toMatchObject({
			prestataire_ids: [3],
			equipement: null,
		});
	});
}

test('une question n’a pas d’intervenant, et l’écran dit pourquoi', async ({ page }) => {
	await ouvrirNouvelleAffaire(page, /Information, procédure/, {
		creee: DOSSIER,
		reponses: servir,
	});
	await expect(sectionFormulaire(page, 'Intervenant')).toContainText(
		'Aucune entreprise n’intervient sur un dossier de cette catégorie.',
	);
});

test('corriger un dossier « Chez le prestataire » y désigne l’entreprise', async ({ page }) => {
	const affaire = { ...DOSSIER, categorie: 'acces_accueil', statut: 'chez_prestataire' };
	await simulerApi(page, (chemin) =>
		chemin === '/api/tickets/62' ? { ...affaire, peut_corriger: true } : servir(chemin),
	);
	await page.goto('/tickets/62');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Modifier', exact: true }).first().click();

	const intervenant = sectionFormulaire(page, 'Intervenant');
	await intervenant.locator('button.section-pliee').click();
	await intervenant.locator('select').first().selectOption('3');
	const envoi = page.waitForRequest(
		(r) => r.method() === 'PATCH' && r.url().endsWith('/api/tickets/62'),
	);
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	expect((await envoi).postDataJSON()).toMatchObject({ prestataire_ids: [3] });
});

test('une suite sur une nuisance désigne l’intervenant, sans parler d’équipement', async ({
	page,
}) => {
	await simulerApi(page, servir);
	const envois = await retenirLesEnvois(page, '/api/tickets/62/evolutions', 201, {
		id: 92,
		ticket_id: 62,
		type: 'etat',
		fichiers_urls: [],
	});
	await page.goto('/tickets/62');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Ajouter une suite' }).first().click();
	const formulaire = page.getByRole('group', { name: 'Ajouter une suite' });

	const intervenant = sectionFormulaire(page, 'Intervenant');
	await intervenant.locator('button.section-pliee').click();
	await intervenant.locator('select').first().selectOption('3');
	await formulaire.getByRole('textbox', { name: /Commentaire/ }).fill('Une entreprise passera.');
	await formulaire.getByRole('button', { name: 'Enregistrer' }).click();

	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0]).toMatchObject({ prestataire_ids: [3] });
	expect(envois[0]).not.toHaveProperty('equipement');
});
