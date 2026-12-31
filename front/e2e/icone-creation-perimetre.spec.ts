/*
 *  **L'icône d'un périmètre se choisit dès sa création (#4437).**
 *
 *  Demandé le 31/12/2026 : la boîte de création ne la proposait pas, il fallait
 *  rouvrir en correction le périmètre qu'on venait de créer.
 *
 *  Le VRAI onglet Admin › Périmètres, API simulée. Ce que la boîte MONTRE est ce
 *  qui PART : l'icône retenue, ou `null` ; et la duplication, qui garde l'icône
 *  de sa source, n'en montre pas le choix.
 */
import type { Locator, Page } from '@playwright/test';
import { expect, MEMBRE_CS, simulerApi, test } from './aides';
import type { Perimetre } from '../src/lib/perimetres';
import { noeud } from './perimetres-temoins';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

const LOCAUX = noeud({
	id: 1,
	code: 'locaux',
	libelle: 'Locaux techniques',
	nb_descendants: 1,
	dupliquable: true,
});
const ARBRE: Perimetre[] = [
	LOCAUX,
	noeud({ id: 2, code: 'locaux/eau', libelle: 'Local eau', parent: 'locaux', profondeur: 1 }),
];

/** Ouvre l'onglet ; rend de quoi lire la création envoyée. */
async function ouvrir(page: Page) {
	let envoye: Record<string, unknown> | null = null;
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin === '/api/perimetres') return ARBRE;
		return undefined;
	});
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/api/perimetres')) envoye = r.postDataJSON();
	});
	await page.goto('/admin?onglet=perimetres');
	await expect(page.locator('.ref-tete', { hasText: 'Locaux techniques' })).toBeVisible();
	return () => envoye;
}

const icones = (boite: Locator) => boite.getByRole('group', { name: 'Icône' });

test('au premier niveau : l’icône retenue part avec la création', async ({ page }) => {
	const envoye = await ouvrir(page);
	await page.getByRole('button', { name: 'Nouveau périmètre' }).click();
	const boite = page.getByRole('group', { name: 'Nouveau périmètre de premier niveau' });

	await boite.getByLabel(/Libellé/).fill('Compteurs');
	const compteur = icones(boite).getByRole('button', { name: 'Compteur', exact: true });
	await compteur.click();
	await expect(compteur).toHaveAttribute('aria-pressed', 'true');
	await boite.getByRole('button', { name: 'Enregistrer' }).click();

	await expect
		.poll(envoye)
		.toMatchObject({ libelle: 'Compteurs', code: 'compteurs', icone: 'gauge', parent: null });
	await expect(boite, 'la boîte se referme une fois le périmètre créé').toHaveCount(0);
});

test('sous un périmètre, sans icône : rien n’est inventé', async ({ page }) => {
	const envoye = await ouvrir(page);
	await page.locator('.ref-tete', { hasText: 'Locaux techniques' }).click();
	await page.getByRole('button', { name: 'Ajouter un sous-périmètre' }).click();
	const boite = page.getByRole('group', { name: 'Sous-périmètre de Locaux techniques' });

	await expect(icones(boite).getByRole('button', { name: 'Aucune icône' })).toHaveAttribute(
		'aria-pressed',
		'true',
	);
	await boite.getByLabel(/Libellé/).fill('Local EDF');
	await boite.getByRole('button', { name: 'Enregistrer' }).click();

	await expect.poll(envoye).toMatchObject({
		libelle: 'Local EDF',
		code: 'locaux/local-edf',
		icone: null,
		parent: 'locaux',
	});
});

test('la duplication garde l’icône de sa source : elle n’en montre pas le choix', async ({
	page,
}) => {
	await ouvrir(page);
	await page.locator('.ref-tete', { hasText: 'Locaux techniques' }).click();
	await page.getByRole('button', { name: 'Dupliquer avec ses sous-périmètres' }).click();
	const boite = page.getByRole('group', { name: /Copie de Locaux techniques/ });
	await expect(boite).toBeVisible();
	await expect(icones(boite)).toHaveCount(0);
});
