/*
 *  **L'annuaire de l'espace CS — conseil syndical et syndic.**
 *
 *  Extrait de `espace-cs/+page.svelte` le 29/09/2026 (#779, modularité) :
 *  `AnnuaireConseil`, `AnnuaireSyndic`, et les rapprochements par le nom dans
 *  `#lib/annuaire-rapprochement`. Un découpage ne change pas un comportement —
 *  ce test le vérifie sur le VRAI écran, API simulée :
 *
 *  • les deux sections s'amorcent seules et rendent leurs membres, avec les
 *    pastilles de rôle HABILLÉES (leur style a changé de fichier : une pastille
 *    nue ne lèverait rien, v2.67.11) ;
 *  • un prénom et un NOM saisis lient le membre à un inscrit (#4368), et le NOM le
 *    localise — le SERVEUR le dit
 *    depuis #2522 (`GET /admin/annuaire/rapprochement`) —, et c'est ce qui PART ;
 *  • le syndic refuse un membre sans téléphone, sans rien envoyer.
 *
 *  Depuis le 02/10/2026 (#1539), les deux listes passent par `AnnuaireMembres`,
 *  qui RELAIE les emplacements de `CarteMembre`. D'où trois cas de plus, sur ce
 *  qu'une factorisation perd sans un mot : le détail propre du conseil (un
 *  emplacement relayé paraît toujours rempli), l'ordre du syndic et son
 *  interlocuteur principal, et l'en-tête qui envoie la liste entière.
 *
 *  Et depuis #4386, ce que le conseil fait d'un lien : la fiche nomme l'inscrit lié,
 *  « Délier » se dit au serveur, et une fiche liée devenue celle d'un autre se
 *  confirme avant de partir.
 */
import type { Locator, Page } from '@playwright/test';
import type { Rapprochement } from '#lib/api/index.ts';
import { attendreHydratation, expect, retenirApi, simulerApi, test } from './aides';
import { sectionAnnuaire } from './sections';
import { nomServi } from './noms-servis';

const CS = {
	ag_annee: 2025,
	ag_date: '2025-06-12',
	whatsapp_url: '',
	//  La forme RÉELLE de `membres_du_conseil(pour_administration=True)` —
	//  identifiant compris : c'est lui qui fait réconcilier le PUT (#1680).
	membres: [
		{
			id: 31,
			genre: 'Mme',
			prenom: 'Anne',
			nom: 'Durand',
			nom_affiche: nomServi({ prenom: 'Anne', nom: 'Durand' }),
			batiment_id: 2,
			batiment_nom: '2',
			etage: 3,
			est_gestionnaire_site: false,
			est_president: true,
			photo_url: null,
			ordre: 0,
			user_id: null,
		},
	],
};
const SYNDIC = {
	nom_syndic: 'Cabinet Exemple',
	nom_syndic_source: 'saisie',
	membres: [
		{
			genre: 'M.',
			prenom: 'Paul',
			nom: 'Martin',
			nom_affiche: nomServi({ prenom: 'Paul', nom: 'Martin' }),
			fonction: 'Gestionnaire',
			telephone: '0102030405',
			est_principal: true,
		},
	],
};
//  Ce que le serveur rapproche (`Rapprochement`) : le logement de « Bernard », au
//  1er étage du bâtiment 4 ; et l'inscrit 42 pour « Jean Bernard » seulement (#4368).
//  L'étage en clair est SERVI (`etage_libelle`, #2633) : l'écran le lit.
const RAPPROCHE: Rapprochement = {
	user_id: 42,
	batiment_id: 4,
	batiment_nom: '4',
	etage: 1,
	etage_libelle: '1er étage',
	inscrit_nom_affiche: nomServi({ prenom: 'Jean', nom: 'Bernard' }),
	lien_a_revoir: false,
};
const RIEN: Rapprochement = {
	user_id: null,
	batiment_id: null,
	batiment_nom: null,
	etage: null,
	etage_libelle: '',
	inscrit_nom_affiche: null,
	lien_a_revoir: false,
};

