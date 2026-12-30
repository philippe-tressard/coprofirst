/*
 *  **Espace CS › Fiches : la recherche à filtres combinés, puis la fiche (#3780).**
 *
 *  Ce que le test tient :
 *    1. un filtre choisi s'écrit dans l'ADRESSE et part au serveur, cumulé aux autres ;
 *       le texte tapé, lui, filtre la liste reçue sans rien demander ;
 *    2. une ligne ouvre la fiche, `?personne=` ajouté aux filtres — « Retour » ramène à
 *       la recherche telle qu'on l'avait laissée ;
 *    3. la fiche d'une personne rend ses neuf sections, le locataire SANS compte tiré du
 *       bail, la personne extérieure qui a un badge en main, et l'export PDF est un lien ;
 *    4. la fiche d'un lot s'ouvre par son adresse directe, et nomme ceux qui n'ont pas de
 *       compte (leur fiche : `fiches-conseil-sans-compte.spec.ts`) ;
 *    5. une fiche absente dit son erreur et garde le retour ; un locataire, son copropriétaire ;
 *    6. rien ne déborde en largeur au téléphone (`@mise-en-page`).
 *
 *  Les réponses simulées vivent dans `fiches-conseil-donnees.ts`.
 */
import type { Page } from '@playwright/test';
import type { FichePersonne } from '../src/lib/api';
import { attendreHydratation, expect, MEMBRE_CS, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import {
	A_VERIFIER,
	BAILLERESSE,
	CONJOINT_COPRO,
	FICHE_PERSONNE,
	simulerFiches,
} from './fiches-conseil-donnees';

test('les filtres se cumulent dans l’adresse, et la ligne ouvre la fiche', async ({ page }) => {
	const recherches = await simulerFiches(page);
	await page.goto('/espace-cs/fiches');
	await attendreHydratation(page);

	const lignes = page.getByRole('list', { name: 'Fiches trouvées' }).getByRole('listitem');
	await expect(lignes).toHaveCount(2);

	//  1. Deux filtres : l'adresse les porte, et le serveur les reçoit ensemble.
	await page.getByLabel('Filtrer par bâtiment').selectOption('2');
	await expect(page).toHaveURL(/\?batiment=2$/);
	await page.getByLabel('Filtrer par bail').selectOption('true');
	await expect(page).toHaveURL(/\?batiment=2&bail=true$/);
	await expect
		.poll(() => Object.fromEntries(new URLSearchParams(recherches.at(-1))))
		.toEqual({ objet: 'personnes', batiment: '2', bail: 'true' });

	//  Le texte tapé filtre la liste reçue : aucune recherche de plus ne part.
	const avant = recherches.length;
	await page.getByRole('searchbox').fill('roussel');
	await expect(lignes).toHaveCount(1);
	await expect(lignes.first()).toContainText('Sans compte');
	expect(recherches.length).toBe(avant);
	await page.getByRole('searchbox').fill('');

	//  2. La ligne ouvre la fiche, filtres gardés ; « Retour » y ramène.
	await lignes.filter({ hasText: 'Claire MERCIER' }).getByRole('link').click();
	await expect(page).toHaveURL(/\?batiment=2&bail=true&personne=7$/);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await page.getByRole('link', { name: /Retour à la recherche/ }).click();
	await expect(page).toHaveURL(/\?batiment=2&bail=true$/);
	await expect(page.getByLabel('Filtrer par bâtiment')).toHaveValue('2');

	//  « Tout effacer » vide les filtres, pas l'objet cherché.
	await page.getByRole('link', { name: 'Tout effacer' }).click();
	await expect(page).toHaveURL(/\/espace-cs\/fiches$/);
});

test('la fiche d’une personne rend ses sections, le locataire sans compte et son PDF', async ({
	page,
}) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches?personne=7');
	await attendreHydratation(page);

	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	const sommaire = page.getByRole('navigation', { name: 'Sommaire de la fiche' });
	await expect(sommaire.getByRole('listitem')).toHaveCount(10);
	await expect(sommaire).toContainText('À vérifier (1)');

	//  Les deux occupants du logement : le titulaire du bail, puis sa conjointe inscrite.
	const lots = page.getByRole('region', { name: /Lots et liens/ });
	await expect(lots).toContainText('Paul ROUSSEL');
	await expect(lots.getByRole('link', { name: 'Alice PERRIN' })).toHaveAttribute(
		'href',
		/personne=9/,
	);

	//  Le locataire du bail, sans compte : nommé, ses coordonnées du bail, et sa fiche (#3972).
	const baux = page.getByRole('region', { name: /Baux/ });
	await expect(baux).toContainText('Paul ROUSSEL');
	await expect(baux).toContainText('Sans compte');
	await expect(baux.getByRole('link', { name: 'paul.roussel@exemple.test' })).toBeVisible();
	await expect(baux.getByRole('link', { name: 'Paul ROUSSEL' })).toHaveAttribute(
		'href',
		/sans-compte=bail-3/,
	);

	//  La personne extérieure qui a le badge en main, et la note du conseil.
	const acces = page.getByRole('region', { name: /Badges et télécommandes/ });
	await expect(acces).toContainText('Infirmière');
	await expect(acces).toContainText('Inès DUPONT');
	await expect(acces).toContainText('Remis en main propre');

	//  Une demande de badge : où elle en est, et l'écran où elle se traite (#4370).
	const compte = page.getByRole('region', { name: /Compte/ });
	await expect(compte).toContainText('Étape 2 sur 5');
	await expect(compte.getByRole('link', { name: 'Traiter' })).toHaveAttribute(
		'href',
		'/espace-cs/badges#demande-acces-31',
	);

	//  Le numéro d'un dossier mène au dossier, comme son titre.
	const dossiers = page.getByRole('region', { name: /Dossiers/ });
	await expect(dossiers.getByRole('link', { name: '2026-090' })).toHaveAttribute(
		'href',
		'/tickets/90',
	);

	//  La participation, détaillée : une sous-section par nature, toujours les trois et dans
	//  cet ordre, chacune avec son compte — une nature vide le dit (#3840) ; chaque objet par
	//  le lien servi, jamais le sens d'un vote.
	const participation = page.getByRole('region', { name: /Participation/ });
	await expect(participation.getByRole('heading', { level: 4 })).toHaveText([
		'Sondages votés (1)',
		'Idées proposées (1)',
		'Petites annonces (0)',
	]);
	await expect(participation).toContainText('Aucune petite annonce.');
	await expect(participation.getByRole('link', { name: 'Repeindre le hall ?' })).toHaveAttribute(
		'href',
		'/sondages/5',
	);
	await expect(participation.getByRole('link', { name: 'Un composteur' })).toHaveAttribute(
		'href',
		'/idees#idee-8',
	);
	await expect(participation).toContainText('Le sens des votes n’est jamais consulté.');

	//  L'export est un LIEN vers le PDF de la fiche ; le lot mène à sa fiche.
	await expect(page.getByRole('link', { name: 'Exporter en PDF' })).toHaveAttribute(
		'href',
		'/api/admin/fiches/personnes/7/pdf',
	);
	await page
		.getByRole('region', { name: /Lots et liens/ })
		.getByRole('link', { name: 'Logement (lot 214)', exact: true })
		.click();
	await expect(page).toHaveURL(/\?lot=12$/);
	await expect(page.getByRole('heading', { name: 'Logement (lot 214)' })).toBeVisible();
});

