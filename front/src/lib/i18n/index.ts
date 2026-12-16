/**
 *  **La langue de l'interface** — le seul module qui la tient (#3299, chantier #3291).
 *
 *  ## Ce qui est décidé ailleurs, et lu ici
 *
 *  La langue suit chaque utilisateur (Philippe, 09/12/2026) : son choix au Profil, sinon
 *  celle de son appareil. Le SERVEUR applique la règle (`GET /langue`, `utils/langue`,
 *  #3296) ; le front la LIT et ne la rejoue pas. Le français est la langue source : il
 *  n'a pas de catalogue, la clé de `$t('Se connecter')` EST le libellé français
 *  (`standards/11` §8). L'anglais vit dans `./en/`, chargé seulement quand il sert.
 *
 *  ## D'où vient la langue d'une page
 *
 *  `hooks.server.ts` lit `GET /langue` pour la requête (cookie, `Accept-Language`, hôte),
 *  écrit `<html lang>` et la passe au layout racine (`data.langue`), dont le `load`
 *  universel joint le catalogue. Le layout racine l'ACTIVE en tête de rendu
 *  (`activerLangue`). Sans réponse du serveur (`null` : poste sans API, panne), la page
 *  part en français et le navigateur la relit lui-même au montage (`appliquerLangue`).
 *
 *  ## 🔴 Un état de MODULE, et pourquoi c'est sûr ici
 *
 *  Sur le serveur, un module est partagé entre les requêtes. L'état ci-dessous est posé
 *  au DÉBUT du rendu par le layout racine, et le rendu de Svelte est synchrone : deux
 *  requêtes ne s'entrelacent pas. Un rendu serveur asynchrone casserait cette garantie —
 *  `lint:catalogue` le refuse (`renduAsynchrone`). Pour la même raison, rien ne se
 *  traduit à la PORTÉE d'un module (une table `.ts` évaluée une fois) : on traduit au
 *  rendu.
 *
 *  🔒 `npm run lint:catalogue` (clés, glossaire, zones traduites),
 *  `e2e/langue-interface.spec.ts`.
 */
import { writable, type Readable } from 'svelte/store';
import { sansContexte } from '#lib/i18n/contexte.ts';

export const LANGUES = ['fr', 'en'] as const;
export type Langue = (typeof LANGUES)[number];

/** Le pays d'un drapeau (`Drapeau`). */
export type Pays = 'fr' | 'gb';

/** Chaque langue dite dans la sienne — « English » se lit de qui ne lit pas « Anglais » —, et
 *  son drapeau : le Royaume-Uni dit « English » (Philippe, 10/12/2026). La seule source du
 *  couple langue → drapeau (#3359) : le Profil (`ChoixLangue`) et l'Annuaire de l'Espace CS
 *  (`LienConsignes`, `OngletAnnuaireCS`) la lisent. */
export const LANGUES_AFFICHEES: Record<Langue, { nom: string; drapeau: Pays }> = {
	fr: { nom: 'Français', drapeau: 'fr' },
	en: { nom: 'English', drapeau: 'gb' },
};

/** La langue source : celle des clés, et de qui n'a rien d'admis. */
export const LANGUE_SOURCE: Langue = 'fr';

/** La locale des formats (dates, nombres, montants) de chaque langue. L'anglais est
 *  celui du Royaume-Uni : jour/mois/année et 24 h, comme le lit une copropriété
 *  française ; le fuseau reste Europe/Paris (`#lib/date`). */
const LOCALES: Record<Langue, string> = { fr: 'fr-FR', en: 'en-GB' };

/** Un catalogue traduit : clé française → texte dans la langue. */
export type Catalogue = Readonly<Record<string, string>>;
export type Valeurs = Record<string, string | number>;
export type Traduire = (cle: string, valeurs?: Valeurs) => string;

export function estLangue(x: unknown): x is Langue {
	return typeof x === 'string' && (LANGUES as readonly string[]).includes(x);
}

/**
 *  La langue à appliquer, d'après la réponse de `GET /langue` — `null` si la réponse
 *  n'en est pas une (corps vide, liste, langue inconnue) : l'appelant garde le français.
 *  Le serveur y a déjà appliqué la règle — le choix du compte, sinon l'appareil — : le
 *  front la suit telle quelle depuis que tous les écrans sont traduits (#3301).
 */
export function langueAAppliquer(servie: unknown): Langue | null {
	if (!servie || typeof servie !== 'object') return null;
	const { langue } = servie as { langue?: unknown };
	return estLangue(langue) ? langue : null;
}

