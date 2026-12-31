/*
 *  **La version anglaise des consignes, relue et validée par le conseil** (#3338).
 *
 *  Espace CS › Annuaire, API simulée. Ce que ce test tient, et qu'aucun contrôle de
 *  source ne verrait :
 *
 *  1. une proposition se dit « À relire », non servie, et se valide telle quelle ;
 *  2. sans version, le crayon ouvre la saisie, le français EN REGARD, et rien ne part
 *     tant qu'un champ est vide ; la case décochée envoie une simple proposition ;
 *  3. une version validée dont le français a changé se dit « Périmée », encore servie,
 *     et sa relecture garde la case cochée — l'enregistrer ne la retire pas aux lecteurs ;
 *  4. la fiche s'imprime au choix, en français ou en anglais, chaque langue derrière son
 *     drapeau, comme les deux titres (#3359) ; le gras de l'aperçu est rendu (#3357) ;
 *  5. au bureau comme au téléphone, la page ne défile pas en largeur.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { deplier, sectionAnnuaire } from './sections';
import { attendreSansDefilementHorizontal } from './defilement';

const FRANCAIS = {
	personnalisees: true,
	accueil: 'Bienvenue chez nous.',
	consignes: [{ titre: '🚲 1. Vélos', contenu: 'Au **sous-sol**.' }],
	//  Ce que le serveur sert pour l'aperçu (`consignes_arrivant.gras_en_html`, #3357).
	rendu: { accueil: 'Bienvenue chez nous.', consignes: ['Au <strong>sous-sol</strong>.'] },
};

const PROPOSEE = {
	etat: 'proposee',
	perimee: false,
	servie: false,
	francais: FRANCAIS,
	accueil: 'Welcome to our home.',
	consignes: [{ titre: '🚲 1. Bicycles', contenu: 'In the **basement**.' }],
	rendu: { accueil: 'Welcome to our home.', consignes: ['In the <strong>basement</strong>.'] },
};

type Envoi = {
	accueil: string;
	consignes: { titre: string; contenu: string }[];
	valider: boolean;
};

async function ouvrir(page: Page, anglais: object): Promise<Envoi[]> {
	const envois: Envoi[] = [];
	page.on('request', (r) => {
		if (r.method() === 'PUT' && r.url().includes('/api/admin/consignes-arrivant/anglais'))
			envois.push(r.postDataJSON());
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/consignes-arrivant') return FRANCAIS;
		if (chemin === '/api/admin/consignes-arrivant/anglais') return anglais;
	});
	await page.goto('/espace-cs/annuaire');
	await attendreHydratation(page);
	await deplier(page, /^Consignes de la fiche arrivant, en anglais/);
	return envois;
}

test.beforeEach(async ({ page }, info) => {
	if (info.project.use.isMobile) await page.setViewportSize({ width: 375, height: 812 });
});

test('une proposition se dit à relire, et se valide telle quelle @mise-en-page', async ({
	page,
}) => {
	const envois = await ouvrir(page, PROPOSEE);
	const bloc = sectionAnnuaire(page, 'Consignes de la fiche arrivant, en anglais');
	await expect(bloc).toContainText('À relire');
	await expect(bloc).toContainText('pas encore servie');
	//  Le gras servi, sans astérisques (#3357).
	await expect(bloc.locator('.consigne-texte strong')).toHaveText('basement');
	await expect(bloc).not.toContainText('**');
	await attendreSansDefilementHorizontal(page);

	await bloc.getByRole('button', { name: 'Valider et servir' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0]).toEqual({
		accueil: PROPOSEE.accueil,
		consignes: PROPOSEE.consignes,
		valider: true,
	});
});

test('sans version, la saisie montre le français et ne part pas incomplète', async ({ page }) => {
	const envois = await ouvrir(page, {
		...PROPOSEE,
		etat: 'aucune',
		accueil: '',
		consignes: [{ titre: '', contenu: '' }],
		rendu: { accueil: '', consignes: [''] },
	});
	const bloc = sectionAnnuaire(page, 'Consignes de la fiche arrivant, en anglais');
	await expect(bloc).toContainText('Aucune version anglaise');
	await expect(bloc.getByRole('button', { name: 'Valider et servir' })).toHaveCount(0);
	await bloc.getByRole('button', { name: 'Relire la version anglaise' }).click();

	//  Le français en regard de chaque champ.
	await expect(bloc.locator('[lang="fr"]').filter({ hasText: 'Au sous-sol.' })).toBeVisible();
	await expect(bloc.locator('[lang="fr"] span strong')).toHaveText('sous-sol');
	await expect(bloc.getByRole('button', { name: 'Enregistrer' })).toBeDisabled();
	await bloc.getByRole('textbox', { name: /Phrase d’accueil/ }).fill('Welcome.');
	await bloc.getByRole('textbox', { name: /Titre/ }).fill('🚲 1. Bikes');
	await bloc.getByRole('textbox', { name: /Texte/ }).fill('Downstairs.');
	await expect(bloc.getByRole('checkbox')).not.toBeChecked();
	await bloc.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0]).toEqual({
		accueil: 'Welcome.',
		consignes: [{ titre: '🚲 1. Bikes', contenu: 'Downstairs.' }],
		valider: false,
	});
});

test('une version périmée le dit, et sa relecture reste validée', async ({ page }) => {
	const envois = await ouvrir(page, { ...PROPOSEE, etat: 'validee', perimee: true, servie: true });
	const bloc = sectionAnnuaire(page, 'Consignes de la fiche arrivant, en anglais');
	await expect(bloc).toContainText('Périmée');
	await expect(bloc).toContainText('Elle reste servie jusque-là.');
	await bloc.getByRole('button', { name: 'Relire la version anglaise' }).click();
	await expect(bloc.getByRole('checkbox')).toBeChecked();
	await bloc.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0].valider).toBe(true);
});

test('la fiche s’imprime au choix, en français ou en anglais @mise-en-page', async ({ page }) => {
	await ouvrir(page, PROPOSEE);
	for (const [nom, langue] of [
		['Français', 'fr'],
		['English', 'en'],
	]) {
		const lien = page.getByRole('link', {
			name: new RegExp(`Consignes de la copropriété — ${nom}`),
		});
		await expect(lien).toHaveAttribute(
			'href',
			`/api/admin/fiche-arrivant?format=pdf&langue=${langue}`,
		);
		await expect(lien).toHaveAttribute('target', '_blank');
		//  Son drapeau devant son nom, décoratif : le nom reste le libellé (#3359).
		const drapeau = lien.locator('svg.drapeau');
		await expect(drapeau).toHaveAttribute('aria-hidden', 'true');
		await expect(drapeau.locator(langue === 'fr' ? '.bleu-fr' : '.bleu-gb')).toHaveCount(1);
	}
	//  Les deux titres des consignes, symétriques : 🇫🇷 puis 🇬🇧 (#3359).
	for (const [titre, pays] of [
		[/^Consignes de la fiche arrivant(?! *,)/, '.bleu-fr'],
		[/^Consignes de la fiche arrivant, en anglais/, '.bleu-gb'],
	] as const) {
		const entete = page.getByRole('heading', { name: titre });
		await expect(entete.locator(`svg.drapeau[aria-hidden="true"] ${pays}`)).toHaveCount(1);
	}
	await attendreSansDefilementHorizontal(page);
});
