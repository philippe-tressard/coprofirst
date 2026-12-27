/*
 *  Aides partagées des tests de navigateur.
 */
import { expect, type Locator, type Page, type Route } from '@playwright/test';
import { testAvecHorloge as base } from './horloge';
import { pageTombee } from './page-tombee';
import { compteServi, reponseApercu } from './referentiels-temoins';
import { ARRIVEE_NON_DITE, AUCUN_LOT_DU_NOM, REPONSES_PAR_DEFAUT } from './reponses-par-defaut';

export { EQUIPEMENTS_TEMOINS, TABLEAU_TELEMETRIE_VIDE } from './reponses-par-defaut';

/**
 * **Le `test` de tous les specs — une exception de la page le fait échouer.**
 *
 * 🔴 #1475 (01/10/2026). Une exception levée par un effet Svelte interrompt la
 * mise à jour en cours : les effets suivants restent figés, sans un mot. Le
 * tableau de bord affichait ainsi « Bonsoir » sans prénom — les rôles et
 * l'avatar à jour, le titre non —, parce que l'API simulée rendait `[]` pour
 * le fil et que `RaccourcisRapides` lisait `undefined.tickets_ouverts`. Le test
 * tombait au hasard (selon que l'utilisateur arrivait avant ou après le fil),
 * et sa cause était une exception que personne n'écoutait : seuls deux specs
 * le faisaient, chacun pour lui.
 *
 * Une exception non rattrapée est donc un ÉCHEC, quel que soit le test.
 * 🔒 `npm run lint:e2e-test` refuse un spec qui importerait `test` directement
 * de `@playwright/test` — il échapperait à cette règle.
 */
export const test = base.extend<{ sansExceptionDePage: void }>({
	sansExceptionDePage: [
		async ({ page }, use) => {
			const exceptions: string[] = [];
			//  Le message ET le premier cadre de la pile : sans lui, on sait qu'un
			//  `undefined` a été lu, pas où. (En dev, Svelte ajoute au message la
			//  pile des COMPOSANTS, sur plusieurs lignes : d'où le premier « at ».)
			page.on('pageerror', (e) => {
				const cadre = (e.stack ?? '').split('\n').find((l) => l.trim().startsWith('at '));
				exceptions.push(`${e.message} — ${cadre?.trim() ?? '?'}`);
			});
			await use();
			expect(exceptions, 'exception non rattrapée dans la page').toEqual([]);
			expect(await pageTombee(page), 'l’écran est tombé sur la page d’erreur').toBeNull();
		},
		{ auto: true },
	],
});
export { expect };

/**
 * **Attendre que la page soit HYDRATÉE**, et pas seulement affichée.
 *
 * Les écrans sont rendus côté serveur : le formulaire de connexion existe dans
 * le HTML avant que le moindre gestionnaire ne soit posé. Un test qui remplit
 * ce formulaire trop tôt le SOUMET NATIVEMENT — la page se recharge, le
 * gestionnaire `preventDefault` n'a jamais existé, et le test échoue sur un
 * bandeau qui n'apparaîtra jamais. Même chose pour une image injectée avant que
 * la surveillance des images protégées ne soit en place : le test mesurerait
 * alors le moment de l'hydratation, pas la règle qu'il annonce.
 *
 * Le repère est posé par `#lib/imagesProtegees.ts`, depuis le `onMount` du
 * layout racine : quand il est là, le script du layout a tourné. Écrit ici une
 * fois — deux fichiers de test l'attendent, et un sélecteur recopié dans chacun
 * divergerait au premier renommage.
 */
export async function attendreHydratation(page: Page): Promise<void> {
	const debut = Date.now();
	try {
		await page.locator('html[data-images-surveillees="oui"]').waitFor({ timeout: 10000 });
	} finally {
		//  La durée est notée réussite OU échec (#1475) : un dépassement sous la
		//  charge d'un rejeu complet ne se diagnostique qu'en le comparant aux
		//  durées des tests verts du même rejeu. Bilan : `e2e/rapport-hydratation.ts`.
		test
			.info()
			.annotations.push({ type: TYPE_HYDRATATION, description: String(Date.now() - debut) });
	}
}

/**
 * **Déplier une étape d'une affaire dépliée** — « La suite », « La synthèse »
 * (`RubriqueEtape`, maquette G du 16/10/2026).
 *
 * Une carte d'affaire s'ouvre sur sa DEMANDE seule : la suite et la synthèse
 * sont pliées, et une seule étape s'ouvre à la fois. Un test qui touche à une
 * entrée du fil l'ouvre d'abord — écrit ici une fois, parce que trois specs le
 * font et qu'un sélecteur recopié divergerait au premier renommage.
 */
