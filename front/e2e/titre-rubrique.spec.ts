/**
 *  **« Titre » a deux sens, et l'anglais deux mots** (#3382, décision du 13/12/2026).
 *
 *  Le titre d'une affaire, d'une annonce ou d'un contrat se dit « Title » ; celui d'une
 *  rubrique ou d'une consigne — l'affiche du hall — « Heading ». Une seule clé « Titre »
 *  traduite « Heading » faisait dire « Heading » au formulaire d'une affaire. La clé de la
 *  rubrique porte désormais son contexte (`Titre|rubrique`, `#lib/i18n/contexte`), que le
 *  français ne montre jamais : ce spec juge le texte exact, un `/Titre/` laisserait passer
 *  un « Titre|rubrique » affiché tel quel.
 *
 *  🔒 `lint:catalogue` (`catalogue-contextes.mjs`) tient les fichiers où chaque clé sert.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';

const LANGUE_ANGLAISE = { langue: 'en', choix: 'en', langues: ['fr', 'en'], par_defaut: 'fr' };

async function simuler(page: Page, anglais: boolean) {
	await simulerApi(page, (chemin) => {
		if (!anglais) return undefined;
		if (chemin === '/api/langue') return LANGUE_ANGLAISE;
		if (chemin === '/api/auth/me') return { ...MEMBRE_CS, langue: 'en' };
		return undefined;
	});
}

/** L'intitulé de la section relié au champ, suivi de son étoile (« Titre*obligatoire »). */
const intitule = (page: Page, champ: string) =>
	page.locator(`label[for="${champ}"] .section-titre-texte`);

/** Le formulaire d'une affaire neuve, nature « Panne » choisie. */
async function nouvelleAffaire(page: Page, bouton: RegExp, nature: RegExp) {
	await page.goto('/tickets');
	await attendreHydratation(page);
	await page.getByRole('button', { name: bouton }).click();
	await page.getByText(nature).first().click();
	return page.locator('label.section-titre .section-titre-texte').first();
}

for (const [langue, affaire, affiche, bouton, nature] of [
	['anglais', 'Title', 'Heading', /New case/, /Lift, heating, lighting/],
	['français', 'Titre', 'Titre', /Nouvelle affaire/, /Ascenseur, chauffage, éclairage/],
] as const) {
	test.describe(`En ${langue}`, () => {
		test(`le titre d'une affaire se lit « ${affaire} »`, async ({ page }) => {
			await simuler(page, langue === 'anglais');
			const libelle = await nouvelleAffaire(page, bouton, nature);
			await expect(libelle).toHaveText(new RegExp(`^${affaire}\\*`));
		});

		test(`le titre de l'affiche du hall se lit « ${affiche} »`, async ({ page }) => {
			await simuler(page, langue === 'anglais');
			await page.goto('/espace-cs/annonces-hall');
			await attendreHydratation(page);
			await expect(intitule(page, 'ah-titre')).toHaveText(new RegExp(`^${affiche}\\*`));
		});
	});
}