function rapproche(p: URLSearchParams): Rapprochement {
	const lie = p.get('nom') === 'Bernard' && p.get('prenom') === 'Jean';
	const loge = p.get('nom') === 'Bernard' && p.get('localiser') === 'true';
	return {
		...(loge ? RAPPROCHE : RIEN),
		user_id: lie ? RAPPROCHE.user_id : null,
		inscrit_nom_affiche: lie ? RAPPROCHE.inscrit_nom_affiche : null,
		//  La règle du serveur, pour le seul compte lié de ces essais (`LIEE`).
		lien_a_revoir:
			p.get('user_id') === '7' && p.get('nom') !== 'Durand' && p.get('prenom') !== 'Anne',
	};
}

//  Ce que l'écran envoie, tel que les assertions le lisent.
type Envoi = {
	chemin: string;
	corps: {
		membres: { id?: number; nom: string; user_id?: number | null; lien_retire?: boolean }[];
	};
};

/** Enregistre la section, et attend l'unique envoi qui en part. */
async function enregistrer(section: Locator, envois: Envoi[]): Promise<void> {
	await section.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois.length).toBe(1);
}

async function ouvrir(
	page: Page,
	syndic: typeof SYNDIC = SYNDIC,
	conseil: object = CS,
): Promise<Envoi[]> {
	const envois: Envoi[] = [];
	page.on('request', (r) => {
		const chemin = new URL(r.url()).pathname;
		if (r.method() === 'PUT' && chemin.startsWith('/api/'))
			envois.push({ chemin, corps: r.postDataJSON() });
	});
	await simulerApi(page, (chemin, adresse) => {
		if (chemin === '/api/admin/annuaire/cs') return conseil;
		if (chemin === '/api/admin/annuaire/syndic') return syndic;
		if (chemin === '/api/admin/annuaire/rapprochement')
			return rapproche(new URL(adresse).searchParams);
		if (chemin === '/api/auth/batiments') return [{ id: 4, numero: '4' }];
	});
	await page.goto('/espace-cs/annuaire');
	await attendreHydratation(page);
	return envois;
}

test('les deux sections rendent leurs membres, pastilles de rôle habillées', async ({ page }) => {
	await ouvrir(page);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await expect(conseil).toContainText('AG 2025');
	await expect(conseil).toContainText('DURAND');
	const president = conseil.locator('.summary-role-badge-president');
	await expect(president).toHaveText(/Président/);
	//  Habillée : fond de la teinte d'avertissement, pas le transparent d'une classe nue.
	await expect(president).toHaveCSS('background-color', 'rgb(253, 243, 224)');

	const syndic = sectionAnnuaire(page, 'Syndic');
	await expect(syndic).toContainText('MARTIN');
	await expect(syndic.locator('.summary-role-badge-principal')).toHaveText(
		/Interlocuteur principal/,
	);
	await expect(syndic.locator('.summary-fonction')).toHaveText('Gestionnaire');
});

/** Les deux champs du nom de la fiche ouverte, et ce qu'elle dit du lien. */
const ficheOuverte = (section: Locator) => ({
	prenom: section.getByPlaceholder('Prénom', { exact: true }),
	nom: section.getByPlaceholder('NOM', { exact: true }),
	lie: section.getByText(/🔗 Inscrit lié/),
	personne: section.getByText(/Aucun inscrit lié/),
	delier: section.getByRole('button', { name: 'Délier' }),
});

/** « + Nouveau membre CS », et ses deux champs du nom. */
async function nouveauMembre(page: Page) {
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: /Nouveau membre CS/ }).click();
	return { conseil, ...ficheOuverte(conseil) };
}

