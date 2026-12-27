import { localeCourante, type Traduire } from '#lib/i18n/index.ts';
import { sansBalises } from '#lib/texte.ts';

/**
 * Supprime toutes les balises HTML d'une chaîne.
 * Utilisé pour générer des aperçus texte depuis un contenu HTML riche (TipTap).
 * Compatible SSR (pas de dépendance DOM).
 */
export function stripHtml(html: string): string {
	return decoderEntites(sansBalises(html)).trim();
}

/** Les entités nommées que produit l'éditeur ; les numériques se décodent toutes. */
const ENTITES: Record<string, string> = {
	nbsp: ' ',
	amp: '&',
	lt: '<',
	gt: '>',
	quot: '"',
	apos: "'",
};

/**
 * Décode les entités HTML d'un texte, en UNE passe — pendant de `html.unescape`
 * côté serveur (`texte_brut`). Les cinq remplacements en série d'avant laissaient
 * les numériques : l'apostrophe de l'éditeur, `&#x27;`, s'affichait en clair
 * (17/10/2026). Une passe unique ne décode pas deux fois (`&amp;lt;` → `&lt;`).
 */
function decoderEntites(texte: string): string {
	return texte.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (entite, corps: string) => {
		if (corps[0] !== '#') return ENTITES[corps.toLowerCase()] ?? entite;
		const code =
			corps[1] === 'x' || corps[1] === 'X'
				? parseInt(corps.slice(2), 16)
				: parseInt(corps.slice(1), 10);
		return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : entite;
	});
}

/**
 * Montant en euros — format français unique de l'application.
 *
 * `1234` → `1 234 €` · `1234.5` → `1 234,50 €` · `null` → `—`
 *
 * Avant ce helper, le même champ `montant_estime` était formaté de trois façons
 * différentes selon l'écran — parfois sur la même page : `{style:'currency'}`
 * (« 1 234,00 € »), `toLocaleString('fr-FR')` suivi d'un `€` littéral
 * (« 1 234 € »), et un `Intl.NumberFormat` local avec `maximumFractionDigits: 0`
 * (qui arrondissait « 1 234,50 » en « 1 235 € »).
 *
 * `minimumFractionDigits: 0` + `maximumFractionDigits: 2` : les centimes sont
 * affichés quand ils existent — donc aucun arrondi trompeur sur un montant de
 * devis — et masqués sur un montant entier. Le `—` pour une valeur absente suit la
 * convention de `lib/date.ts`.
 */
export function fmtMontant(
	v: number | null | undefined,
	/** « USD » pour ce que facture un fournisseur d'IA : ses grilles sont en dollars. */
	devise: 'EUR' | 'USD' = 'EUR',
	/** 4 pour le coût d'UN appel d'IA (0,0041 $), que deux décimales liraient « 0 $ ». */
	decimales: 2 | 4 = 2,
): string {
	if (v == null) return '—';
	return new Intl.NumberFormat(localeCourante(), {
		style: 'currency',
		currency: devise,
		minimumFractionDigits: 0,
		maximumFractionDigits: decimales,
	}).format(v);
}

/**
 * Nombre groupé dans la langue de l'interface — format unique de tout nombre affiché.
 *
 * `1234567` → `1 234 567` · `0.5` → `0,5` · `null` → `—`
 *
 * Trois écrans (`BlocUsageIA`, `OngletConsommations`, `ConsommationIA`) écrivaient
 * chacun leur `toLocaleString('fr-FR')`, et un quatrième format de nombre n'avait
 * aucune raison de ne pas suivre (#1576). Le `—` pour une valeur absente suit
 * `fmtMontant` et `lib/date.ts`. 🔒 `npm run lint:dates` refuse la forme à la main.
 */
const OPTIONS_NOMBRE = {
	entier: {},
	une: { minimumFractionDigits: 1, maximumFractionDigits: 1 },
	deux: { minimumFractionDigits: 2, maximumFractionDigits: 2 },
} satisfies Record<string, Intl.NumberFormatOptions>;
const formatsNombre = new Map<string, Intl.NumberFormat>();

/**
 *  Le format de nombre de la langue appliquée (`#lib/i18n`, #3299) — lu à chaque appel,
 *  construit une fois par locale : `1 234,5` en français, `1,234.5` en anglais.
 */
