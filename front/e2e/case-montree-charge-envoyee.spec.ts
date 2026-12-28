/*
 *  **Une case montrée est une case envoyée** (#2142, #2144 — audit du 22/10/2026).
 *
 *  Le 22/10/2026, « Réservé au périmètre » était montrée cochée sur une affaire
 *  et partait `false` : un code d'ascenseur a été lu de toute la résidence et
 *  posté sur le groupe WhatsApp. L'audit du soir même a trouvé la même forme sur
 *  « Répondre » : Périmètre, Destinataires et Diffusion étaient rendus, et la
 *  requête ne portait que `contenu`, `interne` et `fichiers_urls` — un membre du
 *  conseil qui passait les Destinataires au conseil croyait avoir fermé
 *  l'affaire.
 *
 *  Ce test ne vérifie pas qu'un formulaire « marche » : il lit ce que l'écran
 *  MONTRE, puis ce que la requête EMPORTE. Pour chaque formulaire, `CASES` dit,
 *  case par case, le champ de la charge qui la reflète. Une case rendue qui n'y
 *  figure pas échoue — c'est une case montrée dont personne n'a dit où elle part.
 *  Une case déclarée qui ne se rend plus échoue aussi : la table ne décrirait
 *  plus l'écran.
 *
 *  Les cases de RESTRICTION (#2144) : « Réservé au périmètre » (affaire et
 *  actualité) et « Confidentielle » (actualité) à la création, ici ; « Message
 *  interne » de la réponse, ici ; « CS et présents » du compte rendu d'une
 *  affaire, dans le parcours de `point-conseil.spec.ts`, qui en a les données.
 *
 *  `standards/11` §15 : ce que l'écran montre est ce qui part.
 */
import type { Locator, Page } from '@playwright/test';
import { enregistrer, ouvrirNouvelleAffaire } from './affaire-neuve';
import { MEMBRE_CS, attendreHydratation, expect, simulerApi, test } from './aides';

const AFFAIRE = {
	id: 7,
	numero: 'TK-124291',
	titre: 'Ascenseur en panne',
	description: 'Il reste bloqué au deuxième.',
	categorie: 'panne',
	statut: 'ouvert',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	perimetre_cible: ['bat:1'],
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	natures: ['activite'],
	cree_le: '2026-10-20T10:00:00',
	mis_a_jour_le: '2026-10-21T10:00:00',
};

/** Une case du formulaire et le champ de la charge qui doit la refléter. */
interface CaseDeclaree {
	/** Le libellé de la case, tel que l'écran le rend. */
	libelle: RegExp;
	/** Ce que la charge doit porter une fois la case cochée (et son champ rempli). */
	attendu: Record<string, unknown>;
}

/**
 *  « Répondre » : la route (`MessageCreate`) ne porte que le contenu, `interne`,
 *  les pièces et l'adresse externe. Rien d'autre ne se montre.
 */
const CASES_REPONSE: CaseDeclaree[] = [{ libelle: /Message interne/, attendu: { interne: true } }];

/** Le libellé d'une case : son `<label>` enveloppant, ou celui qui la nomme par `for`. */
async function libelleDe(formulaire: Locator, c: Locator): Promise<string> {
	const enveloppe = c.locator('xpath=ancestor::label[1]');
	if ((await enveloppe.count()) > 0) return (await enveloppe.innerText()).trim();
	const id = await c.getAttribute('id');
	return id ? (await formulaire.locator(`label[for="${id}"]`).innerText()).trim() : '';
}

/**
 *  Les libellés de toutes les cases que le formulaire REND — section par section :
 *  les sections facultatives sont pliées, et un seul bloc se déplie à la fois
 *  (`#lib/accordeon`). Compter sans déplier rendrait « aucune case » vert pour
 *  une section qui en cache trois.
 */