test('un nom saisi lie l’inscrit, localise le membre, et c’est ce qui part', async ({ page }) => {
	const envois = await ouvrir(page);
	const { conseil, prenom, nom, lie, personne } = await nouveauMembre(page);
	await nom.fill('Bernard');
	await expect(conseil.locator('.localisation-info')).toContainText('Bât. 4 — 1er étage');
	//  Le NOM seul loge, il ne lie personne — et rien ne se dit avant le prénom.
	await expect(lie).toHaveCount(0);
	await expect(personne).toHaveCount(0);
	await prenom.fill('Jean');
	await expect(lie).toBeVisible();
	//  La réponse ne recrée pas la carte : on continue de taper dans le même champ.
	await expect(prenom).toBeFocused();
	await expect(conseil.locator('.localisation-info')).toContainText('Bât. 4 — 1er étage');

	await enregistrer(conseil, envois);
	expect(envois[0].chemin).toBe('/api/admin/annuaire/cs');
	const ajoute = envois[0].corps.membres.find((m) => m.nom === 'Bernard');
	expect(ajoute).toMatchObject({ user_id: 42, batiment_id: 4, batiment_nom: '4', etage: 1 });
});

test('un inscrit trouvé en chemin ne reste pas lié à un autre prénom', async ({ page }) => {
	//  « Jean » désigne l'inscrit 42 ; « Jean-Baptiste » est quelqu'un d'autre (#4368).
	const envois = await ouvrir(page);
	const { conseil, prenom, nom, lie, personne } = await nouveauMembre(page);
	await nom.fill('Bernard');
	await prenom.fill('Jean');
	await expect(lie).toBeVisible();
	await prenom.fill('Jean-Baptiste');
	await expect(personne).toBeVisible();
	await expect(lie).toHaveCount(0);
	await enregistrer(conseil, envois);
	const ajoute = envois[0].corps.membres.find((m) => m.nom === 'Bernard');
	expect(ajoute).toMatchObject({ user_id: null, batiment_id: 4 });
});

test('un lien enregistré survit à la correction du prénom', async ({ page }) => {
	//  Trouvé à la frappe, puis ENREGISTRÉ : seul « Délier » l'ôte (#4368).
	const envois = await ouvrir(page);
	const { conseil, prenom, nom, lie } = await nouveauMembre(page);
	await nom.fill('Bernard');
	await prenom.fill('Jean');
	await expect(lie).toBeVisible();
	await enregistrer(conseil, envois);
	const carte = conseil.locator('.carte-membre').filter({ hasText: 'BERNARD' });
	await carte.getByRole('button', { name: 'Modifier' }).click();
	await prenom.fill('Jean-Baptiste');
	await expect(lie).toBeVisible();
});

/** « Jean Bernard » saisi dans une fiche : l'inscrit 42, que le serveur trouve. */
async function saisirJeanBernard({ prenom, nom, lie }: ReturnType<typeof ficheOuverte>) {
	await nom.fill('Bernard');
	await prenom.fill('Jean');
	await expect(lie).toHaveText(/Inscrit lié : Jean BERNARD/);
}

/** Le conseil, dont la seule fiche est liée au compte de la personne qu'elle nomme. */
const LIEE = {
	...CS,
	membres: [
		{
			...CS.membres[0],
			user_id: 7,
			inscrit_nom_affiche: nomServi({ prenom: 'Anne', nom: 'Durand' }),
		},
	],
};

/** Ouvre en modification la fiche liée à « Anne DURAND ». */
async function modifierLaFicheLiee(page: Page) {
	const envois = await ouvrir(page, SYNDIC, LIEE);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: 'Modifier' }).last().click();
	return { envois, conseil, boite: page.getByRole('dialog'), ...ficheOuverte(conseil) };
}

test('« Délier » se dit au serveur, et la frappe suivante cherche de nouveau', async ({ page }) => {
	const envois = await ouvrir(page);
	const fiche = await nouveauMembre(page);
	await saisirJeanBernard(fiche);
	await fiche.delier.click();
	await expect(fiche.lie).toHaveCount(0);
	//  Un inscrit porte ce nom : dire qu'il en manque un serait faux.
	await expect(fiche.personne).toHaveText('Aucun inscrit lié');
	//  Le nom retapé désigne de nouveau quelqu'un, et l'écran le montre.
	await fiche.prenom.fill('Jeanne');
	await saisirJeanBernard(fiche);
	await fiche.delier.click();
	await enregistrer(fiche.conseil, envois);
	expect(envois[0].corps.membres[1]).toMatchObject({
		nom: 'Bernard',
		user_id: null,
		lien_retire: true,
		batiment_id: 4,
	});
});

