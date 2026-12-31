/*
 *  **Enregistrer la vente d'un lot, depuis sa fiche** (#4129).
 *
 *  Ce que le test tient :
 *    1. rien ne part tant que le récapitulatif du serveur n'est pas « prêt » : un acheteur,
 *       puis la réponse au badge que le vendeur garde et à l'accès de qui gère le lot ;
 *    2. ce que l'écran montre est ce qui part : lots, vendeurs, acheteur, réponses, et
 *       l'empreinte du récapitulatif affiché ;
 *    3. la fiche se relit après la vente, et l'annulation demande confirmation ;
 *    4. une vente qui ne s'annule plus dit pourquoi, sans bouton ;
 *    5. rien ne déborde en largeur au téléphone (`@mise-en-page`).
 */
import type { Page } from '@playwright/test';
import type { ApercuVente, LotAVendre, SaisieVente, VenteFiche } from '../src/lib/api';
import { attendreHydratation, choisirPastille, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { FICHE_LOT } from './fiches-conseil-donnees';

const LOTS: LotAVendre[] = [
	{
		id: 12,
		nom_du_lot: 'Logement (lot 214)',
		coproprietaires: [
			{ compte_id: 7, nom: 'Claire MERCIER', pour_autrui: false },
			{ compte_id: 8, nom: 'Jean DURAND', pour_autrui: true },
		],
	},
	{
		id: 13,
		nom_du_lot: 'Cave (lot 412)',
		coproprietaires: [{ compte_id: 7, nom: 'Claire MERCIER', pour_autrui: false }],
	},
];

const VENTE: VenteFiche = {
	id: 5,
	date_vente: '2026-12-20',
	lots: ['Logement (lot 214)'],
	vendeurs: ['Claire MERCIER'],
	acheteurs: ['Zoé NOUVEAU'],
	a_reprendre: ['Badge Vigik V-0042, en main de Claire MERCIER'],
	annulable: true,
	motif: null,
	sans_compte: [],
	a_remettre: null,
};

/** Le serveur, en plus simple : il lui faut la réponse au badge pour être prêt. */
function apercuDe(saisie: SaisieVente): ApercuVente {
	const rendu = saisie.badges[0]?.rendu ?? null;
	const fin = saisie.acces[0]?.fin ?? null;
	const sansLot = saisie.lot_ids.length === LOTS.length;
	return {
		blocages: [],
		avertissements: [],
		vendeurs: [
			{
				compte_id: 7,
				nom: 'Claire MERCIER',
				autres_lots: sansLot ? [] : ['Cave (lot 412)'],
				sans_lot: sansLot,
				devenir: saisie.devenirs[0]?.devenir ?? 'parti',
			},
		],
		demander_bailleur: saisie.acheteurs.length > 1,
		badges_ailleurs: [
			{
				type_acces: 'telecommande',
				objet_id: 9,
				libelle: 'Télécommande T-9',
				vendeur: 'Claire MERCIER',
				rendu,
			},
		],
		acces_a_dire: [{ lien_id: 44, nom: 'Jean DURAND', lot: 'Logement (lot 214)', fin }],
		changements: ['Logement (lot 214) : de Claire MERCIER à Zoé NOUVEAU.'],
		inchange: ['Les tantièmes du lot ne changent pas.'],
		a_reprendre: ['Badge Vigik V-0042, en main de Claire MERCIER'],
		prevenus: ['Claire MERCIER', 'Zoé NOUVEAU'],
		pret: rendu !== null && fin !== null,
		empreinte: JSON.stringify(saisie),
	};
}

const ATTENDU = {
	id: 31,
	nom: 'SCI LES TILLEULS',
	nom_note: 'SCI LES TILLEULS',
	prenom_note: null,
};

async function ouvrir(page: Page, ventes: VenteFiche[] = []) {
	const etat = { ventes };
	const envois: { chemin: string; corps: SaisieVente & { empreinte: string } }[] = [];
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return MEMBRE_CS;
		if (chemin === '/api/plan/niveaux') return [];
		if (chemin === '/api/admin/fiches/lots/12') return { ...FICHE_LOT, ventes: etat.ventes };
		if (chemin === '/api/admin/ventes/lots/12') return LOTS;
		return undefined;
	});
	await page.route(/\/api\/admin\/ventes(\/apercu|\/5\/annuler)?$/, (route) => {
		const chemin = new URL(route.request().url()).pathname;
		const corps = route.request().postDataJSON();
		if (chemin.endsWith('/apercu')) return route.fulfill({ json: apercuDe(corps) });
		envois.push({ chemin, corps });
		etat.ventes = chemin.endsWith('/annuler') ? [] : [VENTE];
		return chemin.endsWith('/annuler')
			? route.fulfill({ status: 204 })
			: route.fulfill({ status: 201, json: { id: 5 } });
	});
	await page.goto('/espace-cs/fiches?lot=12');
	await attendreHydratation(page);
	return { envois, section: page.getByRole('region', { name: /Ventes/ }) };
}