export async function deplierEtape(page: Page, titre: string): Promise<void> {
	const tete = page.locator('.encart-tete', { hasText: titre }).first();
	await tete.click();
	await expect(tete).toHaveAttribute('aria-expanded', 'true');
}

/** Le type de l'annotation que lit `rapport-hydratation.ts` — écrit une fois. */
export const TYPE_HYDRATATION = 'hydratation-ms';

/**
 * Un membre du conseil syndical — le compte simulé des écrans authentifiés.
 *
 * Le CS voit tout : un test qui le prend ne saute aucun onglet réservé.
 */
export const MEMBRE_CS = {
	id: 1,
	nom: 'Témoin',
	prenom: 'CS',
	email: 'temoin@exemple.test',
	statut: 'copropriétaire_résident',
	role: 'conseil_syndical',
	roles: ['conseil_syndical'],
	actif: true,
};

/**
 * Déplie une SECTION de l'onglet Télémétrie et la rend (03/10/2026) : les panneaux
 * sont des `<details>` repliés à l'arrivée, sauf « Indicateurs et fréquentation » — lire un
 * tableau demande d'abord d'ouvrir sa section, comme le fait l'administrateur.
 */
export async function deplierSectionTelemetrie(
	page: Page,
	titre: string | RegExp,
): Promise<Locator> {
	const section = page.locator('details.card', {
		has: page.locator('summary', { hasText: titre }),
	});
	await section.locator('summary').click();
	await expect(section).toHaveAttribute('open', '');
	return section;
}

/**
 * **Rendre un écran authentifié avec l'API simulée.**
 *
 * Tout est derrière une connexion : un test qui chercherait l'écran sans compte
 * serait sauté, donc faux vert (`cible-tactile.spec.ts`). On rend le VRAI écran,
 * avec `MEMBRE_CS` pour `/api/auth/me`, `REPONSES_PAR_DEFAUT` pour leurs
 * chemins, un objet vide pour la configuration, et une liste vide pour le
 * reste — sauf ce que `reponses` rend pour un chemin.
 *
 * ⚠️ Le CHEMIN doit commencer par `/api/` : un motif `/api/` n'importe où
 * intercepte aussi le module source `/src/lib/api/…`, et la page tombe en 500.
 * Écrit ici une fois : trois tests le recopiaient, avec son piège.
 */
export async function simulerApi(
	page: Page,
	reponses: (chemin: string, adresse: string) => unknown = () => undefined, // adresse : `?nom=`…
): Promise<void> {
	await page.route(
		(url) => url.pathname.startsWith('/api/'),
		(route) => {
			const chemin = new URL(route.request().url()).pathname;
			let corps = reponses(chemin, route.request().url()) ?? reponseApercu(chemin, route.request());
			if (corps === undefined) {
				if (chemin === '/api/auth/me') corps = MEMBRE_CS;
				else if (chemin in REPONSES_PAR_DEFAUT) corps = REPONSES_PAR_DEFAUT[chemin];
				else if (chemin.endsWith('/arrivee')) corps = ARRIVEE_NON_DITE;
				else if (chemin.endsWith('/lots-du-nom')) corps = AUCUN_LOT_DU_NOM;
				else if (/config|pages|parametres|sante|epingles/.test(chemin)) corps = {};
				else corps = [];
			}
			return route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify(chemin === '/api/auth/me' ? compteServi(corps) : corps),
			});
		},
	);
}

/**
 * **Retenir des lectures de l'API jusqu'à `relacher()`** — pour prouver qu'un
 * écran n'attend pas ce qu'il n'affiche pas (#1842, #1843, #1845).
 *
 * `retenu` choisit les chemins ; `corps` rend, une fois relâchée, la réponse de
 * chacun (une liste vide par défaut). À appeler APRÈS `simulerApi` : Playwright
 * essaie les routes de la plus récente à la plus ancienne. Écrite ici : deux
 * specs en recopiaient le mécanisme, et un troisième le prenait.
 */
export async function retenirApi(
	page: Page,
	retenu: (chemin: string) => boolean,
	corps: (chemin: string) => unknown = () => [],
): Promise<() => void> {
	return retenirRoute(
		page,
		(url) => retenu(url.pathname),
		(route) =>
			route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify(corps(new URL(route.request().url()).pathname)),
			}),
	);
}