/** Le catalogue d'une langue, chargé à la demande — le français n'en a pas. */
export async function chargerCatalogue(langue: Langue): Promise<Catalogue | null> {
	if (langue === LANGUE_SOURCE) return null;
	return (await import('#lib/i18n/en/index.ts')).CATALOGUE_EN;
}

/** Remplace les `{nom}` du texte par leurs valeurs ; une variable absente reste écrite. */
function remplir(texte: string, valeurs?: Valeurs): string {
	if (!valeurs) return texte;
	return texte.replace(/\{(\w+)\}/g, (m, nom: string) =>
		nom in valeurs ? String(valeurs[nom]) : m,
	);
}

/** Le repli d'une clé non traduite — le français — perd son contexte (`Titre|rubrique` →
 *  « Titre », `#lib/i18n/contexte`). */
function traducteur(catalogue: Catalogue | null): Traduire {
	return (cle, valeurs) => remplir(catalogue?.[cle] ?? sansContexte(cle), valeurs);
}

/** `$tn('{n} dossier', '{n} dossiers', n)` : les deux formes sont des clés françaises. */
export type TraduirePluriel = (
	singulier: string,
	pluriel: string,
	n: number,
	valeurs?: Valeurs,
) => string;

/**
 *  La forme qu'un nombre prend dans une langue. Le français met 0 et 1 au singulier
 *  (« 0 affaire »), l'anglais seulement 1 (« 0 cases ») : la règle est celle de la langue
 *  AFFICHÉE, jamais celle des clés. Le français garde `n > 1`, l'écriture des 84 accords
 *  du front avant #3300 : le texte français ne change pas d'un caractère. PURE.
 */
export function estPluriel(langue: Langue, n: number): boolean {
	return langue === 'fr' ? n > 1 : n !== 1;
}

function traducteurPluriel(langue: Langue, traduire: Traduire): TraduirePluriel {
	return (singulier, pluriel, n, valeurs) =>
		traduire(estPluriel(langue, n) ? pluriel : singulier, { n, ...valeurs });
}

let courante: Langue = LANGUE_SOURCE;
const langueStore = writable<Langue>(LANGUE_SOURCE);
const traduction = writable<Traduire>(traducteur(null));
const traductionPluriel = writable<TraduirePluriel>(
	traducteurPluriel(LANGUE_SOURCE, traducteur(null)),
);

/** La langue appliquée — lue par le réglage du Profil. */
export const langue: Readable<Langue> = { subscribe: langueStore.subscribe };

/** `{$t('Se connecter')}`, `$t('Bonjour {prenom}', { prenom })` : la clé est le libellé français. */
export const t: Readable<Traduire> = { subscribe: traduction.subscribe };

/**
 *  `{$tn('{n} dossier', '{n} dossiers', n)}` : l'accord en nombre, deux clés littérales
 *  (`lint:catalogue` lit les deux), `{n}` fourni d'office. Jamais `n > 1 ? 's' : ''` dans
 *  une zone traduite : l'anglais ne s'accorde pas comme le français.
 */
export const tn: Readable<TraduirePluriel> = { subscribe: traductionPluriel.subscribe };

/** La locale des formats de la langue appliquée — lue par `#lib/date` et `#lib/utils` à chaque appel. */
export function localeCourante(): string {
	return LOCALES[courante];
}

/**
 *  Active une langue et son catalogue, déjà chargé. Appelé par le layout racine en tête
 *  de rendu, et par `appliquerLangue`. Le seul endroit qui écrit `<html lang>` dans le
 *  navigateur (`standards/11` §12) ; le serveur l'écrit dans le gabarit.
 */
export function activerLangue(voulue: Langue, catalogue: Catalogue | null): void {
	courante = voulue;
	langueStore.set(voulue);
	const traduire = traducteur(voulue === LANGUE_SOURCE ? null : catalogue);
	traduction.set(traduire);
	traductionPluriel.set(traducteurPluriel(voulue, traduire));
	if (typeof document !== 'undefined' && document.documentElement.lang !== voulue)
		document.documentElement.lang = voulue;
}

/** Charge le catalogue puis active la langue — dans le navigateur, après le premier rendu. */
export async function appliquerLangue(voulue: Langue): Promise<void> {
	if (voulue === courante) return;
	activerLangue(voulue, await chargerCatalogue(voulue));
}