test('« Délier » part aussi du côté du syndic', async ({ page }) => {
	const envois = await ouvrir(page);
	const syndic = sectionAnnuaire(page, 'Syndic');
	await syndic.getByRole('button', { name: /Nouveau membre Syndic/ }).click();
	const fiche = ficheOuverte(syndic);
	await saisirJeanBernard(fiche);
	await syndic.getByPlaceholder('ex. 01 23 45 67 89').fill('0612345678');
	await fiche.delier.click();
	await enregistrer(syndic, envois);
	expect(envois[0].corps.membres[1]).toMatchObject({
		nom: 'Bernard',
		user_id: null,
		lien_retire: true,
	});
});

test('la fiche nomme l’inscrit lié, en lecture comme en modification', async ({ page }) => {
	await ouvrir(page, SYNDIC, LIEE);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: /DURAND/ }).click();
	const lien = conseil.locator('.user-linked');
	await expect(lien).toHaveText(/Inscrit lié : Anne DURAND/);
	await conseil.getByRole('button', { name: 'Modifier' }).last().click();
	await expect(lien).toHaveText(/Inscrit lié : Anne DURAND/);
});

test('une fiche liée devenue celle d’un autre se confirme avant de partir', async ({ page }) => {
	const { envois, conseil, boite, prenom, nom, lie, delier } = await modifierLaFicheLiee(page);
	await prenom.fill('Paul');
	await nom.fill('Martin');
	//  Le lien posé ne bouge pas, et il dit toujours à qui il mène.
	await expect(lie).toHaveText(/Inscrit lié : Anne DURAND/);
	const enregistre = conseil.getByRole('button', { name: 'Enregistrer', exact: true });
	await enregistre.click();
	await expect(boite).toContainText('Anne DURAND');
	await expect(boite).toContainText('Paul MARTIN');
	//  Revenir à la fiche n'envoie rien, et la laisse ouverte sur « Délier ».
	await boite.getByRole('button', { name: 'Revenir à la fiche' }).click();
	await expect(delier).toBeVisible();
	expect(envois).toHaveLength(0);
	await enregistre.click();
	await boite.getByRole('button', { name: 'Garder le lien' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0].corps.membres[0]).toMatchObject({ id: 31, nom: 'Martin', user_id: 7 });
});

test('enregistrer aussitôt le nom tapé attend de savoir s’il faut confirmer', async ({ page }) => {
	const { envois, conseil, boite, prenom, nom } = await modifierLaFicheLiee(page);
	const relacher = await retenirApi(
		page,
		(chemin) => chemin === '/api/admin/annuaire/rapprochement',
		() => ({ ...RIEN, lien_a_revoir: true }),
	);
	await nom.fill('Martin');
	await prenom.fill('Paul');
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	relacher();
	await expect(boite).toContainText('Anne DURAND');
	expect(envois).toHaveLength(0);
});

/** Le `PUT` du conseil, tel que le serveur le rend : un identifiant, et l'écart qu'il juge. */
async function conseilEnregistre(page: Page, ecart = false): Promise<void> {
	await page.route('**/api/admin/annuaire/cs', (route) => {
		if (route.request().method() !== 'PUT') return route.fallback();
		const { membres } = route.request().postDataJSON() as Envoi['corps'];
		const gardes = membres.map((m, i) => ({
			...LIEE.membres[0],
			...m,
			id: m.id ?? 90 + i,
			lien_a_revoir: ecart && m.user_id === 7,
		}));
		return route.fulfill({ json: { ok: true, ...CS, membres: gardes } });
	});
}

