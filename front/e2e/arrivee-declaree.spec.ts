/*
 *  **Dire son arrivée ou son achat, et ce que le conseil en fait** (#4130).
 *
 *  Ce que le test tient :
 *    1. à l'inscription, rien de plus n'est obligatoire : le compte part sans une réponse ; la
 *       question se lit sans déplier et « Oui » dit ce qu'il déclenche (#4342) ; le bloc n'existe ni pour un syndic, ni pour un mandataire, ni pour un aidant ;
 *    2. une question ne paraît que si la réponse d'avant la rend utile, et ce qu'une réponse a
 *       masqué ne part pas ;
 *    3. au profil, les réponses se relisent et se corrigent ; la démarche d'arrivée reprend le nom
 *       pour l'interphone, jamais l'ancien copropriétaire comme ancien résident ;
 *    4. à la validation, le conseil lit « non précisé », la case « nouvel arrivant » est reprise,
 *       et aucun lot de société ne se rattache sans être coché ; le message au groupe est coché
 *       d'avance, et ce qui part est ce que la case montre ;
 *    5. la fiche mène à la vente ou au bail prérempli, bien par bien ;
 *       « Précédent » ne rouvre pas une saisie finie ; un compte fermé n'a plus rien à enregistrer ;
 *    6. rien ne déborde en largeur au téléphone (`@mise-en-page`).
 */
import type { Page } from '@playwright/test';
import type { ArriveeDuConseil, ArriveeSaisie } from '../src/lib/api';
import {
	attendreHydratation,
	choisirPastille,
	expect,
	MEMBRE_CS,
	retenirApi,
	simulerApi,
	test,
} from './aides';
import { enregistrerLArrivant } from './bail-donnees';
import { attendreSansDefilementHorizontal, elargirLeTexte } from './defilement';
import { FICHE_LOT, FICHE_PERSONNE } from './fiches-conseil-donnees';
import { lot } from './lot-donnees';
import { ARRIVEE_NON_DITE } from './reponses-par-defaut';

const ACHAT: ArriveeDuConseil = {
	...ARRIVEE_NON_DITE,
	renseignee: true,
	achat: true,
	date_arrivee: '2026-12-01',
	ancien_coproprietaire: 'Luc MARTIN',
	achat_a_plusieurs: false,
	biens: [
		{
			id: 1,
			nature: 'logement',
			numero: '214',
			traite: false,
			lots: [{ id: 12, nom_du_lot: 'Logement (lot 214)' }],
		},
		{ id: 2, nature: 'cave', numero: null, traite: false, lots: [] },
	],
};

const pastille = (page: Page, question: string | RegExp, reponse: 'Oui' | 'Non') =>
	choisirPastille(page.getByRole('radiogroup', { name: question }), reponse);

/** Les corps envoyés à ce chemin, dans l'ordre. */
function releverEnvois(page: Page, chemin: string): Record<string, unknown>[] {
	const envois: Record<string, unknown>[] = [];
	page.on('request', (r) => {
		if (r.method() !== 'GET' && new URL(r.url()).pathname === chemin) envois.push(r.postDataJSON());
	});
	return envois;
}

