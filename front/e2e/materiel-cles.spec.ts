/*
 *  **Espace CS › Matériel & clés** (#4362) — sur le VRAI écran, API simulée.
 *
 *  Ce que l'écran promet : l'étiquette ouvre SA fiche, titre lisible sous l'en-tête fixe du
 *  téléphone, y compris quand l'onglet est déjà ouvert ; prendre tient en un appui, sans rien
 *  saisir ; confier envoie la personne et la date, rien d'autre ; une photo qui part encore
 *  n'est pas perdue par « Enregistrer » ; un refus relit la liste au lieu de laisser un état
 *  périmé. Les règles (qui, combien, quand) sont au serveur : `api/tests/test_materiel.py`.
 */
import type { Page } from '@playwright/test';
import type { Detention, ObjetCommun } from '../src/lib/api';
import { simulerAnglais } from './anglais';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { releverEnvois } from './releves';

const ECRAN = '/espace-cs/materiel';

function objet(id: number, ajouts: Partial<ObjetCommun> = {}): ObjetCommun {
	return {
		id,
		nature: 'cle',
		repere: `C-0${id}`,
		libelle: `Local technique ${id}`,
		quantite: 1,
		perdus: 0,
		disponibles: 1,
		etat: 'disponible',
		a_verifier: false,
		perimetre_cible: [],
		ouvre_libelle: '',
		rangement: 'Boîte à clés du local vélos',
		en_panne: false,
		note: null,
		photos_urls: [],
		vu_le: null,
		vu_par_nom: null,
		archivee: false,
		cree_le: '2026-12-30T10:00:00',
		sorties: [],
		derniere: null,
		...ajouts,
	};
}

const SORTIE: Detention = {
	id: 90,
	genre: 'compte',
	nom: 'CS TÉMOIN',
	fonction: null,
	telephone: null,
	courriel: null,
	moi: true,
	pris_le: '2026-12-30T10:00:00',
	retour_prevu: '2027-01-06',
	en_retard: false,
	rendu_le: null,
	perdu: false,
	saisi_par_nom: 'CS TÉMOIN',
	rendu_par_nom: null,
};

const sortie = (o: ObjetCommun): ObjetCommun => ({
	...o,
	disponibles: 0,
	etat: 'sorti',
	sorties: [SORTIE],
});

/** L'onglet et ses fiches ; `reponses` pour ce qu'un geste rend. */
async function ouvrir(
	page: Page,
	fiches: ObjetCommun[],
	{ ancre = '', reponses = {} as Record<string, unknown> } = {},
) {
	await simulerApi(page, (chemin) => {
		if (chemin in reponses) return reponses[chemin];
		if (chemin === '/api/materiel') return fiches;
		return undefined;
	});
	await page.goto(ECRAN + ancre);
	await attendreHydratation(page);
}

const fiche = (page: Page, id: number) => page.locator(`#objet-${id}`);

test('le QR code ouvre SA fiche, titre visible sous l’en-tête — onglet déjà ouvert compris', async ({
	page,
}) => {
	await ouvrir(
		page,
		Array.from({ length: 9 }, (_, i) => objet(i + 1)),
		{ ancre: '#objet-4' },
	);
	const enTete = page.locator('.mobile-topbar');

	for (const id of [4, 2]) {
		//  Un second QR code, scanné sans quitter l'onglet : seule l'ancre change.
		if (id !== 4) await page.evaluate((n) => (location.hash = `#objet-${n}`), id);
		await expect(fiche(page, id).locator('.carte-corps')).toBeVisible();
		await expect(page.locator('.carte-corps')).toHaveCount(1);
		//  Le défilement est animé : on attend qu'il se pose, titre sous l'en-tête fixe.
		await expect
			.poll(async () => {
				const haut = (await fiche(page, id).boundingBox())?.y ?? -1;
				const cache = (await enTete.isVisible()) ? ((await enTete.boundingBox())?.height ?? 0) : 0;
				return haut >= cache && haut < page.viewportSize()!.height / 2;
			})
			.toBe(true);
	}
});