function nombre(forme: keyof typeof OPTIONS_NOMBRE): Intl.NumberFormat {
	const cle = `${localeCourante()}:${forme}`;
	let format = formatsNombre.get(cle);
	if (!format) {
		format = new Intl.NumberFormat(localeCourante(), OPTIONS_NOMBRE[forme]);
		formatsNombre.set(cle, format);
	}
	return format;
}

export function fmtNombre(v: number | null | undefined): string {
	if (v == null) return '—';
	return nombre('entier').format(v);
}

/**
 * Une part d'un tout, en pourcentage — `34 / 10 000` → `0,34 %` · `0` ou dénominateur nul → `—`.
 *
 * Deux décimales : une part de copropriété tient en dix-millièmes, que l'arrondi à l'entier
 * ferait tous valoir « 0 % ». Le format est celui de `fmtNombre`, la virgule comprise.
 * Une part de fréquentation se lit à une décimale : `decimales = 1` (Top pages, #2358).
 */
export function fmtPartEnPourcent(
	numerateur: number,
	denominateur: number,
	decimales: 1 | 2 = 2,
): string {
	if (!denominateur) return '—';
	return fmtPourcent((numerateur / denominateur) * 100, decimales);
}

/**
 * Un taux DÉJÀ calculé, de 0 à 100 — servi par l'API (`taux`, `part`) ou arrondi par
 * l'écran : `57` → `57 %` · `null` → `—`. L'espace est insécable : « 57 » et « % » ne
 * se séparent jamais en fin de ligne.
 *
 * Sans `decimales`, le format de `fmtNombre` ; avec, celui de `fmtPartEnPourcent`, qui
 * passe par ici : une seule écriture de « nombre, espace insécable, % » (#2944 — six
 * écrans la recomposaient, l'espace sécable). 🔒 `npm run lint:dates` refuse `{x} %`.
 */
export function fmtPourcent(taux: number | null | undefined, decimales?: 1 | 2): string {
	if (taux == null) return '—';
	const format = nombre(decimales === 1 ? 'une' : decimales === 2 ? 'deux' : 'entier');
	return `${format.format(taux)}\u00a0%`;
}

/**
 * Taille en octets — échelle unique de l'application : o · Ko · Mo · Go (base 1024).
 *
 * `512` → `512 o` · `51 200` → `50 Ko` · `1 258 291` → `1,2 Mo` · `3 435 973 837` → `3,20 Go`
 *
 * Deux formateurs écrits à la main disaient la même grandeur de deux façons
 * (#1576) : `taches-colonnes.ts` en Mo / Go (`toFixed(1)` puis `toFixed(2)`, seuil
 * 1024 Mo) et `HistoriqueAnnoncesHall` en Ko / Mo (`Math.round` puis `toFixed(1)`,
 * seuil 1 Mo). L'échelle retenue est leur réunion, et elle rend **le même texte**
 * dans le cas courant de chacun : un Mo ou un Go se lit comme avant (une décimale
 * sous le Go, deux au-delà), un Ko est arrondi à l'entier.
 *
 * Ce qui change, volontairement (autorisé par l'utilisateur, 02/10/2026) :
 * - le séparateur est la **virgule** (« 1,2 Mo », et non « 1.2 Mo ») ;
 * - sous 1 Mo, l'historique des tâches disait « 0,3 Mo » : il dit « 300 Ko » ;
 * - sous 1 Ko, les deux disaient « 0 » : c'est « 512 o » ;
 * - une valeur absente est `—`, comme `fmtMontant`. Le « rien à dire » d'un
 *   poids absent ou nul (`''` dans l'historique des annonces) reste le choix de
 *   l'appelant : ce n'est pas un format.
 *
 * 🔒 `npm run lint:dates` refuse `toFixed(` et une division par 1024 hors d'ici.
 */
/**
 *  Un champ lu par son NOM, quand ce nom est une donnée — la colonne d'une table
 *  déclarée (imports d'accès, historique des tâches) — et non un champ que le type
 *  connaît d'avance. Rend `unknown` : l'appelant décide de ce qu'il en fait.
 *  Écrit ici une fois, plutôt qu'un `any` par écran (#1571).
 */
export const champDe = (objet: object | null | undefined, cle: string): unknown =>
	objet == null ? undefined : (objet as Record<string, unknown>)[cle];

/**  Les unités d'une taille de fichier, par langue (#3300) : « Ko » se dit « KB ». La
 *   langue se lit par la locale, comme le format du nombre qui les précède. */
const UNITES_OCTETS = {
	fr: ['o', 'Ko', 'Mo', 'Go'],
	en: ['B', 'KB', 'MB', 'GB'],
} as const;