async function casesRendues(formulaire: Locator): Promise<string[]> {
	const libelles = new Set<string>();
	const relever = async () => {
		for (const c of await formulaire.getByRole('checkbox').all()) {
			if (await c.isVisible()) libelles.add(await libelleDe(formulaire, c));
		}
	};
	await relever();
	//  Repérées par la région qu'elles ouvrent : le bouton change à chaque pli.
	const regions = new Set<string>();
	for (const pli of await formulaire.locator('button[aria-controls]').all()) {
		const id = await pli.getAttribute('aria-controls');
		if (id) regions.add(id);
	}
	expect(regions.size, 'aucune section pliable : le relevé ne verrait rien').toBeGreaterThan(0);
	for (const id of regions) {
		const plie = formulaire.locator(`button[aria-controls="${id}"][aria-expanded="false"]`);
		if ((await plie.count()) > 0) {
			await plie.first().click();
			//  Lire une fois la section OUVERTE — son bouton plié a disparu —,
			//  jamais pendant le geste.
			await expect(plie).toHaveCount(0);
		}
		await relever();
	}
	return [...libelles];
}

/** Retient ce qui est POSTÉ sur `chemin`, et y répond. */
async function retenirLesEnvois(page: Page, chemin: string, status: number, reponse: object) {
	const envois: unknown[] = [];
	await page.route(
		(url) => url.pathname === chemin,
		(route) => {
			if (route.request().method() !== 'POST') return route.fallback();
			envois.push(route.request().postDataJSON());
			return route.fulfill({
				status,
				contentType: 'application/json',
				body: JSON.stringify(reponse),
			});
		},
	);
	return envois;
}

async function ouvrirLaReponse(page: Page): Promise<{ formulaire: Locator; envois: unknown[] }> {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets/7') return AFFAIRE;
	});
	//  Enregistrée APRÈS : Playwright essaie la dernière route d'abord.
	const envois = await retenirLesEnvois(page, '/api/tickets/7/messages', 200, {
		id: 90,
		ticket_id: 7,
		contenu: '<p>Réponse</p>',
		interne: false,
		cree_le: '2026-10-22T10:00:00',
		fichiers_urls: [],
	});
	await page.goto('/tickets/7');
	await attendreHydratation(page);
	//  Le bouton sous le fil des messages — le seul qui ouvre ce formulaire depuis
	//  que l'icône a quitté la carte (#2733, `repondre-sous-le-fil.spec.ts`).
	await page
		.locator('.carte-repondre')
		.getByRole('button', { name: /Répondre/ })
		.click();
	const formulaire = page.getByRole('group', { name: 'Répondre' });
	await expect(formulaire.getByRole('button', { name: 'Enregistrer' })).toBeVisible();
	return { formulaire, envois };
}

/** La réponse ouverte, un commentaire saisi et le panneau « Diffusion » déplié. */
async function ouvrirLaDiffusion(page: Page) {
	const { formulaire, envois } = await ouvrirLaReponse(page);
	await formulaire.getByRole('textbox', { name: /Commentaire/ }).fill('Réponse');
	await formulaire.getByRole('button', { name: /^Diffusion/ }).click();
	return { formulaire, envois };
}

test('« Répondre » ne montre ni Périmètre, ni Destinataires, ni les canaux de diffusion', async ({
	page,
}) => {
	const { formulaire } = await ouvrirLaReponse(page);
	await expect(formulaire.getByRole('group', { name: /^Périmètre/ })).toHaveCount(0);
	await expect(formulaire.getByRole('group', { name: /^Destinataires/ })).toHaveCount(0);
	const rendues = await casesRendues(formulaire);
	for (const canal of [/Partager sur le groupe/, /Envoyer au syndic/, /Envoyer au Conseil/]) {
		expect(rendues.filter((l) => canal.test(l))).toEqual([]);
	}
});

test('« Répondre » : chaque case rendue est déclarée, et part dans la charge', async ({ page }) => {
	const { formulaire } = await ouvrirLaReponse(page);
	const rendues = await casesRendues(formulaire);
	const nonDeclarees = rendues.filter((l) => !CASES_REPONSE.some((c) => c.libelle.test(l)));
	expect(nonDeclarees, 'case montrée sans champ déclaré dans la charge').toEqual([]);
	for (const c of CASES_REPONSE) {
		expect(
			rendues.some((l) => c.libelle.test(l)),
			`case déclarée qui ne se rend plus : ${c.libelle}`,
		).toBe(true);
	}
});

