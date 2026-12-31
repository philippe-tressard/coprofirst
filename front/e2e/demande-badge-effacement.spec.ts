/*
 *  **Une personne sans compte demande l'effacement de ses données** (#4404) : l'administrateur
 *  supprime sa demande de badge. Le conseil ne le peut pas, et la demande d'un compte non plus.
 *
 *  Personnes, lots et codes fictifs.
 */
import type { Page, Request } from '@playwright/test';
import type { DemandeDetail } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { DEMANDE_OUVERTE } from './demandes-acces';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };
const SANS_COMPTE: DemandeDetail = {
	...DEMANDE_OUVERTE,
	demandeur_nom: 'Paul MARTIN',
	sans_compte: true,
	user_id: 0,
	recap_a: [],
	peut_effacer: true,
};

async function ouvrir(page: Page, demande: DemandeDetail, qui = ADMIN) {
	const suppressions: Request[] = [];
	page.on('request', (r) => {
		if (r.method() === 'DELETE') suppressions.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return qui;
		if (chemin === '/api/acces/demandes') return suppressions.length ? [] : [demande];
		if (chemin === '/api/acces/demandes/5') return demande;
		return undefined;
	});
	await page.goto('/espace-cs/badges#demande-acces-5');
	await attendreHydratation(page);
	const carte = page.locator('#demande-acces-5');
	await expect(carte.getByRole('heading', { name: /Désactiver l’ancien/ })).toBeVisible();
	return {
		carte,
		suppressions,
		geste: carte.getByRole('button', { name: 'Supprimer la demande' }),
	};
}

test('l’administrateur la supprime, après une confirmation qui dit ce qui part @mise-en-page', async ({
	page,
}) => {
	const { carte, suppressions, geste } = await ouvrir(page, SANS_COMPTE);
	await attendreSansDefilementHorizontal(page);
	await geste.click();
	const boite = page.getByRole('dialog');
	await expect(boite).toContainText('La demande de Paul MARTIN sera effacée avec son nom');
	await expect(boite).toContainText('irréversible');
	await expect(carte.getByText('Enregistrement…')).toHaveCount(0);
	await boite.getByRole('button', { name: 'Annuler' }).click();
	await expect(carte).toBeVisible();
	expect(suppressions).toHaveLength(0);

	await geste.click();
	await boite.getByRole('button', { name: 'Supprimer', exact: true }).click();
	await expect(carte).toHaveCount(0);
	expect(suppressions.map((r) => new URL(r.url()).pathname)).toEqual(['/api/acces/demandes/5']);
	await expect(page.getByText('Aucune demande en attente')).toBeVisible();
});

for (const [cas, demande, qui] of [
	['le conseil', SANS_COMPTE, MEMBRE_CS],
	['la demande d’un compte', { ...DEMANDE_OUVERTE, peut_effacer: false }, ADMIN],
] as const) {
	test(`le geste ne s’offre pas : ${cas}`, async ({ page }) => {
		const { geste } = await ouvrir(page, demande, qui as typeof ADMIN);
		await expect(geste).toHaveCount(0);
	});
}
