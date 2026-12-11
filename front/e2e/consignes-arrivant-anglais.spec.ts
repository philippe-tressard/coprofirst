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
 *  4. la fiche s'imprime au choix, en français ou en anglais ;
 *  5. au bureau comme au téléphone, la page ne défile pas en largeur.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';

const FRANCAIS = {
	personnalisees: true,
	accueil: 'Bienvenue chez nous.',
	consignes: [{ titre: '🚲 1. Vélos', contenu: 'Au **sous-sol**.' }],
};

const PROPOSEE = {
	etat: 'proposee',
	perimee: false,
	servie: false,
	francais: FRANCAIS,
	accueil: 'Welcome to our home.',
	consignes: [{ titre: '🚲 1. Bicycles', contenu: 'In the **basement**.' }],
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
	return envois;
}

const section = (page: Page) =>
	page.locator('section.annuaire-section', {
		has: page.getByRole('heading', {
			name: 'Consignes de la fiche arrivant, en anglais',
			exact: true,
		}),
	});

test.beforeEach(async ({ page }, info) => {
	if (info.project.name === 'mobile') await page.setViewportSize({ width: 375, height: 812 });
});

test('une proposition se dit à relire, et se valide telle quelle @mise-en-page', async ({
	page,
}) => {
	const envois = await ouvrir(page, PROPOSEE);
	const bloc = section(page);
	await expect(bloc).toContainText('À relire');
	await expect(bloc).toContainText('pas encore servie');
	await expect(bloc).toContainText('In the **basement**.');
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
	});
	const bloc = section(page);
	await expect(bloc).toContainText('Aucune version anglaise');
	await expect(bloc.getByRole('button', { name: 'Valider et servir' })).toHaveCount(0);
	await bloc.getByRole('button', { name: 'Relire la version anglaise' }).click();

	//  Le français en regard de chaque champ.
	await expect(bloc.locator('[lang="fr"]').filter({ hasText: 'Au **sous-sol**.' })).toBeVisible();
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
	const bloc = section(page);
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
		await expect(lien).toHaveAttribute('href', `/api/admin/fiche-arrivant?langue=${langue}`);
		await expect(lien).toHaveAttribute('target', '_blank');
	}
	await attendreSansDefilementHorizontal(page);
});