for (const c of CASES_REPONSE) {
	test(`« Répondre » : ${c.libelle.source} cochée part dans la charge`, async ({ page }) => {
		const { formulaire, envois } = await ouvrirLaDiffusion(page);
		await formulaire.getByRole('checkbox', { name: c.libelle }).check();
		await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
		await expect.poll(() => envois.length).toBe(1);
		expect(envois[0]).toMatchObject(c.attendu);
	});
}

test('« Répondre » : l’adresse externe saisie part dans la charge', async ({ page }) => {
	const { formulaire, envois } = await ouvrirLaDiffusion(page);
	await formulaire
		.getByRole('textbox', { name: /Notifier une adresse email externe/ })
		.fill('gardien@exemple.test');
	await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0]).toMatchObject({ email_externe: 'gardien@exemple.test' });
});

//  ── La création d'une affaire : les deux cases qui RESTREIGNENT la lecture ──
//  Ce sont elles que l'incident du 22/10 a trompées : chacune doit partir dans
//  le champ qu'elle nomme, et elle seule.

/** Une case de restriction, la nature qui l'offre, et le champ qui la reflète. */
interface CaseDeRestriction extends CaseDeclaree {
	/** La catégorie choisie, par sa description dans la grille. */
	nature: RegExp;
}

const CASES_RESTRICTION: CaseDeRestriction[] = [
	{
		nature: /Ascenseur, chauffage, éclairage/,
		libelle: /Réservé au périmètre sélectionné/,
		attendu: { reserve_perimetre: true },
	},
	{
		nature: /Information — suivi optionnel/,
		libelle: /Réservé au périmètre sélectionné/,
		attendu: { reserve_perimetre: true },
	},
	{
		nature: /Information — suivi optionnel/,
		libelle: /Confidentielle/,
		attendu: { confidentiel: true },
	},
];

async function nouvelleAffaire(
	page: Page,
	nature: RegExp,
	moi: object = MEMBRE_CS,
): Promise<{ formulaire: Locator; envois: unknown[] }> {
	const ouvert = await ouvrirNouvelleAffaire(page, nature, { moi, creee: { ...AFFAIRE, id: 8 } });
	const { formulaire } = ouvert;
	await formulaire.getByRole('textbox', { name: /^Titre/ }).fill('Code de l’ascenseur');
	await formulaire
		.getByRole('textbox', { name: /^Description/ })
		.fill('Nouveau code : à ne pas diffuser.');
	await formulaire.getByRole('button', { name: 'Bâtiment 1' }).click();
	return ouvert;
}

for (const c of CASES_RESTRICTION) {
	test(`Nouvelle affaire (${c.nature.source}) : ${c.libelle.source} cochée part dans la charge`, async ({
		page,
	}) => {
		const { formulaire, envois } = await nouvelleAffaire(page, c.nature);
		const caseRendue = formulaire.getByRole('checkbox', { name: c.libelle });
		await caseRendue.check();
		//  Ce que l'écran MONTRE, avant d'envoyer : la case cochée.
		await expect(caseRendue).toBeChecked();
		expect(await enregistrer(page, formulaire, envois)).toMatchObject(c.attendu);
	});
}

test('Nouvelle affaire : rien de coché, rien de restreint', async ({ page }) => {
	const { formulaire, envois } = await nouvelleAffaire(page, CASES_RESTRICTION[0].nature);
	await expect(formulaire.getByRole('checkbox', { name: /Réservé/ })).not.toBeChecked();
	expect(await enregistrer(page, formulaire, envois)).toMatchObject({ reserve_perimetre: false });
});

//  ── La case « Suivre au kanban » (#3383) : cochée d'office pour une « Étude & travaux »
//  NEUVE. Montrée décochée, elle partait `false` et remplaçait le défaut du serveur :
//  l'affaire, passée « En AG », n'a jamais paru au kanban (12/12/2026).