test('prendre puis rendre : un appui chacun, sur la carte repliée', async ({ page }) => {
	const depart = objet(1);
	await ouvrir(page, [depart], {
		reponses: {
			'/api/materiel/1/prendre': sortie(depart),
			[`/api/materiel/prets/${SORTIE.id}/rendre`]: depart,
		},
	});
	const envois = releverEnvois(page, '/api/materiel');
	await fiche(page, 1).getByRole('button', { name: 'Je prends' }).click();
	await expect(fiche(page, 1)).toContainText('Vous l’avez depuis le');
	await fiche(page, 1).getByRole('button', { name: 'Je rends' }).click();
	await expect(fiche(page, 1).getByRole('button', { name: 'Je prends' })).toBeVisible();
	expect(envois.map((e) => e.quoi)).toEqual([
		'POST /api/materiel/1/prendre',
		`POST /api/materiel/prets/${SORTIE.id}/rendre`,
	]);
	await expect(page.locator('.carte-corps')).toHaveCount(0);
});

test('confier à une personne sans compte : son nom, sa fonction et la date partent, seuls', async ({
	page,
}) => {
	await ouvrir(page, [objet(1)], {
		ancre: '#objet-1',
		reponses: { '/api/materiel/1/confier': sortie(objet(1)) },
	});
	const envois = releverEnvois<{ quoi: string; corps: Record<string, unknown> }>(
		page,
		'/api/materiel',
	);
	await fiche(page, 1).getByRole('button', { name: 'Confier à…' }).click();
	const confier = fiche(page, 1).getByRole('button', { name: 'Confier', exact: true });
	await fiche(page, 1).getByRole('button', { name: 'Une autre personne' }).click();
	await expect(confier).toBeDisabled();
	await fiche(page, 1)
		.getByLabel(/^Fonction/)
		.fill('Jardinier');
	await fiche(page, 1).getByLabel(/^Nom/).fill('Camille Exemple');
	await fiche(page, 1).getByLabel('Retour attendu le').fill('2099-01-15');
	await confier.click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0].corps).toMatchObject({
		utilisateur_id: null,
		prestataire_id: null,
		detention_id: null,
		retour_prevu: '2099-01-15',
		sans_retour: false,
		personne_exterieure: { fonction: 'Jardinier', nom: 'Camille Exemple' },
	});
	await expect(confier).toHaveCount(0);
});

test('une photo qui part encore retient « Enregistrer », et part avec la fiche', async ({
	page,
}) => {
	const cree = objet(5, { nature: 'materiel', repere: 'M-01', libelle: 'Tondeuse' });
	await ouvrir(page, []);
	const envois = releverEnvois<{ quoi: string; corps: Record<string, unknown> }>(
		page,
		'/api/materiel',
	);
	let deposer = () => {};
	const depot = new Promise<void>((r) => (deposer = r));
	await page.route('**/api/uploads/fichier', async (route) => {
		await depot;
		await route.fulfill({ json: { url: '/uploads/fichiers/tondeuse.jpg' } });
	});
	await page.route('**/api/materiel', (route) =>
		route.request().method() === 'POST' ? route.fulfill({ json: cree }) : route.fallback(),
	);

	await page.getByRole('button', { name: 'Ajouter une clé ou un matériel' }).click();
	const formulaire = page.getByRole('group', { name: 'Ajouter une clé ou un matériel' });
	const enregistrer = formulaire.getByRole('button', { name: 'Enregistrer' });
	await formulaire.getByRole('button', { name: /Matériel/ }).click();
	await formulaire.getByLabel(/^Nom/).fill('Tondeuse');
	await expect(enregistrer).toBeDisabled();
	await formulaire.getByLabel(/^Lieu exact/).fill('Local jardin');
	await expect(enregistrer).toBeEnabled();

	await formulaire.getByRole('button', { name: /Photos/ }).click();
	await formulaire
		.locator('input[type="file"]')
		.first()
		.setInputFiles({
			name: 'tondeuse.jpg',
			mimeType: 'image/jpeg',
			buffer: Buffer.from([0xff, 0xd8, 0xff, 0xd9]),
		});
	await expect(enregistrer).toBeDisabled();
	deposer();
	await expect(enregistrer).toBeEnabled();
	await enregistrer.click();

	//  La fiche créée s'ouvre : son repère vient d'être posé, il reste à l'étiqueter.
	await expect(fiche(page, 5).locator('.carte-corps')).toBeVisible();
	expect(envois.at(-1)?.corps).toMatchObject({
		nature: 'materiel',
		libelle: 'Tondeuse',
		rangement: 'Local jardin',
		repere: null,
		quantite: 1,
		photos: ['/uploads/fichiers/tondeuse.jpg'],
	});
});

