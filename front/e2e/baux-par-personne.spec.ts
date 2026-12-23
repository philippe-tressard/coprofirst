/*
 *  **Un bloc par personne dans Espace CS › Baux.**
 *
 *  L'arrivant que le conseil saisit sur son appartement, sa cave et son parking a trois
 *  baux. L'écran en faisait trois cartes : il ne réunissait que les baux d'un même
 *  COMPTE. Il réunit désormais par la clé que l'API sert (`locataire_cle`, la règle des
 *  fiches : le même nom complet) — et corriger la personne corrige ses trois baux, sans
 *  quoi un nom changé sur un seul scinderait le bloc. Règle serveur :
 *  `api/tests/test_baux_par_personne.py`.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { BAIL } from './bail-donnees';
import { lot } from './lot-donnees';

const LOTS = [
	lot({ id: 1, numero: '910' }),
	lot({ id: 2, numero: '911', type: 'cave', libelle_type_complet: 'Cave' }),
	lot({ id: 3, numero: '912', type: 'parking', libelle_type_complet: 'Parking' }),
];
const PERSONNE = {
	locataire_id: null,
	bailleur_id: null,
	locataire_prenom: 'Alice',
	locataire_nom: 'Exemple',
	locataire_nom_affiche: 'Alice EXEMPLE',
	locataire_cle: 'nom:alice exemple',
	locataire_telephone: '0600000000',
	objets: [],
};
const BAUX = [1, 2, 3].map((n) => ({ ...BAIL, ...PERSONNE, id: 20 + n, lot_id: n }));
const AUTRE: (typeof BAUX)[number] = {
	...BAIL,
	...PERSONNE,
	id: 30,
	lot_id: 1,
	statut: 'termine',
	locataire_cle: 'compte:55',
};

/**  L'écran des baux du conseil sur ces baux ; une correction rend le bail demandé, `nom`
 *   changé. Rend les identifiants des baux corrigés, dans l'ordre des requêtes. */
async function ouvrirBaux(page: Page, baux: typeof BAUX) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/lots/admin/tous') return LOTS;
		if (chemin === '/api/bailleur/baux-du-conseil') return baux;
		const corrige = CORRECTION.exec(chemin);
		if (corrige)
			return { ...baux.find((b) => b.id === Number(corrige[1])), locataire_nom: 'Modèle' };
	});
	const corrections: number[] = [];
	page.on('request', (r) => {
		const m = CORRECTION.exec(new URL(r.url()).pathname);
		if (r.method() === 'PATCH' && m) corrections.push(Number(m[1]));
	});
	await page.goto('/espace-cs/baux');
	await attendreHydratation(page);
	return corrections;
}

/**  Corriger le nom de la personne depuis le crayon de son bloc. */
async function corrigerLeNom(page: Page) {
	await page.getByRole('button', { name: 'Modifier' }).click();
	await page.getByLabel('Nom', { exact: true }).fill('Modèle');
	await page.getByRole('button', { name: 'Enregistrer' }).click();
}

const CORRECTION = /^\/api\/bailleur\/arrivants\/(\d+)$/;

test('trois baux d’une même personne sans compte font un seul bloc, corrigé d’un geste', async ({
	page,
}) => {
	const corrections = await ouvrirBaux(page, [...BAUX, AUTRE]);

	const cartes = page.locator('.carte-locataire');
	await expect(cartes).toHaveCount(1);
	await expect(cartes.first().getByText('Alice EXEMPLE')).toHaveCount(1);
	for (const numero of ['910', '911', '912'])
		await expect(cartes.first().getByText(`(lot ${numero})`)).toBeVisible();

	await corrigerLeNom(page);
	await expect.poll(() => corrections.sort()).toEqual([21, 22, 23]);
});

test('deux homonymes saisis par le conseil : corriger l’un ne touche pas l’autre', async ({
	page,
}) => {
	//  Le même nom fait un bloc (limite assumée : le conseil peut ne saisir qu'un nom), mais
	//  la correction ne suit que les baux de saisie identique — la règle du foyer.
	const corrections = await ouvrirBaux(page, [
		{ ...BAIL, ...PERSONNE, id: 41, lot_id: 1 },
		{ ...BAIL, ...PERSONNE, id: 42, lot_id: 3, locataire_telephone: '0611111111' },
	]);
	await corrigerLeNom(page);
	await expect.poll(() => corrections).toEqual([41]);
});
