/*
 *  **L'édition d'une Suite corrige toutes ses sections — et d'abord son Suivi**
 *  (01/10/2026, demandé à l'écran).
 *
 *  La correction montait un formulaire nu : ni Suivi, ni Mise en avant, ni
 *  Destinataires. Elle passe désormais par le même composant que la Suite
 *  (`SuiteAffaire`), sans la Diffusion — la Suite est déjà partie.
 *
 *  La règle serveur (l'entrée corrigée à sa date, l'affaire seulement si c'est
 *  sa dernière transition) est tenue par `api/tests/test_correction_suite.py`.
 *  Ce test tient l'ÉCRAN et ce qu'il ENVOIE : l'état enregistré est la pastille
 *  active, et la pastille choisie part dans le `PATCH`.
 */
import type { Locator, Page } from '@playwright/test';
import { attendreHydratation, deplierEtape, expect, simulerApi, test } from './aides';
import { attendreFinDesAnimations, forcerTheme, releverContrastes } from './contraste-ecran';

const AFFAIRE = {
	id: 7,
	numero: 'TK-124290',
	titre: 'Porte du hall bloquée',
	description: 'Elle ne se ferme plus.',
	categorie: 'panne',
	statut: 'en_cours',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	nom_proprietaire: 'CS Témoin',
	categorie_libelle: 'Panne',
	statut_libelle: 'Chez le syndic',
	colonne_kanban: 'syndic',
	//  Ce que l'API SERT avec une affaire (#2508) — lu par l'écran, jamais recalculé.
	urgente: false,
	close: false,
	peut_archiver: true,
	peut_changer_etat: true,
	peut_repondre: true,
	peut_modifier: false,
	perimetre_cible: ['résidence'],
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	natures: ['activite'],
	cree_le: '2026-09-20T10:00:00',
	mis_a_jour_le: '2026-09-21T10:00:00',
};

const SUITE = {
	id: 31,
	ticket_id: 7,
	type: 'etat',
	contenu: '<p>Le serrurier passe jeudi.</p>',
	ancien_statut: 'ouvert',
	nouveau_statut: 'en_cours',
	nouveau_statut_libelle: 'Chez le syndic', // servi (#2633)
	statut_avant: 'ouvert',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	cree_le: '2026-09-21T10:00:00',
	fichiers_urls: [],
	//  Servi par le serveur, jamais recomposé par l'écran (#2646).
	peut_modifier: true,
};

async function ouvrirLaCorrection(page: Page, reponse: object = SUITE): Promise<unknown[]> {
	const envois: unknown[] = [];
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets/7') return AFFAIRE;
		if (chemin === '/api/tickets/7/evolutions') return [SUITE];
	});
	//  Enregistrée APRÈS : Playwright essaie la dernière route d'abord.
	await page.route(
		(url) => url.pathname === '/api/tickets/7/evolutions/31',
		(route) => {
			envois.push(route.request().postDataJSON());
			return route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify(reponse),
			});
		},
	);
	await page.goto('/tickets/7');
	await attendreHydratation(page);
	await deplierEtape(page, 'La suite');
	await page.getByRole('button', { name: 'Modifier cette entrée' }).click();
	return envois;
}

/** Choisit la pastille d'état de la correction, puis l'enregistre. */
async function corrigerEn(formulaire: Locator, etat: RegExp): Promise<void> {
	await formulaire.getByRole('button', { name: etat }).click();
	await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
}

test('la correction montre le Suivi enregistré, et pas la Diffusion', async ({ page }) => {
	await ouvrirLaCorrection(page);
	const formulaire = page.getByRole('group', { name: 'Modifier la suite' });
	await expect(formulaire.getByRole('button', { name: /Chez le syndic/ })).toHaveClass(/active/);
	await expect(formulaire.getByText('Suivi', { exact: true })).toBeVisible();
	await expect(formulaire.getByText('Diffusion', { exact: true })).toHaveCount(0);
});

test('la pastille choisie part dans la correction', async ({ page }) => {
	const envois = await ouvrirLaCorrection(page);
	const formulaire = page.getByRole('group', { name: 'Modifier la suite' });
	await corrigerEn(formulaire, /Résolu/);
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0]).toMatchObject({ type: 'etat', nouveau_statut: 'résolu' });
	//  Aucun canal : une correction ne renvoie rien.
	expect(envois[0]).not.toHaveProperty('partager_whatsapp');
	expect(envois[0]).not.toHaveProperty('envoyer_syndic');
});

test('revenir à l’état d’avant en refait un commentaire', async ({ page }) => {
	const envois = await ouvrirLaCorrection(page);
	const formulaire = page.getByRole('group', { name: 'Modifier la suite' });
	await corrigerEn(formulaire, /Ouvert/);
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0]).toMatchObject({ type: 'commentaire', nouveau_statut: null });
});