/**
 * **Le module d'un composant, reconnu à son URL — lui seul** (#1940, 14/10/2026).
 *
 * Sous Vite, un composant qui porte un `<style>` part en DEUX demandes au même
 * chemin : le module, puis sa feuille (`…svelte?svelte&type=style&lang.css`).
 * Les specs comparaient le seul chemin et comptaient donc les deux : « le survol
 * précharge exactement une fois » réussissait quand `expect.poll` lisait entre
 * les deux demandes, et échouait sinon — au hasard, une fois en CI (#1939).
 * Ce prédicat était recopié dans quatre specs.
 */
export function estLeModule(url: URL | string, composant: string): boolean {
	const u = typeof url === 'string' ? new URL(url) : url;
	return u.pathname.endsWith(`/${composant}`) && !u.searchParams.has('svelte');
}

/**
 * **Retenir le module d'un composant chargé au geste jusqu'à `relacher()`** — pour
 * voir l'attente que l'écran annonce pendant qu'il arrive (`ChargementDiffere`).
 * Écrit trois fois à l'identique avant #1940.
 */
export function retenirModule(page: Page, composant: string): Promise<() => void> {
	return retenirRoute(
		page,
		(url) => estLeModule(url, composant),
		(route) => route.continue(),
	);
}

/** Le mécanisme commun : la requête attend `relacher()`, puis `suite` la traite. */
async function retenirRoute(
	page: Page,
	retenue: (url: URL) => boolean,
	suite: (route: Route) => Promise<void>,
): Promise<() => void> {
	let relacher: () => void = () => {};
	const relache = new Promise<void>((r) => (relacher = r));
	await page.route(retenue, async (route) => {
		await relache;
		await suite(route);
	});
	return () => relacher();
}

/**
 * **La boîte d'un élément, une fois qu'il a fini d'entrer** (#1625).
 *
 * 🔴 Une boîte de dialogue entre en 200 ms, de 96 % à 100 % (`modale-entree`,
 * `composants.css`). `boundingBox()` lu dans ce laps la mesure RÉDUITE : la marge
 * gauche des boutons de la confirmation, exactement 12 px à l'arrêt, en valait
 * 11,5 — et `>= 12` échouait une fois sur trente, sur des machines au repos, sans
 * jamais échouer deux rejeux de suite au même endroit. Le test mesurait
 * l'animation, pas la règle qu'il annonce.
 *
 * On attend donc que les animations finies de l'élément, de ses ancêtres et de
 * ses descendants se terminent (celles qui bouclent, un indicateur d'attente,
 * ne finiront jamais : elles sont laissées), puis que deux lectures successives
 * donnent la même boîte. La seconde lecture couvre ce que la première ne voit
 * pas — une mise en page encore en mouvement sans animation CSS.
 *
 * L'assertion du test ne s'affaiblit pas : elle porte sur la boîte à l'arrêt.
 */
export async function boiteStable(cible: Locator) {
	await cible.evaluate(async (el) => {
		const finies = () =>
			document.getAnimations().filter((a) => {
				//  Seul un `KeyframeEffect` a une cible ; un autre effet n'en a pas.
				const t = a.effect instanceof KeyframeEffect ? a.effect.target : null;
				const fini = a.effect?.getComputedTiming().iterations !== Infinity;
				return fini && t && (t.contains(el) || el.contains(t));
			});
		await Promise.all(finies().map((a) => a.finished.catch(() => undefined)));
	});
	let precedente: string | null = null;
	let boite: Awaited<ReturnType<Locator['boundingBox']>> = null;
	await expect
		.poll(
			async () => {
				boite = await cible.boundingBox();
				const lue = JSON.stringify(boite);
				const stable = boite !== null && lue === precedente;
				precedente = lue;
				return stable;
			},
			{ message: 'la boîte ne se stabilise pas', intervals: [50], timeout: 5000 },
		)
		.toBe(true);
	return boite!;
}

/**
 * **Choisir une pastille de choix comme au doigt** — on clique la PASTILLE
 * visible (`label.pastille`) qui porte le radio, puis on vérifie qu'il est
 * coché. Jamais `radio.check({ force: true })` : le radio est masqué à 1 px, et
 * il sortait de la fenêtre du profil bureau depuis la v2.131.0 (#1810). Écrite
 * ici : deux specs la prennent (correction d'une actualité en affaire).
 */
export async function choisirPastille(page: Page | Locator, nom: RegExp | string) {
	//  `page` peut être un groupe (`getByRole('radiogroup', …)`) : deux rangées d'un même
	//  écran partagent un libellé — « Automatique » du thème et de la langue, au Profil.
	const radio = page.getByRole('radio', { name: nom });
	//  L'étiquette par l'ancêtre : un `has` se lit depuis la racine, pas depuis le groupe.
	await radio.locator('xpath=ancestor::label[contains(@class, "pastille")][1]').click();
	await expect(radio).toBeChecked();
}