async function ouvrirInscription(page: Page, profil: string) {
	await simulerApi(page);
	const envois = releverEnvois(page, '/api/auth/register');
	await page.goto('/auth/inscription');
	await attendreHydratation(page);
	await page.getByLabel(/Profil d'utilisateur/).selectOption({ label: profil });
	await page.locator('#prenom').fill('Zoé');
	await page.locator('#nom').fill('Nouveau');
	await page.locator('#email').fill('zoe@exemple.test');
	await page.locator('#password').fill('Un-Mot-De-Passe-9');
	await page.getByRole('checkbox', { name: /politique de confidentialité/ }).check();
	const creer = async () => {
		await page.getByRole('button', { name: 'Créer mon compte' }).click();
		await expect(page.getByText('Demande envoyée !')).toBeVisible();
		return envois[0].arrivee as ArriveeSaisie | undefined;
	};
	return { bloc: page.locator('.bloc-arrivee'), creer };
}

test('le compte se crée sans une réponse, et le bloc dit pourquoi répondre', async ({ page }) => {
	const { bloc, creer } = await ouvrirInscription(page, 'Copropriétaire résident');
	await expect(bloc).toContainText(
		'Pour aller plus vite : le conseil validera votre compte plus facilement. Vous pourrez aussi répondre plus tard.',
	);
	//  Rien à déplier : la question est là, et dit la différence avec « créer son compte ».
	await expect(bloc.getByRole('radiogroup', { name: /Emménagez-vous/ })).toBeVisible();
	await expect(bloc).toContainText('créez seulement votre compte');
	expect(await creer()).toBeUndefined();
});

test('« Oui, j’emménage » dit ce que l’accueil déclenche, groupe WhatsApp compris', async ({
	page,
}) => {
	const { bloc } = await ouvrirInscription(page, 'Locataire');
	const suite = bloc.getByText(/groupe WhatsApp de la résidence/);
	await expect(suite).toHaveCount(0);
	await pastille(page, /Emménagez-vous/, 'Oui');
	await expect(suite).toContainText('nom et bâtiment seulement');
	await expect(suite).toContainText('si vous ne voulez pas y être annoncé');
	await pastille(page, /Emménagez-vous/, 'Non');
	await expect(suite).toHaveCount(0);
});

for (const profil of ['Syndic', 'Mandataire', 'Aidant (proche)']) {
	test(`${profil} : aucune question sur l’arrivée`, async ({ page }) => {
		const { bloc } = await ouvrirInscription(page, profil);
		await expect(bloc).toHaveCount(0);
	});
}

test('un acheteur : les questions suivent ses réponses, et ce qui est masqué ne part pas', async ({
	page,
}) => {
	const { bloc, creer } = await ouvrirInscription(page, 'Copropriétaire résident');
	await expect(bloc.getByRole('radio', { checked: true })).toHaveCount(0);
	await expect(bloc.getByLabel('Date de l’achat')).toHaveCount(0);
	await expect(bloc.locator('.requis, [required]')).toHaveCount(0);

	await pastille(page, 'Emménagez-vous dans la résidence ?', 'Oui');
	await bloc.getByLabel(/interphone et la boîte/).fill('Nouveau-Durand');
	await pastille(page, 'Avez-vous acheté récemment ?', 'Oui');
	await bloc.getByLabel('Date de l’achat').fill('2026-12-01');
	await bloc.getByLabel('Logement').check();
	await bloc.getByLabel(/Numéro/).fill('214');
	await bloc.getByLabel('Parking').check();
	await bloc
		.getByLabel(/Numéro/)
		.last()
		.fill('12, 13');
	await pastille(page, 'Est-ce un achat à plusieurs ?', 'Oui');
	await pastille(page, /société/, 'Oui');
	await bloc.getByLabel('Nom de la société').fill('SCI LES TILLEULS');
	//  Il se reprend : il n'a pas emménagé. Le nom pour l'interphone ne part plus.
	await pastille(page, 'Emménagez-vous dans la résidence ?', 'Non');
	expect(await creer()).toEqual({
		emmenage: false,
		achat: true,
		date_arrivee: '2026-12-01',
		ancien_coproprietaire: null,
		achat_a_plusieurs: true,
		nom_interphone: null,
		biens: [
			{ nature: 'logement', numero: '214' },
			{ nature: 'parking', numero: '12' },
			{ nature: 'parking', numero: '13' },
		],
		societe: 'SCI LES TILLEULS',
	});
});

test('un locataire dit le début de son bail ; on ne lui parle ni d’achat ni de société', async ({
	page,
}) => {
	const { bloc, creer } = await ouvrirInscription(page, 'Locataire');
	await expect(bloc.getByRole('radiogroup')).toHaveCount(1);
	await pastille(page, 'Emménagez-vous dans la résidence ?', 'Oui');
	await bloc.getByLabel('Début du bail').fill('2026-12-15');
	await expect(bloc.getByLabel('Ancien copropriétaire')).toHaveCount(0);
	await page.getByLabel(/Nom du propriétaire/).fill('Durand');
	const { emmenage, achat, date_arrivee } = (await creer())!;
	expect({ emmenage, achat, date_arrivee }).toEqual({
		emmenage: true,
		achat: null,
		date_arrivee: '2026-12-15',
	});
});

/** Le profil de ce statut, l'API retenant ce qui est enregistré. */
async function ouvrirProfil(page: Page, dite: ArriveeDuConseil) {
	const etat = { dite };
	const envois = releverEnvois(page, '/api/auth/mon-arrivee');
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me')
			return { ...MEMBRE_CS, statut: 'copropriétaire_résident', demarche_arrivant: null };
		if (chemin === '/api/auth/batiments') return [{ id: 7, numero: '7' }];
		if (chemin === '/api/auth/mon-arrivee') return etat.dite;
	});
	await page.goto('/profil');
	await attendreHydratation(page);
	const carte = page.locator('section', {
		has: page.getByRole('heading', { name: 'Votre arrivée ou votre achat' }),
	});
	return { etat, envois, carte };
}

