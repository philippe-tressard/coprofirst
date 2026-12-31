/*
 *  **Les consignes de la fiche arrivant, éditables par le conseil** (#1727).
 *
 *  Espace CS › Annuaire, API simulée. Ce que ce test tient, et qu'aucun
 *  contrôle de source ne verrait :
 *
 *  1. la lecture dit quand ce sont celles du MODÈLE, et non de la résidence ;
 *  2. le crayon ouvre la saisie EN PLACE ; on ajoute et on retire une rubrique ;
 *  3. ce qui PART au serveur est le texte saisi, tel quel (le serveur l'échappe) ;
 *  4. une rubrique vide empêche d'enregistrer, sans rien envoyer ;
 *  5. au bureau comme au téléphone, la page ne défile pas en largeur ;
 *  6. la phrase d'accueil se lit, se corrige en tête du formulaire, et PART avec les rubriques.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { deplier, sectionAnnuaire } from './sections';
import { attendreSansDefilementHorizontal } from './defilement';

const GABARIT = {
	personnalisees: false,
	accueil: 'Vous venez d’emménager. Les actualités sont sur {site}.',
	consignes: [
		{ titre: '📦 1. Emménagement', contenu: 'Prévenez le conseil **1 semaine** avant.' },
		{ titre: '🗑 2. Encombrants', contenu: 'Aux jours fixés par la commune.' },
	],
	//  Ce que le serveur sert pour l'aperçu (`consignes_arrivant.gras_en_html`, #3357).
	rendu: {
		accueil: 'Vous venez d’emménager. Les actualités sont sur {site}.',
		consignes: [
			'Prévenez le conseil <strong>1 semaine</strong> avant.',
			'Aux jours fixés par la commune.',
		],
	},
};

type Envoi = { accueil: string; consignes: { titre: string; contenu: string }[] };

async function ouvrir(page: Page): Promise<Envoi[]> {
	const envois: Envoi[] = [];
	page.on('request', (r) => {
		if (r.method() === 'PUT' && r.url().includes('/api/admin/consignes-arrivant'))
			envois.push(r.postDataJSON());
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/consignes-arrivant') return GABARIT;
	});
	await page.goto('/espace-cs/annuaire');
	await attendreHydratation(page);
	await deplier(page, /^Consignes de la fiche arrivant(?! *,)/);
	return envois;
}

test.beforeEach(async ({ page }, info) => {
	//  Le téléphone le plus étroit que le site s'engage à tenir.
	if (info.project.use.isMobile) await page.setViewportSize({ width: 375, height: 812 });
});

test('la lecture dit que ce sont celles du modèle @mise-en-page', async ({ page }) => {
	await ouvrir(page);
	const bloc = sectionAnnuaire(page, 'Consignes de la fiche arrivant');
	await expect(bloc).toContainText('Modèle générique');
	await expect(bloc).toContainText(GABARIT.accueil);
	await expect(bloc).toContainText('📦 1. Emménagement');
	await expect(bloc).toContainText('Aux jours fixés par la commune.');
	await attendreSansDefilementHorizontal(page);
});

test('l’aperçu rend le gras servi, sans astérisques (#3357)', async ({ page }) => {
	await ouvrir(page);
	const bloc = sectionAnnuaire(page, 'Consignes de la fiche arrivant');
	await expect(bloc.locator('.consigne-texte strong')).toHaveText('1 semaine');
	await expect(bloc).toContainText('Prévenez le conseil 1 semaine avant.');
	await expect(bloc).not.toContainText('**');
});

test('le crayon ouvre la saisie en place, et le texte part tel quel', async ({ page }) => {
	const envois = await ouvrir(page);
	const bloc = sectionAnnuaire(page, 'Consignes de la fiche arrivant');
	await bloc.getByRole('button', { name: 'Modifier les consignes' }).click();

	const titres = bloc.getByRole('textbox', { name: /Titre/ });
	await expect(titres).toHaveCount(2);
	//  Retirer la seconde, en ajouter une neuve.
	await bloc.getByRole('button', { name: 'Retirer cette rubrique' }).nth(1).click();
	await bloc.getByRole('button', { name: '+ Nouvelle rubrique' }).click();
	await titres.nth(1).fill('🚲 Vélos');
	await bloc
		.getByRole('textbox', { name: /Texte/ })
		.nth(1)
		.fill('Au **sous-sol**, syndic {syndic}.');

	const accueil = bloc.getByRole('textbox', { name: /Phrase d’accueil/ });
	await expect(accueil).toHaveValue(GABARIT.accueil);
	await accueil.fill('Bienvenue chez **nous**, voyez {site}.');

	await bloc.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0].accueil).toBe('Bienvenue chez **nous**, voyez {site}.');
	expect(envois[0].consignes).toEqual([
		GABARIT.consignes[0],
		{ titre: '🚲 Vélos', contenu: 'Au **sous-sol**, syndic {syndic}.' },
	]);
	//  La saisie se referme sur la lecture.
	await expect(titres).toHaveCount(0);
});

test('une rubrique vide empêche d’enregistrer, sans rien envoyer', async ({ page }) => {
	const envois = await ouvrir(page);
	const bloc = sectionAnnuaire(page, 'Consignes de la fiche arrivant');
	await bloc.getByRole('button', { name: 'Modifier les consignes' }).click();
	await bloc.getByRole('textbox', { name: /Titre/ }).first().fill('');
	await expect(bloc.getByRole('button', { name: 'Enregistrer' })).toBeDisabled();
	expect(envois).toEqual([]);
});