test('en anglais, la note d’une fiche reste une « Note », pas une « Rating » (#4379)', async ({
	page,
}) => {
	await simulerAnglais(page, MEMBRE_CS, (chemin) => (chemin === '/api/materiel' ? [] : undefined));
	await page.goto(ECRAN);
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Add a key or equipment' }).click();
	await expect(page.getByText('Note', { exact: true })).toBeVisible();
	await expect(page.getByText('Rating')).toHaveCount(0);
});

test('un refus du serveur se dit, et la liste se relit', async ({ page }) => {
	const fiches = [objet(1)];
	await ouvrir(page, fiches);
	//  Quelqu'un d'autre l'a prise entre-temps.
	const refus = 'Il n’en reste aucun à sa place.';
	await page.route('**/api/materiel/1/prendre', (route) => {
		fiches[0] = sortie(objet(1));
		fiches[0].sorties = [{ ...SORTIE, moi: false, nom: 'Camille Exemple' }];
		return route.fulfill({ status: 409, json: { detail: refus } });
	});
	await fiche(page, 1).getByRole('button', { name: 'Je prends' }).click();
	await expect(page.locator('.toast')).toContainText(refus);
	await expect(fiche(page, 1)).toContainText('Camille Exemple');
	await expect(fiche(page, 1).getByRole('button', { name: 'Je prends' })).toHaveCount(0);
});

test('les plus longs textes tiennent dans la page, repliés, dépliés et en saisie @mise-en-page', async ({
	page,
}) => {
	const long = 'Trousseau des parties communes, sous-sols et locaux poubelles de la résidence';
	await ouvrir(
		page,
		[
			objet(1, {
				libelle: long,
				rangement: `${long}, crochetdeladeuxiemeetageredelarmoireforte`,
				note: 'https://notice.exemple.test/'.padEnd(140, 'x'),
				quantite: 3,
				disponibles: 1,
				ouvre_libelle: long,
				sorties: [
					{
						...SORTIE,
						moi: false,
						genre: 'exterieur',
						nom: 'Jean-Christophe Martin-Leroy',
						fonction: 'Entreprise de nettoyage des vitres',
						telephone: '06 12 34 56 78',
						courriel: 'jean-christophe.martin-leroy@nettoyage.exemple.test',
						en_retard: true,
						saisi_par_nom: 'Camille Exemple',
					},
				],
			}),
			objet(2),
		],
		{ ancre: '#objet-1' },
	);
	await expect(fiche(page, 1).locator('.carte-corps')).toBeVisible();
	await attendreSansDefilementHorizontal(page, 'fiche dépliée');
	await fiche(page, 1).getByRole('button', { name: 'Confier à…' }).first().click();
	await fiche(page, 1).getByRole('button', { name: 'Une autre personne' }).click();
	await attendreSansDefilementHorizontal(page, '« Confier à… » ouvert');
	await fiche(page, 1).getByRole('button', { name: 'Corriger la fiche' }).click();
	await expect(fiche(page, 1).getByLabel(/^Lieu exact/)).toBeVisible();
	await attendreSansDefilementHorizontal(page, 'fiche en correction');
});
