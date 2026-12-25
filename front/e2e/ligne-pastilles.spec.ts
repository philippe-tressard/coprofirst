/*
 *  **Une affaire a la même dernière ligne sur sa carte et dans le fil.**
 *
 *  Arbitré à l'écran le 27/09/2026 : la ligne de la carte d'affaire fait la
 *  norme — catégorie, prestataires, 🔹 périmètre, qui la lit, ⚡ urgence, marqueurs,
 *  #numéro, ✍️ auteur, ✨ IA — et le fil la rend à l'identique, sans 📌 (il a son
 *  bandeau « Épinglé »). Elles différaient sur neuf points.
 *
 *  `lint:pastilles` vérifie que les cartes passent par `PastillesAffaire` ; ce
 *  test-ci vérifie ce qu'on LIT : les deux écrans sont rendus avec la même
 *  affaire (API simulée, compte CS) et leurs lignes comparées.
 */
import type { Page } from '@playwright/test';
import { MEMBRE_CS, expect, simulerApi, test } from './aides';
import { simulerAnglais } from './anglais';
import { lectureServie } from './apercus-lecture';
import { ETIQUETTE_MISE_EN_PAGE } from './mise-en-page';

const LIGNE = {
	numero: 'TK-109008',
	categorie: 'panne',
	statut: 'en_cours',
	//  L'état en clair est SERVI avec la ligne (`statut_libelle`, #2633).
	statut_libelle: 'Chez le syndic',
	//  … et le mot court du pied de gouttière (`utils/qui_a_la_main`).
	a_la_main: 'Syndic',
	prestataires_en_main: '',
	priorite: 'haute',
	//  ⚡ servie par l'API avec la ligne (`urgente`, #2508) : l'écran ne la recalcule pas.
	urgente: true,
	debut: null,
	perimetre_cible: ['bat:1'],
	public_cible: null,
	reserve_perimetre: false,
	confidentiel: false,
	epingle: true,
	assiste_ia: true,
};
const AUTEUR = 'Jean-Hervé KERBRAT';
const AFFAIRE = {
	...LIGNE,
	id: 7,
	titre: 'Porte du hall',
	description: 'Elle ne ferme plus',
	auteur_id: 2,
	auteur_nom: AUTEUR,
	//  Le nom affiché, servi par l'API (#2508).
	nom_proprietaire: AUTEUR,
	cree_le: '2026-09-26T10:00:00',
	mis_a_jour_le: '2026-09-26T10:00:00',
	photos_urls: [],
	fichiers_urls: [],
};
const FLUX = {
	items: [
		{
			id: 'tk_7',
			type: 'ticket_ouvert',
			date: '2026-09-26T10:00:00',
			titre: 'Porte du hall',
			detail: 'Elle ne ferme plus',
			badges: ['#TK-109008', 'Panne', 'urgent'],
			icon: '🛠️',
			meta: { ticket_id: 7, perimetre_codes: ['bat:1'], auteur: AUTEUR, affaire: LIGNE },
			//  Le registre est SERVI par l'API (`FluxItem.registre`, #3169) : l'écran ne le recalcule pas.
			registre: 'urgent',
		},
	],
	sante: {},
};

const simuler = (page: Page) =>
	simulerApi(page, (chemin) => {
		if (chemin === '/api/flux') return FLUX;
		if (chemin === '/api/tickets') return [AFFAIRE];
	});

/** Le texte d'une ligne, espaces normalisés. */
const texte = async (page: Page, selecteur: string) => {
	const ligne = page.locator(selecteur).first();
	//  Rendue d'abord : `innerText` ne réessaie pas, il lirait l'instant (#1830).
	await expect(ligne).toBeVisible();
	return (await ligne.innerText()).replace(/\s+/g, ' ').trim();
};

test('le fil rend la ligne de la carte d’affaire, sans 📌', async ({ page }) => {
	await simuler(page);

	await page.goto('/tickets');
	const carte = await texte(page, '.carte-liste .ec-tags');
	//  Cas zéro : la ligne de référence porte bien ce qu'on compare.
	expect(carte, 'la carte d’affaire n’a pas rendu sa ligne').toContain('#TK-109008');
	expect(carte).toContain('⚡ Urgent');
	expect(carte).toContain(`✍️ ${AUTEUR}`);

	await page.goto('/tableau-de-bord');
	const fil = await texte(page, '.flux-groupes .ec-tags');
	expect(fil).toBe(
		carte
			.replace(/📌 Épinglé ?/, '')
			.replace(/\s+/g, ' ')
			.trim(),
	);
});

/*
 *  **Rien ne sort de la ligne, au téléphone compris** (27/09/2026, arbitré à
 *  l'écran) : la ligne défilait sans barre visible, et l'auteur — son dernier
 *  élément — se lisait « ✍️ Jear ». Elle passe désormais à la ligne (au bureau
 *  aussi depuis le 22/12/2026, `EnteteCarte`). Mesuré sur la carte la plus chargée du fichier : urgente,
 *  épinglée, périmètre, IA, et un nom d'auteur long.
 */