export function fmtOctets(n: number | null | undefined): string {
	if (n == null) return '—';
	const [o, ko_, mo_, go] = UNITES_OCTETS[localeCourante().startsWith('en') ? 'en' : 'fr'];
	if (n < 1024) return `${fmtNombre(Math.round(n))} ${o}`;
	//  Les seuils sont ceux de l'ARRONDI : 1 048 000 octets s'écrivent « 1 023 Ko »
	//  et 1 048 500 « 1,0 Mo », jamais « 1 024 Ko » ni « 1 024,0 Mo ».
	const ko = n / 1024;
	if (ko < 1023.5) return `${fmtNombre(Math.round(ko))} ${ko_}`;
	const mo = ko / 1024;
	if (mo < 1023.95) return `${nombre('une').format(mo)} ${mo_}`;
	return `${nombre('deux').format(mo / 1024)} ${go}`;
}

/**
 * Durée en millisecondes, telle qu'un écran la fait attendre (#1632).
 *
 * `340` → `340 ms` · `1 250` → `1,3 s` · `12 400` → `12,4 s` · `null` → `—`
 *
 * Sous la seconde, les millisecondes entières ; au-delà, une décimale — une
 * attente se lit en secondes. Le `—` suit `fmtNombre` et `fmtOctets`.
 */
export function fmtDuree(ms: number | null | undefined): string {
	if (ms == null) return '—';
	if (ms < 999.5) return `${fmtNombre(Math.round(ms))} ms`;
	return `${nombre('une').format(ms / 1000)} s`;
}

/**
 * État de la touche Verr. Maj., ou `null` si l'événement ne permet pas de le savoir.
 *
 * `getModifierState()` n'existe que sur les événements clavier et souris : un
 * `FocusEvent` ne l'a pas. Or les trois pages d'authentification câblaient le
 * même handler sur `on:focus` en plus de `on:keydown`/`on:keyup`, et il levait
 * donc une `TypeError` à chaque fois que l'utilisateur cliquait dans le champ
 * mot de passe — sur la connexion, l'inscription et la réinitialisation.
 *
 * Rendre `null` plutôt que lever : au focus, l'état des touches n'est tout
 * simplement pas connaissable, ce n'est pas une erreur. L'appelant conserve
 * alors la valeur qu'il avait.
 */
export function capsLockActif(e: KeyboardEvent | FocusEvent): boolean | null {
	const getModifierState = (e as KeyboardEvent).getModifierState;
	if (typeof getModifierState !== 'function') return null;
	return getModifierState.call(e, 'CapsLock');
}

/**
 * Une note sur 5 rendue en étoiles pleines et vides — `4` → `★★★★☆`.
 *
 * Écrite deux fois dans le dépôt (l'espace CS et la fiche prestataire) jusqu'au
 * 19/08/2026, sous le même nom et avec le même corps.
 */
export function starsDisplay(note: number): string {
	const pleines = Math.round(note);
	return '★'.repeat(pleines) + '☆'.repeat(5 - pleines);
}

/**
 * Relie un calcul SANS dépendance réactive à ce qui doit le déclencher.
 *
 * ```svelte
 * $: annee = relire(contrats, anneeCourante);
 * ```
 *
 * 🔴 **Le défaut qu'il corrige.** Un `$:` ne se réexécute que si l'une des
 * variables réactives qu'il cite change. `$: annee = anneeCourante()` n'en cite
 * aucune : Svelte l'exécute une fois et plus jamais. La ligne a **l'air**
 * réactive, elle vaut un `const`, et aucune relecture ne peut le voir — c'est
 * `svelte/no-immutable-reactive-statements` qui l'a trouvé (#549, 29/08/2026).
 *
 * Quatre écritures en souffraient, dont deux avec, juste au-dessus, le
 * commentaire décrivant le rafraîchissement qui n'avait pas lieu :
 *
 * | Écran | Ce qui était figé | Ce que ça donnait |
 * |---|---|---|
 * | Reporting (×3) | l'année de référence | un onglet ouvert la nuit du réveillon annonçait les échéances de l'année passée — le commentaire disait l'empêcher |
 * | Prestataires | minuit du jour | un onglet ouvert la veille classait « en retard » ce qui devenait dû le lendemain |
 * | Sélecteur de périmètre | le périmètre par défaut | `perimetreParDefaut()` lit un état de module posé au chargement de l'arbre : avant lui, `null`, et pour toujours |
 * | Tableau de bord | la salutation | « Bonjour » à 20 h |
 *
 * ⚠️ **`dependance` n'est pas lue, et c'est tout son objet** : elle dit à Svelte
 * de quoi le calcul dépend. La citer est le geste, pas un effet de bord.
 *
 * ⚠️ **Ce n'est pas une horloge.** Le rechargement des données est le seul
 * moment où la page apprend que le temps a passé ; un onglet ouvert et immobile
 * reste en retard. Poser un `setInterval` pour ces quatre cas coûterait plus
 * qu'il ne rapporte — ce qui change est qu'une navigation suffit à corriger.
 */
