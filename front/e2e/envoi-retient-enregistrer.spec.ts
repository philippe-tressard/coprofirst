/*
 *  **Une pièce qui part encore retient l'enregistrement** (#4366).
 *
 *  Une photo choisie part aussitôt au serveur, avant que l'objet existe. « Enregistrer »
 *  restait actif pendant ce temps : enregistré trop tôt, l'objet partait SANS la photo, sans
 *  un mot. En mauvais réseau, un envoi dure plusieurs secondes.
 *
 *  Pour chaque formulaire qui enregistre des adresses de fichiers : l'envoi retenu, le bouton
 *  est désactivé ; l'envoi fini, il se rallume et la photo est dans la charge ; l'envoi en
 *  échec, il se rallume aussi. « Matériel & clés » a le sien (`materiel-cles.spec.ts`) ; que
 *  tout formulaire neuf se lie : `npm run lint:envoi-lie`.
 */
import type { Locator, Page } from '@playwright/test';
import { enregistrer, ouvrirNouvelleAffaire, retenirLesEnvois } from './affaire-neuve';
import { attendreHydratation, expect, simulerApi, test } from './aides';

const PHOTO = '/uploads/fichiers/hall.jpg';

const AFFAIRE = {
	id: 7,
	numero: 'TK-124366',
	titre: 'Porte du hall bloquée',
	description: '<p>Elle ne se ferme plus.</p>',
	categorie: 'panne',
	statut: 'ouvert',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	nom_proprietaire: 'CS Témoin',
	urgente: false,
	close: false,
	peut_archiver: true,
	peut_changer_etat: true,
	peut_repondre: true,
	peut_corriger: true,
	perimetre_cible: [],
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	natures: ['activite'],
	cree_le: '2026-12-20T10:00:00',
	mis_a_jour_le: '2026-12-21T10:00:00',
};

/** Un formulaire ouvert et rempli : il ne lui manque que sa photo. */
interface Pret {
	formulaire: Locator;
	envois: unknown[];
	/** Le bouton qui enregistre, s'il ne dit pas « Enregistrer ». */
	bouton?: string;
}

/** La section des pièces jointes, repliée tant qu'on ne l'ouvre pas (l'affiche la laisse ouverte). */
const piecesPliees = (formulaire: Locator) =>
	formulaire.locator('button.section-pliee', { hasText: 'Pièces jointes' });

async function affaireNeuve(page: Page, nature: RegExp): Promise<Pret> {
	const pret = await ouvrirNouvelleAffaire(page, nature, { creee: { ...AFFAIRE, id: 8 } });
	await pret.formulaire.getByRole('textbox', { name: /^Titre/ }).fill('Porte du hall');
	await pret.formulaire.getByRole('textbox', { name: /^Description/ }).fill('Voir la photo.');
	await piecesPliees(pret.formulaire).click();
	return pret;
}

/** La page d'une affaire, et l'un des deux formulaires qui s'ouvrent sous elle. */
async function sousLAffaire(page: Page, geste: string, route: string): Promise<Pret> {
	await simulerApi(page, (chemin) => (chemin === '/api/tickets/7' ? AFFAIRE : undefined));
	const envois = await retenirLesEnvois(page, `/api/tickets/7/${route}`, 200, {
		id: 90,
		ticket_id: 7,
		type: 'commentaire',
		contenu: '<p>Voir la photo.</p>',
		interne: false,
		cree_le: '2026-12-22T10:00:00',
		fichiers_urls: [PHOTO],
	});
	await page.goto('/tickets/7');
	await attendreHydratation(page);
	await page.getByRole('button', { name: geste }).first().click();
	const formulaire = page.getByRole('group', { name: geste });
	await formulaire.getByRole('textbox', { name: /Commentaire/ }).fill('Voir la photo.');
	await piecesPliees(formulaire).click();
	return { formulaire, envois };
}

async function afficheDeHall(page: Page): Promise<Pret> {
	await simulerApi(page);
	const envois = await retenirLesEnvois(page, '/api/annonces-hall', 200, {
		id: 41,
		destinataires: [],
		format_label: 'A6',
	});
	await page.goto('/espace-cs/annonces-hall');
	await attendreHydratation(page);
	const formulaire = page.locator('.ah-form');
	await formulaire.locator('#ah-titre').fill('Porte du hall');
	await formulaire.getByRole('textbox', { name: /^Description/ }).fill('Voir la photo.');
	return { formulaire, envois, bouton: 'Générer une affiche' };
}