test('l’auteur se lit en entier sur la dernière ligne', async ({ page }) => {
	await simuler(page);
	await page.goto('/tickets');
	const tags = page.locator('.carte-liste .ec-tags').first();
	await expect(tags).toContainText(`✍️ ${AUTEUR}`);
	const debord = await tags.evaluate((el) => el.scrollWidth - el.clientWidth);
	expect(debord, 'la ligne déborde : ce qui dépasse ne se voit pas').toBeLessThanOrEqual(1);
	const carte = await page.locator('.carte-liste').first().boundingBox();
	const auteur = await tags.getByText(`✍️ ${AUTEUR}`).boundingBox();
	expect(auteur!.x + auteur!.width).toBeLessThanOrEqual(carte!.x + carte!.width);
});

/*
 *  **Un périmètre long ne pousse rien hors de la carte** (22/12/2026, signalé à
 *  l'écran) : au bureau la ligne défilait sans barre, et derrière un 🔹 de cinq
 *  lieux le n° du dossier et l'auteur sortaient du cadre — carte pliée comme
 *  dépliée, sur la page Dossiers comme au fil. La ligne passe désormais à la ligne à toutes les largeurs, et le 🔹
 *  plus large qu'elle coupe son propre texte. Mesuré au bureau ET au téléphone.
 */
const PERIMETRE_LONG =
	'Bât. 1 › Hall d’entrée · Bât. 2 › Hall d’entrée · Bât. 3 › Hall d’entrée · ' +
	'Bât. 4 › Hall d’entrée · Extérieurs › Portillons';

const LIGNE_LONGUE = { ...LIGNE, perimetre_libelle: PERIMETRE_LONG };
for (const [ecran, route, selecteur] of [
	['la page Dossiers', '/tickets', '.carte-liste'],
	['le fil d’actualité', '/tableau-de-bord', '.flux-groupes .carte-liste'],
] as const) {
	test(`${ecran} : un périmètre long laisse le n° et l’auteur dans la carte, pliée et dépliée ${ETIQUETTE_MISE_EN_PAGE}`, async ({
		page,
	}) => {
		await simulerApi(page, (chemin) => {
			if (chemin === '/api/tickets') return [{ ...AFFAIRE, ...LIGNE_LONGUE }];
			if (chemin === '/api/flux')
				return {
					...FLUX,
					items: [{ ...FLUX.items[0], meta: { ...FLUX.items[0].meta, affaire: LIGNE_LONGUE } }],
				};
		});
		await page.goto(route);
		const carte = page.locator(selecteur).first();
		const tags = carte.locator('.ec-tags').first();
		const dansLaCarte = async (etat: string) => {
			//  Cas zéro : le 🔹 long est bien rendu, sinon rien ne déborderait.
			await expect(tags.locator('.badge-perimetre'), `${etat} : 🔹 absent`).toContainText(
				'Portillons',
			);
			const debord = await tags.evaluate((el) => el.scrollWidth - el.clientWidth);
			expect(
				debord,
				`${etat} : la ligne déborde, ce qui dépasse ne se voit pas`,
			).toBeLessThanOrEqual(1);
			const cadre = (await carte.boundingBox())!;
			for (const element of [
				tags.locator('.badge-perimetre'),
				tags.getByText('#TK-109008'),
				tags.getByText(`✍️ ${AUTEUR}`),
			]) {
				const boite = (await element.boundingBox())!;
				expect(boite.x + boite.width, `${etat} : sorti de la carte`).toBeLessThanOrEqual(
					cadre.x + cadre.width,
				);
			}
		};
		await dansLaCarte('pliée');
		await carte.locator('.ec-titre-btn').click();
		await expect(carte).toHaveClass(/\bexpanded\b/);
		await dansLaCarte('dépliée');
	});
}

/*
 *  **Les cartes de la communauté disent qui les lit** (#1373, arbitré le
 *  27/09/2026) : la pastille de lecture bleue a remplacé le badge orange des
 *  destinataires, ✨ ferme la ligne, et l'idée comme le sondage ne nomment pas
 *  leur auteur. Les valeurs sont celles que l'API rend (`_enrich` des annonces,
 *  listes de codes) — pas des formes inventées pour le test.
 */