export function relire<T>(dependance: unknown, calcul: () => T): T {
	void dependance;
	return calcul();
}

//  🔴 `telephonesDe` est PARTIE le 11/11/2026 (#2633) : les numéros d'un champ
//  téléphone sont SERVIS découpés et dédoublonnés (`telephones` — annuaire, fiche
//  d'un prestataire ; `api/app/utils/telephones.py`), que l'app iOS lit aussi.
//  🔒 `npm run lint:regles-partagees` refuse son retour.

//  🔴 `lotTypeLabel` et `lotTypeComplet` sont PARTIS le 04/11/2026 (#2507) : le type
//  d'un lot en clair est SERVI par l'API (`libelle_type`, `libelle_type_complet`,
//  `libelle_nature` — `api/app/utils/libelles_lot.py`), que l'app iOS lit aussi.
//  🔒 `npm run lint:regles-partagees` refuse leur retour.

//  🔴 `etageLabel` est PARTIE le 11/11/2026 (#2633) : l'étage en clair est SERVI
//  (`etage_libelle`, `etage_libelle_complet` d'un lot, `lot_etage_libelle` d'un
//  bail, `etage_libelle` d'un membre et d'un rapprochement — `api/app/utils/etages.py`),
//  que l'app iOS lit aussi. Ce qui en reste ici : les bornes de saisie.
//  🔒 `npm run lint:regles-partagees` refuse son retour, `lint:etage-libelle` sa recopie.

/**
 * Le logement de RÉFÉRENCE d'un compte — celui dont l'étage s'affiche pour lui :
 * le LOT fait autorité, la saisie prend le relais. Son étage, en nombre et en
 * clair (`etage_libelle_complet`), se lit sur lui (#2633 ; `etageDuLot` avant).
 *
 * Arbitré par Philippe le 09/09/2026 : *« préférer celle du Lot »*. L'étage d'un
 * lot vient du classeur de la copropriété ; celui que le résident saisit est un
 * repère de voisinage qu'il est le seul à pouvoir donner quand aucun lot ne le
 * porte — un locataire, un bailleur qui habite ailleurs.
 *
 * 🔴 **La désignation du logement de référence n'est PAS refaite ici.** Elle vit
 * dans `api/app/utils/etages.py` et voyage dans `est_logement_de_reference`, que
 * `GET /lots/mes-lots` pose sur le lot concerné. Une règle recalculée dans
 * l'écran aurait pris sa deuxième écriture, et la divergence que l'API SIGNALE
 * n'aurait plus été la même que celle que l'écran AFFICHE.
 *
 * ⚠️ Ce fichier a porté cette règle une première fois, sous le nom
 * `etageParDefaut` (08/09/2026) — supprimée le lendemain avec son test, puis
 * redemandée le soir même. Son bloc de documentation avait survécu à la
 * suppression : vingt-six lignes décrivant une fonction absente et citant un test
 * effacé. C'est ce commentaire-ci qui les remplace.
 *
 * ⚠️ `0` est un étage — le rez-de-chaussée. L'appelant lit `reference?.etage ?? null`,
 * jamais un test de vérité, qui effacerait le RDC.
 */
export function logementDeReference<L extends { est_logement_de_reference?: boolean }>(
	lots: L[],
): L | undefined {
	return lots.find((l) => l.est_logement_de_reference);
}

//  🔴 `libelleLogement` (« Bât. 4, T4, 2ème ») a quitté ce fichier le 03/11/2026
//  (#2500) : le serveur nomme le logement (`api/app/utils/logement.py`) et le sert
//  dans `GET /auth/me` (`libelle_logement`), que l'accueil du site ET l'app iOS
//  lisent. 🔒 `api/tests/test_libelle_logement.py` refuse son retour ici.