//  #2715 : l'affaire n'a pas suivi la Suite corrigée — le serveur le DIT, et l'écran
//  propose d'appliquer l'état par le geste du crayon (`PATCH` de l'affaire).
test('l’affaire qui n’a pas suivi : l’écran le dit et propose l’état', async ({ page }) => {
	const libelle =
		'L’affaire est restée « Chez le syndic » : une Suite plus récente a changé son état depuis.';
	await ouvrirLaCorrection(page, {
		...SUITE,
		nouveau_statut: 'résolu',
		affaire_suivie: false,
		affaire_suivie_libelle: libelle,
		etat_propose: 'résolu',
		etat_propose_libelle: 'Résolu',
	});
	const corrections: unknown[] = [];
	await page.route(
		(url) => url.pathname === '/api/tickets/7',
		(route) => {
			if (route.request().method() !== 'PATCH') return route.fallback();
			corrections.push(route.request().postDataJSON());
			return route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({ ...AFFAIRE, statut: 'résolu', statut_libelle: 'Résolu' }),
			});
		},
	);
	const formulaire = page.getByRole('group', { name: 'Modifier la suite' });
	await corrigerEn(formulaire, /Résolu/);
	const boite = page.getByRole('dialog');
	await expect(boite).toContainText(libelle);
	await boite.getByRole('button', { name: 'Passer en « Résolu »' }).click();
	await expect.poll(() => corrections.length).toBe(1);
	expect(corrections[0]).toEqual({ statut: 'résolu' });
});

//  #4311 : ouvert, « + Ajouter une suite » gardait sa couleur de repos — bleu foncé sur
//  bleu foncé — et l'agrandissement prévu pour une icône seule le posait sur le crayon.
for (const theme of ['clair', 'sombre'] as const) {
	test(`le bouton de la Suite, ouvert, se lit et ne touche pas ses voisins — ${theme}`, async ({
		page,
	}) => {
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/tickets/7') return { ...AFFAIRE, peut_corriger: true };
		});
		await page.goto('/tickets/7');
		await attendreHydratation(page);
		await forcerTheme(page, theme);
		const suite = page.locator('button.bouton-suite');
		const crayon = page.getByRole('button', { name: 'Modifier', exact: true });
		const lisible = async (etat: string) => {
			await attendreFinDesAnimations(page);
			const { contrastes, mesures } = await releverContrastes(page, 'button.bouton-suite');
			expect(contrastes, etat).toEqual([]);
			expect(mesures, `${etat} : du texte est lu`).toBeGreaterThan(0);
		};
		await page.mouse.move(0, 0);
		await lisible('au repos');
		await suite.click();
		await expect(suite).toHaveAttribute('aria-pressed', 'true');
		await lisible('ouvert, sous le pointeur');
		await page.mouse.move(0, 0);
		await lisible('ouvert');
		//  L'écart au crayon, en pixels : négatif, le bouton mord dessus.
		await expect
			.poll(async () => {
				const [boite, voisin] = [await suite.boundingBox(), await crayon.boundingBox()];
				return voisin!.x - (boite!.x + boite!.width);
			})
			.toBeGreaterThanOrEqual(0);
	});
}

/** Le plus fort contraste entre le coin d'un élément — son fond — et ses autres points. */
async function contrasteALImage(page: Page, element: Locator): Promise<number> {
	const image = (await element.screenshot()).toString('base64');
	return page.evaluate(async (b64) => {
		const octets = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
		const bitmap = await createImageBitmap(new Blob([octets], { type: 'image/png' }));
		const toile = new OffscreenCanvas(bitmap.width, bitmap.height).getContext('2d')!;
		toile.drawImage(bitmap, 0, 0);
		const { data } = toile.getImageData(0, 0, bitmap.width, bitmap.height);
		const lum = (i: number) =>
			[0.2126, 0.7152, 0.0722].reduce((total, poids, k) => {
				const v = data[i + k] / 255;
				return total + poids * (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
			}, 0);
		const fond = lum(0);
		let max = 1;
		for (let i = 0; i < data.length; i += 4) {
			const [clair, fonce] = [lum(i), fond].sort((a, b) => b - a);
			max = Math.max(max, (clair + 0.05) / (fonce + 0.05));
		}
		return max;
	}, image);
}

//  #4311 : au sombre, le ⚫ d'« Annulé » se confondait avec sa pastille.
for (const theme of ['clair', 'sombre'] as const) {
	test(`le disque noir d’« Annulé » se détache de sa pastille — ${theme}`, async ({ page }) => {
		await ouvrirLaCorrection(page);
		await forcerTheme(page, theme);
		const annule = page
			.getByRole('group', { name: 'Modifier la suite' })
			.getByRole('button', { name: /Annulé/ });
		//  3:1 : le seuil d'un repère graphique (WCAG 1.4.11).
		await expect
			.poll(() => contrasteALImage(page, annule.getByText('⚫', { exact: true })))
			.toBeGreaterThanOrEqual(3);
	});
}