test('la fiche d’un lot s’ouvre par son adresse et nomme ceux qui n’ont pas de compte', async ({
	page,
}) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches?lot=12');
	await attendreHydratation(page);

	await expect(page.getByRole('heading', { name: 'Logement (lot 214)' })).toBeVisible();
	await expect(
		page.getByRole('navigation', { name: 'Sommaire de la fiche' }).getByRole('listitem'),
	).toHaveCount(9);
	const bien = page.getByRole('region', { name: /Le bien/ });
	await expect(bien).toContainText('Charges générales : 152 / 27 054');
	//  La fiche ramène au plan des lots, ce lot allumé (#3855).
	await expect(bien.getByRole('link', { name: /Voir sur le plan des lots/ })).toHaveAttribute(
		'href',
		'/espace-cs/plan-lots?lot=12',
	);

	const personnes = page.getByRole('region', { name: /Personnes liées/ });
	await expect(personnes.getByRole('link', { name: 'Claire MERCIER' })).toHaveAttribute(
		'href',
		'/espace-cs/fiches?personne=7',
	);
	await expect(personnes).toContainText('Cave (lot 412)');
	await expect(personnes.getByRole('row', { name: /Paul ROUSSEL/ })).toContainText('Sans compte');
	await expect(page.getByRole('link', { name: 'Exporter en PDF' })).toHaveAttribute(
		'href',
		'/api/admin/fiches/lots/12/pdf',
	);
});

//  Arbitré le 20/12/2026 : la fiche s'ouvre au conseil ET à l'administrateur. Tous les autres
//  tests prennent un membre du conseil ; celui-ci prend un administrateur sans rôle au conseil.
test('un administrateur sans rôle au conseil ouvre la recherche et une fiche', async ({ page }) => {
	await simulerFiches(page, { ...MEMBRE_CS, role: 'admin', roles: ['admin'] });
	await page.goto('/espace-cs/fiches');
	await attendreHydratation(page);
	await expect(
		page.getByRole('list', { name: 'Fiches trouvées' }).getByRole('listitem'),
	).toHaveCount(2);

	await page.goto('/espace-cs/fiches?personne=7');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await expect(page).toHaveURL(/\/espace-cs\/fiches\?personne=7$/);
});