const ETUDE = /Diagnostic, sondage, devis/;
const SUIVRE_AU_KANBAN = /Suivre ce dossier au/;

test('Nouvelle « Étude & travaux » : la case kanban est cochée d’office, et part', async ({
	page,
}) => {
	const { formulaire, envois } = await nouvelleAffaire(page, ETUDE);
	await expect(formulaire.getByRole('checkbox', { name: SUIVRE_AU_KANBAN })).toBeChecked();
	expect(await enregistrer(page, formulaire, envois)).toMatchObject({ suivi_kanban: true });
});

test('Nouvelle « Étude & travaux » : décochée à la main, elle part décochée', async ({ page }) => {
	const { formulaire, envois } = await nouvelleAffaire(page, ETUDE);
	const caseKanban = formulaire.getByRole('checkbox', { name: SUIVRE_AU_KANBAN });
	await caseKanban.uncheck();
	//  Elle ne se recoche pas d'elle-même : le défaut ne suit que la catégorie.
	await expect(caseKanban).not.toBeChecked();
	expect(await enregistrer(page, formulaire, envois)).toMatchObject({ suivi_kanban: false });
});

test('Nouvelle « Étude & travaux » en saisie Essentielle : cochée dans « Plus de détails »', async ({
	page,
}) => {
	//  Le Suivi y est rangé : la case se coche d'office même là, et part.
	const moi = { ...MEMBRE_CS, saisie_affaire_effective: 'essentielle' };
	const { formulaire, envois } = await nouvelleAffaire(page, ETUDE, moi);
	await formulaire.getByRole('button', { name: /Plus de détails/ }).click();
	await expect(formulaire.getByRole('checkbox', { name: SUIVRE_AU_KANBAN })).toBeChecked();
	expect(await enregistrer(page, formulaire, envois)).toMatchObject({ suivi_kanban: true });
});

//  ── L'aperçu « Avant d'envoyer » en saisie Essentielle (#3384) : la Diffusion est rangée
//  dans « Plus de détails », plié — et l'aperçu s'ouvrait DANS le groupe caché. Rien ne
//  partait, rien ne le disait. Il s'affiche désormais quel que soit le pli.