/** Chaque formulaire, et le champ de sa charge qui porte la photo. */
const FORMULAIRES: { quoi: string; champ: string; ouvrir: (page: Page) => Promise<Pret> }[] = [
	{
		quoi: 'dossier',
		champ: 'photos_urls',
		ouvrir: (page) => affaireNeuve(page, /Ascenseur, chauffage, éclairage/),
	},
	{
		quoi: 'actualité',
		champ: 'photos_urls',
		ouvrir: (page) => affaireNeuve(page, /Information — suivi optionnel/),
	},
	{
		quoi: 'suite d’un dossier',
		champ: 'fichiers_urls',
		ouvrir: (page) => sousLAffaire(page, 'Ajouter une suite', 'evolutions'),
	},
	{
		quoi: 'réponse',
		champ: 'fichiers_urls',
		ouvrir: (page) => sousLAffaire(page, 'Répondre', 'messages'),
	},
	{ quoi: 'affiche de hall', champ: 'images', ouvrir: afficheDeHall },
];

/** Retient l'envoi du fichier jusqu'à `finir` — `status` dit comment il s'achève. */
async function retenirLeFichier(page: Page, status: number): Promise<() => void> {
	let finir = () => {};
	const attente = new Promise<void>((r) => (finir = r));
	await page.route('**/api/uploads/fichier', async (route) => {
		await attente;
		await route.fulfill({
			status,
			json: status === 200 ? { url: PHOTO } : { detail: 'Fichier refusé.' },
		});
	});
	return finir;
}

async function choisirUnePhoto(formulaire: Locator) {
	await formulaire
		.locator('.fichiers-upload input[type="file"]')
		.setInputFiles({ name: 'hall.jpg', mimeType: 'image/jpeg', buffer: Buffer.from([0xff, 0xd8]) });
	//  L'envoi est parti : sans cela, un bouton désactivé ne prouverait rien.
	await expect(formulaire.locator('.fichiers-ajout')).toContainText('Envoi…');
}

for (const { quoi, champ, ouvrir } of FORMULAIRES) {
	test(`${quoi} : la photo qui part retient l’enregistrement, puis part avec`, async ({ page }) => {
		const { formulaire, envois, bouton = 'Enregistrer' } = await ouvrir(page);
		const enregistrement = formulaire.getByRole('button', { name: bouton });
		await expect(enregistrement).toBeEnabled();

		const finir = await retenirLeFichier(page, 200);
		await choisirUnePhoto(formulaire);
		await expect(enregistrement).toBeDisabled();
		finir();
		await expect(enregistrement).toBeEnabled();
		expect(await enregistrer(page, formulaire, envois, bouton)).toMatchObject({ [champ]: [PHOTO] });
	});

	test(`${quoi} : un envoi en échec rend l’enregistrement`, async ({ page }) => {
		const { formulaire, bouton = 'Enregistrer' } = await ouvrir(page);
		const enregistrement = formulaire.getByRole('button', { name: bouton });
		const finir = await retenirLeFichier(page, 422);
		await choisirUnePhoto(formulaire);
		await expect(enregistrement).toBeDisabled();
		finir();
		await expect(enregistrement).toBeEnabled();
	});
}

test('réponse : passer en message interne pendant l’envoi ne bloque pas le formulaire', async ({
	page,
}) => {
	//  La note interne n'a pas de pièces jointes : la section qui envoyait disparaît.
	const { formulaire } = await sousLAffaire(page, 'Répondre', 'messages');
	const finir = await retenirLeFichier(page, 200);
	await choisirUnePhoto(formulaire);
	await formulaire.getByRole('button', { name: /^Diffusion/ }).click();
	//  Repliée, la section dit encore ce qui retient « Enregistrer ».
	await expect(piecesPliees(formulaire)).toContainText('Envoi…');
	await formulaire.getByRole('checkbox', { name: /Message interne/ }).check();
	await expect(formulaire.locator('.fichiers-upload')).toHaveCount(0);
	finir();
	await expect(formulaire.getByRole('button', { name: 'Enregistrer' })).toBeEnabled();
});