test('une fiche absente dit son erreur et garde le retour', async ({ page }) => {
	await simulerFiches(page);
	await page.route(
		(url) => url.pathname === '/api/admin/fiches/personnes/999',
		(route) =>
			route.fulfill({
				status: 404,
				contentType: 'application/json',
				body: JSON.stringify({ detail: 'Utilisateur introuvable' }),
			}),
	);
	await page.goto('/espace-cs/fiches?personne=999');
	await attendreHydratation(page);

	await expect(page.getByText('Impossible d’afficher la fiche')).toBeVisible();
	await expect(page.getByRole('link', { name: /Retour à la recherche/ })).toBeVisible();
});

test('un même écart sur deux lots : deux constats, pas de page d’erreur (#3839)', async ({
	page,
}) => {
	//  Un constat par lot : même code, même message. Une clé répétée est fatale en Svelte.
	await simulerFiches(page);
	const ecart = (lot: string) => ({ ...A_VERIFIER, lots: [lot] });
	const fiche = { ...FICHE_PERSONNE, a_verifier: [ecart('214'), ecart('316')] };
	await page.route('**/api/admin/fiches/personnes/8', (route) => route.fulfill({ json: fiche }));
	await page.goto('/espace-cs/fiches?personne=8');
	await attendreHydratation(page);
	const aVerifier = page.getByRole('region', { name: /À vérifier/ });
	await expect(aVerifier.getByRole('listitem')).toHaveCount(2);
	await expect(aVerifier).toContainText('Lot 316');
});

/** La fiche de ce compte, son premier lot ainsi complété — rend la section des lots. */
async function ouvrirAvecLot(page: Page, id: number, lot: Partial<FichePersonne['lots'][number]>) {
	await simulerFiches(page);
	const fiche = { ...FICHE_PERSONNE, lots: [{ ...FICHE_PERSONNE.lots[0], ...lot }] };
	fiche.acces = fiche.acces.map((a) => ({ ...a, porteurs: [BAILLERESSE, CONJOINT_COPRO] }));
	await page.route(`**/api/admin/fiches/personnes/${id}`, (route) =>
		route.fulfill({ json: fiche }),
	);
	await page.goto(`/espace-cs/fiches?personne=${id}`);
	await attendreHydratation(page);
	return page.getByRole('region', { name: /Lots et liens/ });
}

test('la fiche d’un locataire nomme le copropriétaire du lot', async ({ page }) => {
	const lots = await ouvrirAvecLot(page, 9, {
		type_lien: 'locataire',
		coproprietaires: [BAILLERESSE],
	});
	await expect(lots.getByRole('columnheader', { name: 'Copropriétaire' })).toBeVisible();
	await expect(lots.getByRole('link', { name: 'Claire MERCIER' })).toBeVisible();
	const dossiers = page.getByRole('region', { name: /Dossiers/ });
	await expect(dossiers.getByRole('link', { name: 'Claire MERCIER' })).toHaveAttribute(
		'href',
		/personne=7/,
	);
	await page.goto('/espace-cs/fiches?personne=7'); //  une bailleresse : pas de colonne
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await expect(lots.getByRole('columnheader', { name: 'Copropriétaire' })).toHaveCount(0);
});

test('la fiche d’une copropriétaire mène à celle de son conjoint inscrit', async ({ page }) => {
	const lots = await ouvrirAvecLot(page, 7, { coproprietaires: [BAILLERESSE, CONJOINT_COPRO] });
	const badges = page.getByRole('region', { name: /Badges et télécommandes/ });
	for (const section of [lots, badges]) {
		await expect(section.getByRole('link', { name: 'Marc PERRIN' })).toHaveAttribute(
			'href',
			/personne=11/,
		);
		//  Son propre nom, lui, ne renvoie pas à la fiche qu'on lit.
		await expect(section.getByText('Claire MERCIER')).toBeVisible();
		await expect(section.getByRole('link', { name: 'Claire MERCIER' })).toHaveCount(0);
	}
});

test('la recherche et la fiche tiennent dans la largeur de l’écran @mise-en-page', async ({
	page,
}) => {
	await simulerFiches(page);
	await page.goto('/espace-cs/fiches');
	await attendreHydratation(page);
	await expect(page.getByRole('list', { name: 'Fiches trouvées' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'la recherche');

	await page.goto('/espace-cs/fiches?personne=7');
	await attendreHydratation(page);
	await expect(page.getByRole('heading', { name: 'Claire MERCIER' })).toBeVisible();
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page, 'la fiche d’une personne');
});
