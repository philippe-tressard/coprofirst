/*
 *  **« Monter » et « Descendre » disent quand l'ordre n'est pas enregistré** (#4408).
 *
 *  L'ordre part en silence avec la liste entière : un refus du serveur était avalé, et
 *  « Revenir à la fiche » laissait un ordre affiché que rien n'avait enregistré.
 */
import type { Page } from '@playwright/test';
import { expect, test } from './aides';
import { SYNDIC, ficheOuverte, ouvrir, type Envoi } from './annuaire-simule';
import { nomServi } from './noms-servis';
import { sectionAnnuaire } from './sections';

const JEAN = { prenom: 'Jean', nom: 'Bernard' };
const SECOND = { ...SYNDIC.membres[0], ...JEAN, nom_affiche: nomServi(JEAN), est_principal: false };
/** Le compte auquel la première fiche est liée : elle porte un autre nom que le sien. */
const LIE = { user_id: 7, inscrit_nom_affiche: nomServi({ prenom: 'Anne', nom: 'Durand' }) };
const REFUS =
	"Le compte lié à la fiche « Mr Jean BERNARD » n'est pas ouvert. Déliez-la, puis enregistrez.";

/** Ouvre l'annuaire sur deux interlocuteurs, le premier lié ou non ; le `PUT` rend la liste
 *  reçue, juge l'écart du lien (`ecart`), ou refuse. */
async function deuxInterlocuteurs(page: Page, { lie = false, ecart = false, refuse = false } = {}) {
	const premier = { ...SYNDIC.membres[0], id: 51, ...(lie ? LIE : {}) };
	const deux = { ...SYNDIC, membres: [premier, { ...SECOND, id: 52 }] };
	const envois = await ouvrir(page, deux);
	await page.route('**/api/admin/annuaire/syndic', (route) => {
		if (route.request().method() !== 'PUT') return route.fallback();
		if (refuse) return route.fulfill({ status: 422, json: { detail: REFUS } });
		const { membres } = route.request().postDataJSON() as Envoi['corps'];
		const gardes = membres.map((m) => ({
			...m,
			...(m.user_id ? LIE : {}),
			lien_a_revoir: ecart && m.user_id === LIE.user_id,
		}));
		return route.fulfill({ json: { ok: true, ...deux, membres: gardes } });
	});
	const syndic = sectionAnnuaire(page, 'Syndic');
	return {
		envois,
		syndic,
		boite: page.getByRole('dialog'),
		annonce: page.locator('.toast'),
		descendre: syndic.getByRole('button', { name: 'Descendre' }).first(),
	};
}
const ordre = (e: Envoi) => e.corps.membres.map((m) => m.id);

test('un ordre enregistré ne dit rien', async ({ page }) => {
	const { envois, descendre, annonce } = await deuxInterlocuteurs(page);
	await descendre.click();
	await expect.poll(() => envois.length).toBe(1);
	expect(ordre(envois[0])).toEqual([52, 51]);
	await expect(annonce).toHaveCount(0);
});

test('un ordre refusé le dit, avec le motif du serveur', async ({ page }) => {
	const { descendre, annonce } = await deuxInterlocuteurs(page, { refuse: true });
	await descendre.click();
	await expect(annonce).toContainText('Le nouvel ordre n’est pas enregistré');
	await expect(annonce).toContainText('la fiche « Mr Jean BERNARD »');
});

test('revenir à la fiche dit que l’ordre n’est pas enregistré', async ({ page }) => {
	const { envois, syndic, boite, annonce, descendre } = await deuxInterlocuteurs(page, {
		lie: true,
	});
	await syndic.getByRole('button', { name: 'Modifier' }).nth(1).click();
	await ficheOuverte(syndic).nom.fill('Petit');
	await descendre.click();
	await boite.getByRole('button', { name: 'Revenir à la fiche' }).click();
	await expect(annonce).toContainText('Le nouvel ordre n’est pas enregistré');
	expect(envois).toHaveLength(0);
	//  Et il part bien avec la fiche.
	await ficheOuverte(syndic).delier.click();
	await syndic.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(ordre(envois[0])).toEqual([52, 51]);
});

test('un lien que seul l’enregistrement de l’ordre a révélé se confirme aussi', async ({
	page,
}) => {
	const { boite, annonce, descendre } = await deuxInterlocuteurs(page, { lie: true, ecart: true });
	await descendre.click();
	await boite.getByRole('button', { name: 'Revenir à la fiche' }).click();
	await expect(annonce).toContainText('reste liée à Anne DURAND');
});