const CIBLAGE = {
	perimetre_cible: [],
	public_cible: ['locataires'],
	assiste_ia: true,
	//  Qui la lit, SERVI avec l'objet (#2633) : un objet ciblé se lit comme une
	//  actualité réservée à son périmètre (`lecture_pastille.regle.lecture_ciblee`).
	lecture: lectureServie({
		categorie: 'actualite',
		public_cible: ['locataires'],
		perimetre_cible: [],
		reserve_perimetre: true,
	}),
};
const COMMUNAUTE: Record<string, unknown> = {
	'/api/annonces': [
		{
			...CIBLAGE,
			id: 3,
			titre: 'Vélo enfant',
			description: 'Bon état',
			type_annonce: 'don',
			statut: 'en_cours',
			categorie: 'divers',
			prix: null,
			negotiable: false,
			photos: [],
			auteur_prenom: 'Jeanne',
			auteur_nom: 'MARTIN',
			auteur_affiche: 'Jeanne MARTIN',
			gratuit: true,
			auteur_email: null,
			est_auteur: false,
			archivee: false,
			cree_le: '2026-09-26T10:00:00',
		},
	],
	'/api/idees': [
		{
			...CIBLAGE,
			id: 4,
			titre: 'Un composteur',
			description: 'Dans la cour',
			statut: 'ouverte',
			nb_votes: 2,
			mon_vote: false,
			auteur_id: 9,
			cree_le: '2026-09-26T10:00:00',
		},
	],
	'/api/sondages': [
		{
			...CIBLAGE,
			id: 5,
			question: 'Repeindre le hall ?',
			cloture: false,
			cloture_le: null,
			nb_votants: 3,
			auteur_id: 9,
			cree_le: '2026-09-26T10:00:00',
		},
	],
};

for (const [route, carte, auteur] of [
	['/annonces', '.carte-liste', '✍️ Jeanne MARTIN'],
	['/idees', '.carte-liste[id^="idee-"]', null],
	['/sondages', '.sondage-card', null],
] as const) {
	test(`${route} : pastille de lecture, ✨ en fin de ligne, auteur ${auteur ? 'nommé' : 'tu'}`, async ({
		page,
	}) => {
		await simulerApi(page, (chemin) => COMMUNAUTE[chemin]);
		await page.goto(route);
		const tags = page.locator(`${carte} .ec-tags`).first();
		//  Cas zéro : la carte est rendue, avec sa ligne.
		await expect(tags).toBeVisible();
		await expect(tags.locator('.pastille-lecture')).toContainText('Locataires');
		await expect(tags.locator('.badge-orange')).toHaveCount(0);
		const ligne = (await tags.innerText()).replace(/\s+/g, ' ').trim();
		expect(ligne.endsWith('✨'), `✨ ferme la ligne : « ${ligne} »`).toBe(true);
		if (auteur) expect(ligne).toContain(auteur);
		else expect(ligne).not.toContain('✍️');
	});
}

/*
 *  **La pastille se lit dans la langue du lecteur** (#3349) : le serveur la sert déjà
 *  traduite (`api/tests/test_lecture_pastille_anglaise.py`) ; l'écran n'en traduit que la
 *  phrase qui l'introduit — « Qui la lit » pour une annonce, « Qui le lit » pour un
 *  sondage. Elle restait en français, collée à la pastille anglaise.
 */
const LECTURE_ANGLAISE = {
	...(CIBLAGE.lecture as Record<string, unknown>),
	court: 'Tenants',
	titre: 'Tenants · scope only',
	phrase: 'Read by tenants, in the scope only.',
	exclus: 'Not owner-occupiers, nor landlords.',
};
for (const [route, carte] of [
	['/annonces', '.carte-liste'],
	['/sondages', '.sondage-card'],
] as const) {
	test(`${route} : la pastille s'annonce en anglais au lecteur anglais`, async ({ page }) => {
		await simulerAnglais(page, MEMBRE_CS, (chemin) => {
			const liste = COMMUNAUTE[chemin] as Record<string, unknown>[] | undefined;
			return liste?.map((o) => ({ ...o, lecture: LECTURE_ANGLAISE }));
		});
		await page.goto(route);
		const bulle = page.locator(`${carte} .pastille-lecture [aria-label]`).first();
		await expect(bulle).toHaveAttribute(
			'aria-label',
			'Who reads it: Tenants · scope only. Read by tenants, in the scope only.',
		);
	});
}

/*
 *  **La teinte d'un badge tiré d'une table est posée par `Badge`** (#1571,
 *  15/10/2026) : trente `class="badge {…}"` y sont passés, en `class:`. Le
 *  contrôle `lint:badge` lit le source ; ce test lit le RENDU — l'état, au
 *  pied de la gouttière depuis le 25/12/2026, doit porter `badge-orange`, et le même fond qu'un témoin des
 *  feuilles communes. Sans teinte posée, il retomberait sur la base `.badge`.
 */
test('le badge d’état porte la teinte de sa table', async ({ page }) => {
	await simuler(page);
	await page.goto('/tickets');
	const etat = page.locator('.carte-liste .main-gouttiere .badge', { hasText: 'Syndic' }).first();
	await expect(etat).toHaveClass(/\bbadge-orange\b/);
	const fonds = await etat.evaluate((el) => {
		const temoin = document.createElement('span');
		temoin.className = 'badge badge-orange';
		document.body.append(temoin);
		const attendu = getComputedStyle(temoin).backgroundColor;
		temoin.remove();
		return { obtenu: getComputedStyle(el).backgroundColor, attendu };
	});
	expect(fonds.attendu, 'cas zéro : le témoin n’a pas de fond').not.toBe('rgba(0, 0, 0, 0)');
	expect(fonds.obtenu).toBe(fonds.attendu);
});