test('au profil : répondre plus tard, relire, corriger', async ({ page }) => {
	const { etat, envois, carte } = await ouvrirProfil(page, ARRIVEE_NON_DITE);
	await carte.getByRole('button', { name: 'Répondre' }).click();
	//  La société se modifie avec les informations personnelles, sur la même page.
	await expect(carte.getByRole('radiogroup')).toHaveCount(2);
	await pastille(page, 'Avez-vous acheté récemment ?', 'Oui');
	etat.dite = ACHAT;
	await carte.getByRole('button', { name: 'Enregistrer' }).click();
	await expect(carte).toContainText('Luc MARTIN');
	expect(envois[0]).toMatchObject({ achat: true, emmenage: null });
	expect(envois[0]).not.toHaveProperty('societe');

	await carte.getByRole('button', { name: 'Modifier' }).click();
	await expect(carte.getByLabel('Ancien copropriétaire')).toHaveValue('Luc MARTIN');
	await expect(carte.getByLabel('Cave')).toBeChecked();
});

test('au profil : effacer ses réponses envoie une déclaration vide, après confirmation', async ({
	page,
}) => {
	const { etat, envois, carte } = await ouvrirProfil(page, ACHAT);
	await carte.getByRole('button', { name: 'Effacer mes réponses' }).click();
	etat.dite = ARRIVEE_NON_DITE;
	await page.getByRole('dialog').getByRole('button', { name: 'Effacer mes réponses' }).click();
	await expect(carte.getByRole('button', { name: 'Répondre' })).toBeVisible();
	expect(envois).toHaveLength(1);
	const { biens, ...reponses } = envois[0];
	expect(biens).toEqual([]);
	expect(Object.values(reponses).every((v) => v === null)).toBe(true);
	expect(envois[0]).not.toHaveProperty('societe');
});

test('la démarche est envoyée : le nom pour l’interphone ne se demande plus', async ({ page }) => {
	const { carte } = await ouvrirProfil(page, {
		...ACHAT,
		emmenage: true,
		interphone_inutile: true,
	});
	await carte.getByRole('button', { name: 'Modifier' }).click();
	await expect(carte.getByLabel('Date de l’achat')).toBeVisible();
	await expect(carte.getByLabel(/interphone et la boîte/)).toHaveCount(0);
});

test('un lot est déjà rattaché : l’ancien copropriétaire ne se demande plus', async ({ page }) => {
	const { carte } = await ouvrirProfil(page, {
		...ACHAT,
		ancien_coproprietaire: null,
		ancien_inutile: true,
	});
	await carte.getByRole('button', { name: 'Modifier' }).click();
	await expect(carte.getByLabel('Date de l’achat')).toBeVisible();
	await expect(carte.getByLabel('Ancien copropriétaire')).toHaveCount(0);
});