test('sans réponse à la frappe, la confirmation suit l’enregistrement', async ({ page }) => {
	const { envois, conseil, boite, prenom, nom, delier } = await modifierLaFicheLiee(page);
	await conseilEnregistre(page, true);
	await page.route('**/api/admin/annuaire/rapprochement*', (route) =>
		route.fulfill({ status: 503, json: { detail: 'Indisponible' } }),
	);
	await prenom.fill('Paul');
	await nom.fill('Martin');
	await enregistrer(conseil, envois);
	await expect(boite).toContainText('Anne DURAND');
	await boite.getByRole('button', { name: 'Revenir à la fiche' }).click();
	await expect(delier).toBeVisible();
	//  Un lien gardé ne se redemande pas à chaque enregistrement.
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await boite.getByRole('button', { name: 'Garder le lien' }).click();
	await expect.poll(() => envois.length).toBe(2);
	await expect(boite).toHaveCount(0);
	await expect(delier).toHaveCount(0);
});

test('un lien gardé autrefois ne se redemande pas au chargement suivant', async ({ page }) => {
	const [membre] = LIEE.membres;
	const gardee = { ...membre, prenom: 'Paul', nom: 'Martin', lien_a_revoir: true };
	const envois = await ouvrir(page, SYNDIC, { ...CS, membres: [gardee] });
	await conseilEnregistre(page, true);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: 'Modifier' }).last().click();
	await enregistrer(conseil, envois);
	await expect(ficheOuverte(conseil).prenom).toHaveCount(0);
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('une frappe sur une autre fiche n’écarte pas la question en attente', async ({ page }) => {
	const [liee] = LIEE.membres;
	const jean = { prenom: 'Jean', nom: 'Bernard' };
	const seconde = { ...CS.membres[0], ...jean, id: 32, nom_affiche: nomServi(jean) };
	const envois = await ouvrir(page, SYNDIC, { ...CS, membres: [liee, seconde] });
	const lents: (() => void)[] = [];
	await page.route('**/api/admin/annuaire/rapprochement*', async (route) => {
		const p = new URL(route.request().url()).searchParams;
		if (p.get('user_id') === '7') await new Promise<void>((suite) => lents.push(suite));
		await route.fulfill({ json: rapproche(p) });
	});
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	const modifier = (nomme: string) =>
		conseil
			.locator('.carte-membre')
			.filter({ hasText: nomme })
			.getByRole('button', { name: 'Modifier' })
			.first();
	const { prenom, nom } = ficheOuverte(conseil);
	await modifier('DURAND').click();
	await prenom.fill('Paul');
	await nom.fill('Martin');
	await expect.poll(() => lents.length).toBe(2);
	await modifier('BERNARD').click();
	await prenom.fill('Jeanne');
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	lents.forEach((suite) => suite());
	await expect(page.getByRole('dialog')).toContainText('Anne DURAND');
	expect(envois).toHaveLength(0);
});

test('un prénom corrigé sur une fiche liée ne demande rien', async ({ page }) => {
	const { envois, conseil, prenom } = await modifierLaFicheLiee(page);
	await prenom.fill('Annie');
	await enregistrer(conseil, envois);
	expect(envois[0].corps.membres[0]).toMatchObject({ user_id: 7, lien_retire: false });
});

test('un membre ajouté garde son identifiant à l’enregistrement suivant', async ({ page }) => {
	//  Sans lui, le serveur le recrée — et relie la fiche qu'on vient de délier (#4386).
	const envois = await ouvrir(page);
	await conseilEnregistre(page);
	const { conseil, ...fiche } = await nouveauMembre(page);
	await saisirJeanBernard(fiche);
	await enregistrer(conseil, envois);
	await conseil.locator('.header-summary').getByRole('button', { name: 'Modifier' }).click();
	await conseil.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois.length).toBe(2);
	expect(envois[1].corps.membres.map((m) => m.id)).toEqual([31, 91]);
});

test('le syndic refuse un membre sans téléphone, et n’envoie rien', async ({ page }) => {
	const envois = await ouvrir(page);
	const syndic = sectionAnnuaire(page, 'Syndic');
	await syndic.getByRole('button', { name: /Nouveau membre Syndic/ }).click();
	await syndic.getByPlaceholder('NOM', { exact: true }).fill('Petit');
	await syndic.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect(page.getByText('Au moins un téléphone requis')).toBeVisible();
	expect(envois).toHaveLength(0);
});