/** La recherche des Fiches : un seul compte. */
async function servirLesComptes(page: Page) {
	await page.route(/\/api\/admin\/fiches\/recherche/, (route) =>
		route.fulfill({
			json: {
				lignes: [
					{
						type: 'personne',
						id: 21,
						titre: 'Zoé NOUVEAU',
						sous_titre: 'Copropriétaire résident',
						liens: [],
						sans_compte: false,
						fiche_sans_compte: null,
						compte_ouvert: true,
						attend_son_entree: false,
						nb_a_verifier: 0,
						rang_coproprietaire: null,
						coproprietaire: '',
					},
				],
				filtres: { batiments: [], etages: [], natures: [] },
			},
		}),
	);
}

test('la vente part telle que le récapitulatif l’a montrée, puis s’annule', async ({ page }) => {
	const { envois, section } = await ouvrir(page);
	await expect(section).toContainText('Aucune vente enregistrée.');
	await section.getByRole('button', { name: 'Enregistrer une vente' }).click();

	const enregistrer = section.getByRole('button', { name: 'Enregistrer', exact: true });
	await expect(section).toContainText('Il s’affiche dès qu’un acheteur est renseigné.');
	await expect(enregistrer).toBeDisabled();

	await section.getByLabel('Cave (lot 412)').check();
	await section.getByLabel('Prénom').fill('Zoé');
	await section.getByLabel('Nom ou société').fill('Nouveau');

	//  Les deux lots partent : que devient la vendeuse ? Et sa télécommande d'ailleurs ?
	await expect(section).toContainText('Claire MERCIER n’a plus de lot après cette vente');
	await expect(section).toContainText('Les tantièmes du lot ne changent pas.');
	await expect(enregistrer).toBeDisabled();
	await choisirPastille(page, 'Il reste, comme locataire');
	//  « Il le garde » se dit aussi de l'accès du gestionnaire : la pastille est celle du badge.
	const badge = section.getByRole('radiogroup', { name: /Télécommande T-9/ });
	await choisirPastille(badge, 'Il le garde');
	//  Il gère le lot : il ne vend pas d'office, et le conseil dit pour qui il le fait.
	await expect(section.getByRole('checkbox', { name: 'Jean DURAND' })).not.toBeChecked();
	await expect(section).toContainText('Il reste à répondre aux questions sur le vendeur.');
	await expect(enregistrer).toBeDisabled();
	await choisirPastille(page, 'Oui, pour le vendeur');
	await expect(enregistrer).toBeEnabled();
	await enregistrer.click();

	await expect(section.getByRole('row', { name: /Zoé NOUVEAU/ })).toBeVisible();
	await expect(enregistrer).toHaveCount(0);
	const { empreinte, ...saisie } = envois[0].corps;
	expect(saisie).toMatchObject({
		lot_ids: [12, 13],
		vendeur_ids: [7],
		acheteurs: [{ compte_id: null, nom: 'Nouveau', prenom: 'Zoé' }],
		bailleur: null,
		devenirs: [{ compte_id: 7, devenir: 'locataire' }],
		badges: [{ type_acces: 'telecommande', objet_id: 9, rendu: false }],
		acces: [{ lien_id: 44, fin: true }],
	});
	//  L'empreinte est celle de CETTE saisie, pas d'un récapitulatif plus ancien.
	expect(JSON.parse(empreinte)).toEqual(saisie);

	await section.getByRole('button', { name: 'Annuler la vente' }).click();
	const question = page.getByRole('dialog');
	await expect(question).toContainText('Les personnes concernées sont prévenues.');
	expect(envois).toHaveLength(1);
	await question.getByRole('button', { name: 'Annuler la vente' }).click();
	await expect(section).toContainText('Aucune vente enregistrée.');
	expect(envois[1].chemin).toBe('/api/admin/ventes/5/annuler');
});