test('la démarche d’arrivée reprend le nom pour l’interphone, pas l’ancien copropriétaire', async ({
	page,
}) => {
	await ouvrirProfil(page, { ...ACHAT, emmenage: true, nom_interphone: 'Nouveau-Durand' });
	const demarches = releverEnvois(page, '/api/admin/me/accueil-arrivant');
	const section = page.locator('section', {
		has: page.getByRole('heading', { name: 'Démarche Nouvel Arrivant' }),
	});
	await expect(section.getByLabel(/interphone et la boîte/)).toHaveValue('Nouveau-Durand');
	await section.getByLabel(/Bâtiment/).selectOption({ index: 1 });
	await section.getByRole('checkbox', { name: 'Je ne sais pas' }).check();
	await section.getByRole('button', { name: /nouvel arrivant/i }).click();
	await expect.poll(() => demarches.length).toBe(1);
	expect(JSON.stringify(demarches[0])).not.toContain('MARTIN');
});

const EN_ATTENTE = {
	...MEMBRE_CS,
	id: 8,
	nom_affiche: 'Zoé NOUVEAU',
	statut: 'copropriétaire_résident',
};
const LIGNE = {
	import_id: 40,
	nom_du_fichier: 'SCI LES TILLEULS',
	nom_du_lot: 'Appartement 214',
};

/** `apresLesReponses` : ce qu'un test retient par-dessus l'API simulée, avant que l'écran s'ouvre. */
async function ouvrirValidation(page: Page, apresLesReponses?: () => Promise<void>) {
	const ordre: string[] = [];
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/admin/comptes-en-attente') return [EN_ATTENTE];
		if (chemin === '/api/admin/utilisateurs/8/arrivee')
			return {
				...ACHAT,
				emmenage: true,
				achat_a_plusieurs: null,
				societe: 'SCI LES TILLEULS',
				lignes_de_la_societe: [LIGNE],
			};
		if (chemin === '/api/admin/utilisateurs/8/accueil-arrivant')
			return { ok: true, groupe: 'programme' };
		if (/valider|comptes-en-attente\/8|utilisateurs\/8\/traiter/.test(chemin)) return {};
	});
	page.on('request', (r) => {
		if (r.method() !== 'GET' && r.url().includes('/api/admin/'))
			ordre.push(new URL(r.url()).pathname);
	});
	await apresLesReponses?.();
	await page.goto('/espace-cs');
	await attendreHydratation(page);
	const ligne = page.locator('.pending-row', { hasText: 'Zoé NOUVEAU' });
	await ligne.getByRole('button', { name: /Approuver/ }).click();
	return ordre;
}

test('à la validation : « non précisé », nouvel arrivant repris, société jamais cochée d’avance', async ({
	page,
}) => {
	const ordre = await ouvrirValidation(page);
	await expect(page.getByText('Luc MARTIN')).toBeVisible();
	await expect(page.locator('dd', { hasText: 'non précisé' }).first()).toBeVisible();
	await expect(page.getByRole('checkbox', { name: /arrivant/i })).toBeChecked();
	await expect(page.getByRole('checkbox', { name: 'Partager sur le groupe' })).toBeChecked();
	const lot = page.getByRole('checkbox', { name: /Appartement 214.*SCI LES TILLEULS/ });
	await expect(lot).not.toBeChecked();
	await page.screenshot({ path: test.info().outputPath('validation.png'), fullPage: true });
	await lot.check();
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	//  Les lots se rattachent APRÈS la validation : le serveur refuse un compte en attente.
	await expect
		.poll(() => ordre)
		.toEqual([
			'/api/admin/comptes/8/traiter',
			'/api/admin/utilisateurs/8/societe/confirmer',
			'/api/admin/utilisateurs/8/accueil-arrivant',
		]);
});

for (const confirme of [true, false])
	test(`à la validation : le message au groupe part si la case ${confirme ? 'reste' : 'n’est plus'} cochée`, async ({
		page,
	}) => {
		const accueils = releverEnvois(page, '/api/admin/utilisateurs/8/accueil-arrivant');
		await ouvrirValidation(page);
		const groupe = page.getByRole('checkbox', { name: 'Partager sur le groupe' });
		await expect(groupe).toBeChecked();
		if (!confirme) await groupe.uncheck();
		await page.getByRole('button', { name: 'Enregistrer' }).click();
		await expect.poll(() => accueils.length).toBe(1);
		expect(accueils[0]).toMatchObject({ partager_whatsapp: confirme });
		//  L'écran dit ce que le serveur rend, pas ce que la case montrait.
		await expect(page.getByText('Le message de bienvenue part vers le groupe.')).toBeVisible();
	});