/**
 * Les bornes d'un étage saisi — au-delà, c'est une faute de frappe.
 *
 * 🔴 Écrites en clair dans `min="-2" max="50"` sur DEUX écrans (inscription et
 * profil), et un troisième champ s'y est ajouté le 09/09/2026 (l'étage d'un
 * logement, #835). Elles sont recopiées côté serveur dans
 * `api/app/utils/etages.py` — les contextes de build sont `./api` et `./front`,
 * seule la copie est possible — et `api/tests/test_etage_label.py` échoue si les
 * deux dérivent.
 */
export const ETAGE_MIN = -2;
export const ETAGE_MAX = 50;

/**
 * « Bât. 3 — 2ème » : où se trouve un membre, en une chaîne.
 *
 * 🔴 Écrite **trois fois** dans `espace-cs/+page.svelte` — vue édition, vue
 * lecture, résumé replié — et déjà divergente : deux employaient un tiret cadratin
 * (`—`), la troisième un demi-cadratin (`–`). Personne ne peut voir cet écart, et
 * personne ne peut le corriger : il faudrait d'abord savoir qu'il existe.
 *
 * 🔴 Les trois écrivaient aussi `Étage ${m.etage}` en clair, donc « Étage 0 » pour
 * un rez-de-chaussée et « Étage -1 » pour un sous-sol. Le libellé d'étage a UNE
 * source (`etageLabel`) depuis #835 ; ces trois-là ne la connaissaient pas, parce
 * que le contrôle d'alors ne cherchait que les comparaisons à zéro.
 *
 * ⚠️ Rend une chaîne **vide** quand on ne sait rien, jamais « — » : c'est
 * l'appelant qui décide de ce qu'il affiche à la place, et les trois sites
 * entourent déjà la valeur d'un `{#if}`.
 */
export function localisationMembre(
	m: {
		batiment_nom?: string | null;
		/** « RDC », « 2ème étage » — SERVI (`etage_libelle`, #2633), vide sans étage. */
		etage_libelle?: string | null;
	},
	/** La traduction de l'interface (`$t`, #3300). */
	t: Traduire,
): string {
	const parts = [];
	if (m.batiment_nom) parts.push(t('Bât. {nom}', { nom: m.batiment_nom }));
	//  Vide sans étage, jamais pour le rez-de-chaussée (« RDC ») : le serveur lit
	//  `0` comme un étage (`etage_label`).
	if (m.etage_libelle) parts.push(m.etage_libelle);
	return parts.join(' — ');
}

/**
 * Une valeur SAISIE en nombre, ou `null` si le champ est vide (#1516).
 *
 * 🔴 Un `<input type="number" bind:value>` vidé rend `null` (Svelte), pas `''` :
 * `v === '' ? null : Number(v)` envoyait alors `Number(null)`, soit **0** — un
 * relevé à 0 m³, un nombre de lots à 0. Et `v ? Number(v) : null` effaçait un
 * **0** réellement saisi. Vide (`''`, `null`, `undefined`, blancs) → `null` ;
 * tout le reste → `Number(v)`, 0 compris. 🔒 `npm run lint:nombre-saisi`.
 */
export function nombreOuNull(v: unknown): number | null {
	if (v === null || v === undefined || (typeof v === 'string' && v.trim() === '')) return null;
	return Number(v);
}

/**
 * La liste où l'élément de même `id` que `maj` est remplacé par lui — la réponse d'une
 * correction reportée dans la liste affichée. Écrite une fois (#3462) : dix écrans en
 * portaient chacun leur copie. Les autres éléments restent les mêmes objets.
 */
export function remplacerParId<T extends { id: unknown }>(liste: T[], maj: T): T[] {
	return liste.map((x) => (x.id === maj.id ? maj : x));
}

/** La liste où l'élément `id` reçoit les seuls champs que la réponse d'une correction rend (#4217). */
export function fusionnerParId<T extends { id: unknown }>(
	liste: T[],
	id: T['id'],
	champs: Partial<T>,
): T[] {
	return liste.map((x) => (x.id === id ? { ...x, ...champs } : x));
}

/**
 * Un ensemble NEUF où `id` est ajouté s'il manquait, retiré s'il y était : une case cochée
 * ou décochée. Neuf pour que Svelte voie le changement ; l'ensemble reçu n'est pas touché.
 * Six écrans écrivaient ces quatre lignes (#3462).
 */
export function basculerDans<T>(ensemble: Set<T>, id: T): Set<T> {
	const s = new Set(ensemble);
	if (s.has(id)) s.delete(id);
	else s.add(id);
	return s;
}