test('les téléphones du syndic s’éditent sans perdre le focus, et le retrait ôte la bonne ligne', async ({
	page,
}) => {
	//  La boucle est clée par l'INDEX (`svelte/require-each-key`, #1571) : une clé tirée de la
	//  valeur recréerait le champ à chaque caractère, et le focus partirait.
	await ouvrir(page);
	const syndic = sectionAnnuaire(page, 'Syndic');
	await syndic.getByRole('button', { name: /Nouveau membre Syndic/ }).click();
	const champs = syndic.getByPlaceholder('ex. 01 23 45 67 89');
	await champs.first().click();
	await page.keyboard.type('0612345678');
	await expect(champs.first()).toBeFocused();
	await expect(champs.first()).toHaveValue('0612345678');

	await syndic.getByRole('button', { name: '+ N° de téléphone' }).click();
	await champs.nth(1).fill('0700000000');
	await expect(champs).toHaveCount(2);
	await syndic.getByRole('button', { name: 'Retirer ce numéro' }).first().click();
	await expect(champs).toHaveCount(1);
	await expect(champs.first()).toHaveValue('0700000000');
});

test('déplié, le conseil montre son détail et le syndic son résumé', async ({ page }) => {
	await ouvrir(page);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: /DURAND/ }).click();
	await expect(conseil.locator('.localisation-info')).toHaveCount(1);
	await expect(conseil.locator('.membre-summary')).toHaveCount(0);

	const syndic = sectionAnnuaire(page, 'Syndic');
	await syndic.getByRole('button', { name: /MARTIN/ }).click();
	await expect(syndic.locator('.membre-summary .summary-fonction')).toHaveText('Gestionnaire');
});

test('le syndic se réordonne, l’ordre part au serveur, un seul principal', async ({ page }) => {
	const morel = {
		...SYNDIC.membres[0],
		prenom: 'Zoé',
		nom: 'Morel',
		nom_affiche: nomServi({ prenom: 'Zoé', nom: 'Morel' }),
		est_principal: false,
	};
	const envois = await ouvrir(page, { ...SYNDIC, membres: [...SYNDIC.membres, morel] });
	const syndic = sectionAnnuaire(page, 'Syndic');
	await syndic.getByRole('button', { name: 'Descendre' }).first().click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0].corps.membres.map((m) => m.nom)).toEqual(['Morel', 'Martin']);
	//  Pas de « Monter » en tête ; « principal » se propose au seul membre qui ne l'est pas.
	await expect(syndic.getByRole('button', { name: 'Monter' })).toHaveCount(1);
	await expect(syndic.getByRole('button', { name: 'Définir interlocuteur principal' })).toHaveCount(
		1,
	);
});

test('l’en-tête du conseil s’enregistre avec la liste entière', async ({ page }) => {
	const envois = await ouvrir(page);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.locator('.header-summary').getByRole('button', { name: 'Modifier' }).click();
	await conseil.getByLabel('Voté en AG').fill('2026');
	await enregistrer(conseil, envois);
	expect(envois[0].corps).toMatchObject({ ag_annee: 2026 });
	expect(envois[0].corps.membres).toHaveLength(1);
	await expect(conseil.locator('.header-summary')).toContainText('AG 2026');
});

/*  🔴 #1680 — `charger()` recopiait chaque membre champ par champ, SANS son
    identifiant : le PUT recevait des membres inconnus, et le serveur
    supprimait puis recréait tout le conseil à chaque enregistrement — `cree_le`
    remis à l'instant, et autant de « nouveau membre » au fil d'actualité.
    La réconciliation côté serveur (`test_annuaire_cs_reconciliation.py`) ne
    sert que si l'écran rend ce qu'il a lu. */
test('enregistrer sans rien changer renvoie chaque membre avec son identifiant', async ({
	page,
}) => {
	const envois = await ouvrir(page);
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.locator('.header-summary').getByRole('button', { name: 'Modifier' }).click();
	await enregistrer(conseil, envois);
	expect(envois[0].corps.membres).toHaveLength(1);
	expect(envois[0].corps.membres[0]).toMatchObject({ id: 31, nom: 'Durand' });
});