for (const emmenage of [true, false])
	test(`à la validation : la case choisie avant la lecture reste celle du conseil (« ${emmenage ? 'oui' : 'non'} » lu ensuite)`, async ({
		page,
	}) => {
		const lue: ArriveeDuConseil = { ...ACHAT, emmenage };
		let relacher = () => {};
		await ouvrirValidation(page, async () => {
			const arrivee = (chemin: string) => chemin === '/api/admin/utilisateurs/8/arrivee';
			relacher = await retenirApi(page, arrivee, () => lue);
		});
		const caseArrivant = page.getByRole('checkbox', { name: /arrivant/i });
		await caseArrivant.check();
		if (emmenage) await caseArrivant.uncheck();
		relacher();
		await expect(page.getByText('Luc MARTIN')).toBeVisible();
		await expect(caseArrivant).toBeChecked({ checked: !emmenage });

		//  Une réponse complétée ENSUITE règle la case : « non » → « oui », et l'inverse.
		await page.getByRole('button', { name: 'Compléter' }).click();
		await pastille(page, 'A-t-elle emménagé récemment ?', emmenage ? 'Non' : 'Oui');
		lue.emmenage = !emmenage;
		await caseArrivant.setChecked(emmenage);
		await page.getByRole('button', { name: 'Enregistrer' }).first().click();
		await expect(caseArrivant).toBeChecked({ checked: !emmenage });
	});

/** Un autre écran par un lien de l'application, puis « Précédent ». */
async function partirEtRevenir(page: Page) {
	const depart = page.url();
	//  Au téléphone, le menu qui porte ce lien est replié.
	await page.locator('a[href^="/profil"]').first().dispatchEvent('click');
	await expect(page).toHaveURL(/\/profil/);
	await page.goBack();
	await expect(page).toHaveURL(depart);
	await attendreHydratation(page);
}

/** La fiche de cette personne, et celle du lot 12. */
async function ouvrirFiche(
	page: Page,
	statut: string,
	dite: ArriveeDuConseil,
	adresse: string,
	actif = true,
) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return MEMBRE_CS;
		if (chemin === '/api/plan/niveaux') return [];
		if (chemin === '/api/admin/fiches/lots/12') return FICHE_LOT;
		if (/^\/api\/admin\/fiches\/personnes\/\d+$/.test(chemin))
			return {
				...FICHE_PERSONNE,
				compte: { ...FICHE_PERSONNE.compte, nom_affiche: 'Zoé NOUVEAU', statut, actif },
			};
		if (/\/arrivee(\/traiter)?$/.test(chemin)) return dite;
		if (chemin === '/api/admin/ventes/lots/12')
			return [{ id: 12, nom_du_lot: 'Logement (lot 214)', coproprietaires: [] }];
		if (chemin === '/api/lots/admin/tous') return [lot({ id: 12, numero: '214' })];
	});
	await page.goto(adresse);
	await attendreHydratation(page);
}

test('la fiche mène à la vente préremplie, et un bien se dit traité', async ({ page }) => {
	const traites = releverEnvois(page, '/api/admin/utilisateurs/7/arrivee/traiter');
	await ouvrirFiche(page, 'copropriétaire_bailleur', ACHAT, '/espace-cs/fiches?personne=7');
	const section = page.getByRole('region', { name: 'Arrivée ou achat' });
	const cave = section.getByRole('listitem').filter({ hasText: 'Cave' });
	await expect(cave).toContainText('Lot à retrouver');
	await page.screenshot({ path: test.info().outputPath('fiche.png'), fullPage: true });
	await cave.getByRole('button', { name: 'Traité' }).click();
	await expect.poll(() => traites).toEqual([{ bien_id: 2 }]);

	await section.getByRole('link', { name: 'Enregistrer la vente : Logement (lot 214)' }).click();
	const vente = page.getByRole('region', { name: /Ventes/ });
	await expect(vente).toContainText('Luc MARTIN');
	await expect(vente).toContainText('✓ Zoé NOUVEAU');
	await expect(vente.getByLabel('Date de la vente')).toHaveValue('2026-12-01');
	await page.screenshot({ path: test.info().outputPath('vente.png'), fullPage: true });
});