test('Nouvelle affaire en saisie Essentielle : l’aperçu s’affiche sans ouvrir « Plus de détails »', async ({
	page,
}) => {
	const moi = { ...MEMBRE_CS, saisie_affaire_effective: 'essentielle' };
	const { formulaire, envois } = await nouvelleAffaire(page, ETUDE, moi);
	const plusDeDetails = formulaire.getByRole('button', { name: /Plus de détails/ });
	await expect(plusDeDetails).toHaveAttribute('aria-expanded', 'false');
	//  « Retour au formulaire » ferme l'aperçu et garde le groupe tel qu'il était.
	await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
	const apercu = page.getByRole('dialog', { name: /Avant d'envoyer/ });
	await apercu.getByRole('button', { name: /Retour au formulaire/ }).click();
	await expect(apercu).toHaveCount(0);
	await expect(plusDeDetails).toHaveAttribute('aria-expanded', 'false');
	expect(envois).toHaveLength(0);
	expect(await enregistrer(page, formulaire, envois)).toMatchObject({ suivi_kanban: true });
});

test('Nouvelle panne : pas de case kanban, rien au kanban', async ({ page }) => {
	const { formulaire, envois } = await nouvelleAffaire(page, CASES_RESTRICTION[0].nature);
	await expect(formulaire.getByRole('checkbox', { name: SUIVRE_AU_KANBAN })).toHaveCount(0);
	expect(await enregistrer(page, formulaire, envois)).toMatchObject({ suivi_kanban: false });
});

/**
 *  Une date saisie sans l'heure vaut `''` pour le navigateur, qui refuse alors
 *  l'envoi en silence : « Enregistrer » semblait mort (TK-687841, 27/10/2026).
 *  L'écran doit dire pourquoi, sous le champ.
 */
test('Nouvelle actualité : une date sans heure est signalée, rien ne part', async ({
	page,
}, info) => {
	test.skip(
		!!info.project.use.isMobile,
		'la saisie par segments (jour, mois, année) est celle d’un clavier d’ordinateur',
	);
	const { formulaire, envois } = await nouvelleAffaire(page, /Information — suivi optionnel/);
	await formulaire.getByText('Quand').first().click();
	const debut = formulaire.getByLabel('Début');
	await debut.focus();
	await page.keyboard.type('05112026');
	await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
	await expect(formulaire.getByRole('alert').filter({ hasText: /Date incomplète/ })).toBeVisible();
	await expect(debut).toHaveAttribute('aria-invalid', 'true');
	await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
	expect(envois).toHaveLength(0);
	//  Complétée, la date part et le message s'efface.
	await debut.fill('2026-11-05T10:00');
	await expect(formulaire.getByRole('alert').filter({ hasText: /Date incomplète/ })).toHaveCount(0);
	expect(await enregistrer(page, formulaire, envois)).toMatchObject({ debut: '2026-11-05T10:00' });
});

/** La fiche servie avec ces champs, une Suite ouverte, et ce qu'elle postera. */
async function ouvrirUneSuite(page: Page, champs: object) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/tickets/7')
			return { ...AFFAIRE, peut_changer_etat: true, peut_repondre: true, ...champs };
	});
	const envois = await retenirLesEnvois(page, '/api/tickets/7/evolutions', 201, {
		id: 91,
		ticket_id: 7,
		type: 'etat',
		fichiers_urls: [],
	});
	await page.goto('/tickets/7');
	await attendreHydratation(page);
	await page.getByRole('button', { name: 'Ajouter une suite' }).first().click();
	return { formulaire: page.getByRole('group', { name: 'Ajouter une suite' }), envois };
}

//  ⏸ La coche « stand-by » d'une Suite (#4298) : elle part avec sa date, et choisir
//  un autre état la décoche.
test('« Ajouter une suite » : le stand-by part avec sa date, un autre état le décoche', async ({
	page,
}) => {
	const { formulaire, envois } = await ouvrirUneSuite(page, { statut: 'en_cours' });
	const coche = formulaire.getByRole('checkbox', { name: /En stand-by/ });

	await coche.check();
	await formulaire.getByRole('button', { name: /Chez le prestataire/ }).click();
	await expect(coche).not.toBeChecked();

	await coche.check();
	await formulaire.getByLabel(/Date de reprise/).fill('2099-01-15');
	await formulaire.getByRole('textbox', { name: /Commentaire/ }).fill('Devis attendu');
	await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => envois.length).toBe(1);
	expect(envois[0]).toMatchObject({
		type: 'etat',
		nouveau_statut: 'chez_prestataire',
		stand_by: true,
		stand_by_reprise: '2099-01-15',
	});
});

//  📅 Sortir de « À confirmer » (#4298) : la date de fin proposée est celle de la mise à
//  confirmer, et ne part que si on en dit une autre.
for (const [saisie, attendu] of [
	['', undefined],
	['2026-10-25', '2026-10-25'],
] as const) {
	test(`« Ajouter une suite » : date de fin ${saisie || 'proposée'} à la clôture`, async ({
		page,
	}) => {
		const { formulaire, envois } = await ouvrirUneSuite(page, {
			statut: 'a_confirmer',
			a_confirmer_le: '2026-10-22T10:00:00',
		});
		await formulaire.getByRole('button', { name: /Résolu/ }).click();
		const date = formulaire.getByLabel('Date de fin');
		await expect(date).toHaveValue('2026-10-22');
		if (saisie) await date.fill(saisie);
		await formulaire.getByRole('button', { name: 'Enregistrer' }).click();
		await expect.poll(() => envois.length).toBe(1);
		expect(envois[0]).toMatchObject({ nouveau_statut: 'résolu' });
		expect((envois[0] as { date_fin?: string }).date_fin).toBe(attendu);
	});
}