test('un acheteur inscrit se choisit, et le bail se confie à l’un des deux', async ({ page }) => {
	const { envois, section } = await ouvrir(page);
	await servirLesComptes(page);
	await section.getByRole('button', { name: 'Enregistrer une vente' }).click();
	await section.getByRole('searchbox').fill('nouv');
	await section.getByRole('button', { name: /Zoé NOUVEAU/ }).click();
	await expect(section).toContainText('✓ Zoé NOUVEAU');

	await section.getByRole('button', { name: 'Ajouter un acheteur' }).click();
	await section.getByLabel('Nom ou société').fill('Durand');
	await section.getByLabel('Qui reprend le bail en cours ?').selectOption('Durand');
	await choisirPastille(page, 'Rendu, ou à récupérer');
	await choisirPastille(page, 'Non, il le garde');
	const enregistrer = section.getByRole('button', { name: 'Enregistrer', exact: true });
	await expect(enregistrer).toBeEnabled();
	await enregistrer.click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0].corps).toMatchObject({
		lot_ids: [12],
		acheteurs: [
			{ compte_id: 21, nom: null, prenom: null },
			{ compte_id: null, nom: 'Durand', prenom: null },
		],
		bailleur: 1,
		badges: [{ rendu: true }],
		acces: [{ lien_id: 44, fin: false }],
	});
});

test('une vente suivie d’un autre changement dit pourquoi elle ne s’annule plus', async ({
	page,
}) => {
	const motif = 'Un badge a été remis à quelqu’un depuis la vente.';
	const { section } = await ouvrir(page, [{ ...VENTE, annulable: false, motif }]);
	await expect(section).toContainText(motif);
	await expect(section.getByRole('button', { name: 'Annuler la vente' })).toHaveCount(0);
});

test('le conseil reconnaît l’acheteur noté sans compte, et copie ce qu’il lui remet', async ({
	page,
}) => {
	const attendue: VenteFiche = {
		...VENTE,
		acheteurs: ['SCI LES TILLEULS'],
		sans_compte: [ATTENDU],
		a_remettre: { fr: 'Ce que le site sait de vous', en: 'What the website knows about you' },
	};
	const { section } = await ouvrir(page, [attendue]);
	await servirLesComptes(page);
	const confirmations: unknown[] = [];
	await page.route('**/api/admin/ventes/5/acheteurs/31', (route) => {
		confirmations.push(route.request().postDataJSON());
		return route.fulfill({ status: 204 });
	});
	await section.getByRole('button', { name: 'Copier le texte français' }).click();
	await expect(page.getByText(/Texte copié|Copie impossible/)).toBeVisible();

	await section.getByRole('button', { name: 'Choisir son compte' }).click();
	await section.getByRole('searchbox').fill('nouv');
	await section.getByRole('button', { name: /Zoé NOUVEAU/ }).click();
	const question = page.getByRole('dialog');
	await expect(question).toContainText('Zoé NOUVEAU est bien l’acheteur noté « SCI LES TILLEULS »');
	expect(confirmations).toEqual([]);
	await question.getByRole('button', { name: 'C’est l’acheteur' }).click();
	await expect.poll(() => confirmations).toEqual([{ compte_id: 21 }]);
});

test('le nom noté se corrige ou s’efface à la demande de l’acheteur', async ({ page }) => {
	const { section } = await ouvrir(page, [
		{ ...VENTE, sans_compte: [ATTENDU], a_remettre: { fr: 'a', en: 'b' } },
	]);
	const envois: unknown[] = [];
	await page.route('**/api/admin/ventes/5/acheteurs/31', (route) => {
		expect(route.request().method()).toBe('PATCH');
		envois.push(route.request().postDataJSON());
		return route.fulfill({ status: 204 });
	});
	const ouvrirLeNom = () =>
		section.getByRole('button', { name: 'Corriger ou effacer le nom' }).click();
	await ouvrirLeNom();
	const nom = section.getByLabel('Nom ou société');
	await expect(nom).toHaveValue('SCI LES TILLEULS');
	await nom.fill('');
	await expect(section.getByRole('button', { name: 'Enregistrer', exact: true })).toBeDisabled();
	await nom.fill('SCI LES TILLEULS 2');
	await section.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois).toEqual([{ nom: 'SCI LES TILLEULS 2', prenom: '' }]);

	await ouvrirLeNom();
	await section.getByRole('button', { name: 'Effacer le nom' }).click();
	const question = page.getByRole('dialog');
	await expect(question).toContainText('ne pourra plus reconnaître l’acheteur');
	expect(envois).toHaveLength(1);
	await question.getByRole('button', { name: 'Effacer le nom' }).click();
	await expect.poll(() => envois.at(-1)).toEqual({ nom: null, prenom: null });
});

test('le formulaire et la liste tiennent dans la largeur @mise-en-page', async ({ page }) => {
	const { section } = await ouvrir(page, [
		{
			...VENTE,
			sans_compte: [ATTENDU],
			a_remettre: { fr: 'a', en: 'b' },
		},
	]);
	await section.getByRole('button', { name: 'Enregistrer une vente' }).click();
	await section.getByLabel('Nom ou société').fill('Nouveau');
	await expect(section).toContainText('Les tantièmes du lot ne changent pas.');
	await page.screenshot({ path: test.info().outputPath('vente.png'), fullPage: true });
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page);
});