test('un achat à venir : la vente s’ouvre sans date', async ({ page }) => {
	const aVenir = { ...ACHAT, date_arrivee: '2999-01-01' };
	await ouvrirFiche(page, 'copropriétaire_bailleur', aVenir, '/espace-cs/fiches?lot=12&acheteur=7');
	const vente = page.getByRole('region', { name: /Ventes/ });
	await expect(vente).toContainText('✓ Zoé NOUVEAU');
	await expect(vente.getByLabel('Date de la vente')).toHaveValue('');
	//  Refermée, elle ne se rouvre ni au rechargement, ni par « Précédent ».
	await vente.getByRole('button', { name: 'Annuler', exact: true }).click();
	await expect(page).toHaveURL(/fiches\?lot=12$/);
	await partirEtRevenir(page);
	await expect(vente).toBeVisible();
	await expect(vente.getByLabel('Date de la vente')).toHaveCount(0);
});

test('un locataire : le bail s’ouvre avec lui, sa date et son lot', async ({ page }) => {
	const arrive: ArriveeDuConseil = {
		...ACHAT,
		achat: null,
		emmenage: true,
		ancien_coproprietaire: null,
		biens: [ACHAT.biens[0]],
	};
	await ouvrirFiche(page, 'locataire', arrive, '/espace-cs/fiches?personne=7');
	await page.getByRole('link', { name: 'Préparer le bail : Logement (lot 214)' }).click();
	await expect(page.getByLabel("Date d'entrée")).toHaveValue('2026-12-01');
	await expect(page.getByRole('checkbox', { name: /214/ })).toBeChecked();
	expect(await enregistrerLArrivant(page)).toMatchObject({
		lot_ids: [12],
		locataire_id: 7,
		date_entree: '2026-12-01',
	});
	await expect(page).toHaveURL(/\/espace-cs\/baux$/);
	//  Rouvert, il ferait enregistrer un second bail.
	await partirEtRevenir(page);
	await expect(page.getByLabel("Date d'entrée")).toHaveCount(0);
});

test('compte fermé : la fiche n’offre plus ni vente ni bail', async ({ page }) => {
	await ouvrirFiche(page, 'locataire', ACHAT, '/espace-cs/fiches?personne=7', false);
	const section = page.getByRole('region', { name: 'Arrivée ou achat' });
	await expect(section).toContainText('rien à enregistrer');
	await expect(section.getByRole('link')).toHaveCount(0);
	await expect(section.getByRole('button', { name: 'Traité' }).first()).toBeVisible();
});

test('un bien dit traité ne décoche pas les lots de la société', async ({ page }) => {
	const dite = { ...ACHAT, societe: 'SCI LES TILLEULS', lignes_de_la_societe: [LIGNE] };
	await ouvrirFiche(page, 'copropriétaire_bailleur', dite, '/espace-cs/fiches?personne=7');
	const section = page.getByRole('region', { name: 'Arrivée ou achat' });
	const lotDeSociete = section.getByRole('checkbox', { name: /Appartement 214/ });
	await lotDeSociete.check();
	await section.getByRole('button', { name: 'Traité' }).last().click();
	await expect(page.getByText('Noté comme traité')).toBeVisible();
	await expect(lotDeSociete).toBeChecked();
});

test('le bloc et la fiche tiennent dans la largeur @mise-en-page', async ({ page }) => {
	const { bloc } = await ouvrirInscription(page, 'Copropriétaire résident');
	await pastille(page, 'Emménagez-vous dans la résidence ?', 'Oui');
	await pastille(page, 'Avez-vous acheté récemment ?', 'Oui');
	await bloc.getByLabel('Logement').check();
	await pastille(page, /société/, 'Oui');
	await page.screenshot({ path: test.info().outputPath('inscription.png'), fullPage: true });
	await elargirLeTexte(page);
	await attendreSansDefilementHorizontal(page);
});
