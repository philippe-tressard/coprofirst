/**
 *  Ce que le contrôle de la palette sombre MESURE (#2174, lot S3, 29/10/2026) —
 *  la table déclarée, séparée de la mécanique (`check-palette-sombre.mjs`).
 *
 *  ## Les paires
 *
 *  Un texte ou un trait, posé sur un fond, tels que les écrans les emploient —
 *  reprises de la maquette arbitrée (58 paires), étendues aux jetons du lot S2.
 *  `[usage, avant-plan, fond, seuil]` : 4,5 pour un texte, 3 pour un pictogramme,
 *  un liseré ou la bordure d'un champ (WCAG 1.4.3 et 1.4.11). Les deux plans
 *  sont des expressions CSS (`var()`, `color-mix`, `rgba`) résolues dans les
 *  jetons du thème mesuré. Les badges de `composants.css` sont mesurés en plus,
 *  par leurs propres règles, sans être recopiés ici.
 *
 *  Chaque paire se mesure dans LES DEUX thèmes. Une paire qui échoue déjà au
 *  clair le dit dans son cinquième champ — la raison, et le ticket qui la suit ;
 *  le contrôle échoue si elle cesse d'échouer (l'écart se retire alors d'ici).
 *  Au sombre, aucun écart n'est admis.
 */

const T = 4.5;
const M = 3;
/**
 *  Une marque des répartitions (`BarresCroisees`) : sa tranche sur la piste de la
 *  barre, et sa pastille de légende sur la page.
 */
const marque = (jeton, nom) => [
	[`${nom} sur la piste`, `var(--${jeton})`, 'var(--color-neutre-fond)', M],
	[`${nom} sur la page`, `var(--${jeton})`, 'var(--color-bg)', M],
];
const serie = (i) => marque(`serie-${i}`, `Série ${i}`);
const palier = (i) => marque(`palier-${i}`, `Palier ${i}`);
const FILS = [
	'rouge',
	'ambre',
	'olive',
	'vert',
	'sarcelle',
	'cyan',
	'indigo',
	'violet',
	'fuchsia',
	'rose',
	'inconnu',
];
/**
 *  Une étape du kanban, en TEXTE : son intitulé sur l'en-tête de colonne (le fond
 *  de page), et son compte sur sa teinte à 10,2 % posée sur ce fond (`kanban.css`,
 *  `.kb-col-head`, `.kb-col-count`).
 */
const etape = (nom) => [
	[`Étape « ${nom} » du kanban`, `var(--kanban-${nom})`, 'var(--color-bg)', T],
	[
		`Compte de l’étape « ${nom} »`,
		`var(--kanban-${nom})`,
		`color-mix(in srgb, var(--kanban-${nom}) 10.2%, var(--color-bg))`,
		T,
	],
];
/** Une pastille de périmètre : le blanc sur sa teinte (`kanban.css`, `.kb-tag`). */
const pastille = (teinte) => [
	`Pastille de périmètre ${teinte}`,
	'var(--color-sur-plein)',
	`var(--teinte-${teinte})`,
	T,
];

export const PAIRES = [
	['Texte courant sur la page', 'var(--color-text)', 'var(--color-bg)', T],
	['Texte courant sur une carte', 'var(--color-text)', 'var(--color-surface)', T],
	['Texte atténué sur la page', 'var(--color-text-muted)', 'var(--color-bg)', T],
	['Texte atténué sur une carte', 'var(--color-text-muted)', 'var(--color-surface)', T],
	['Texte atténué sur encart neutre', 'var(--color-text-muted)', 'var(--color-neutre-fond)', T],
	['Lien sur une carte', 'var(--color-primary)', 'var(--color-surface)', T],
	['Lien sur la page', 'var(--color-primary)', 'var(--color-bg)', T],
	['Lien sur encart neutre', 'var(--color-primary)', 'var(--color-neutre-fond)', T],
	['Compte lié d’une ligne réglée', 'var(--color-success)', 'var(--color-neutre-fond)', T],
	['« Non lié » d’une ligne réglée', 'var(--color-warning-texte)', 'var(--color-neutre-fond)', T],
	['Entrée de navigation active', 'var(--color-primary)', 'var(--color-primary-light)', T],
	['Toast info (texte appuyé)', 'var(--color-primary-dark)', 'var(--color-primary-light)', T],
	['Bouton primaire', 'var(--color-sur-plein)', 'var(--color-primary-plein)', T],
	['Bouton primaire (survol)', 'var(--color-sur-plein)', 'var(--color-primary-plein-survol)', T],
	['Bouton danger', 'var(--color-sur-plein)', 'var(--color-danger-plein)', T],
	['Aplat succès', 'var(--color-sur-plein)', 'var(--color-success-plein)', T],
	['Aplat succès (survol)', 'var(--color-sur-plein)', 'var(--color-success-plein-survol)', T],
	['Aplat info', 'var(--color-sur-plein)', 'var(--color-info-plein)', T],
	['Aplat sarcelle', 'var(--color-sur-plein)', 'var(--color-sarcelle-plein)', T],
	[
		'Aplat or (avatar, médaillon, pastille)',
		'var(--color-sur-accent)',
		'var(--color-accent-plein)',
		T,
	],
	['En-tête d’accueil : titre', 'var(--color-text-inverse)', 'var(--color-primary-plein)', T],
	[
		'En-tête d’accueil : mention',
		'var(--color-sur-plein-discret)',
		'var(--color-primary-plein)',
		T,
	],
	['Badge et toast succès', 'var(--color-success-texte)', 'var(--color-success-fond)', T],
	['Badge avertissement', 'var(--color-warning-texte)', 'var(--color-warning-fond)', T],
	['Toast erreur', 'var(--color-danger)', 'var(--color-danger-fond)', T],
	['Message d’erreur de champ', 'var(--color-danger)', 'var(--color-surface)', T],
	['Badge info (conseil)', 'var(--color-info)', 'var(--color-info-fond)', T],
	['Badge violet', 'var(--color-violet)', 'var(--color-violet-fond)', T],
	['Badge sarcelle', 'var(--color-sarcelle)', 'var(--color-sarcelle-fond)', T],
	['Badge orange (urgence)', 'var(--color-orange-texte)', 'var(--color-orange-fond)', T],
	['Badge jaune (en cours)', 'var(--color-jaune-texte)', 'var(--color-jaune-fond)', T],
	['Tuile d’import « rattaché »', 'var(--color-import-lie)', 'var(--color-surface)', T],
	['Bordure de champ sur carte', 'var(--color-border-champ)', 'var(--color-surface)', M],
	['Bordure de champ sur son fond', 'var(--color-border-champ)', 'var(--color-bg)', M],
	['Focus : bordure du champ', 'var(--color-primary)', 'var(--color-bg)', M],
	['Liseré d’avertissement', 'var(--color-warning)', 'var(--color-surface)', M],
	['Liseré de succès', 'var(--color-success)', 'var(--color-surface)', M],
	['Liseré de danger', 'var(--color-danger)', 'var(--color-surface)', M],
	['Liseré d’info', 'var(--color-info)', 'var(--color-surface)', M],
	['Icône vert Parc', 'var(--color-secondary)', 'var(--color-surface)', M],
	['Icône or', 'var(--color-accent)', 'var(--color-surface)', M],
	...[1, 2, 3, 4, 5, 6, 7, 8].flatMap(serie),
	...[1, 2, 3, 4].flatMap(palier),
	...FILS.map((f) => [`Fil : ${f}`, `var(--fil-${f})`, `var(--fil-${f}-fond)`, T]),
	...['ag', 'cs', 'syndic', 'fournisseur', 'termine', 'annule'].flatMap(etape),
	...[...Array.from({ length: 13 }, (_, i) => i + 1), 'copropriete'].map(pastille),
];

/**
 *  Les jetons de THÈME : ceux que le bloc sombre doit couvrir. Un jeton de
 *  `:root` dont la valeur est une couleur hors de ces familles fait échouer —
 *  une famille neuve ne passe pas sous le contrôle sans un mot.
 */
export const FAMILLES = [
	'--color-',
	'--serie-',
	'--palier-',
	'--fil-',
	'--teinte-',
	'--kanban-',
	'--shadow',
];

/**
 *  Les jetons qui gardent leur valeur au sombre, et pourquoi. Le contrôle échoue
 *  si l'un d'eux est aussi redéfini dans le bloc sombre, ou n'existe plus.
 */
const APLAT_DE_PERIMETRE =
	'aplat de pastille sous un texte --color-sur-plein : le couple ne dépend pas du thème';
const BLANC_SUR_APLAT = 'blanc translucide sur un aplat, qui reste foncé au sombre';
const OMBRE_NOIRE = 'ombre noire, lisible sur les deux fonds — valeur d’avant #2946';
export const IDENTIQUES = {
	'--color-text-inverse': 'texte clair sur l’aplat primaire, qui reste foncé',
	'--color-sur-plein': 'texte sur un aplat, qui reste foncé au sombre',
	'--color-sur-voile': 'texte sur un voile noir, sombre dans les deux thèmes',
	'--color-sur-accent': 'texte sur l’or, qui ne change pas',
	//  Les couleurs officielles d'un drapeau ne suivent pas le thème (#3301).
	'--color-drapeau-bleu-fr': 'couleur officielle du drapeau français',
	'--color-drapeau-rouge-fr': 'couleur officielle du drapeau français',
	'--color-drapeau-bleu-gb': 'couleur officielle du drapeau du Royaume-Uni',
	'--color-drapeau-rouge-gb': 'couleur officielle du drapeau du Royaume-Uni',
	'--color-drapeau-blanc': 'le blanc des deux drapeaux',
	//  Le logo de Google, que ses règles d'usage interdisent de recolorer (#3775).
	'--color-google-rouge': 'couleur officielle du logo de Google',
	'--color-google-bleu': 'couleur officielle du logo de Google',
	'--color-google-jaune': 'couleur officielle du logo de Google',
	'--color-google-vert': 'couleur officielle du logo de Google',
	//  Les jetons d'usage de #2946 (24/11/2026) : des valeurs sorties telles quelles de
	//  leur composant, qui ne suivaient pas le thème — elles ne le suivent toujours pas.
	'--color-voile-menu':
		'voile noir sous le menu mobile : il assombrit la page dans les deux thèmes',
	'--color-voile-sur-plein': BLANC_SUR_APLAT,
	'--color-voile-sur-plein-survol': BLANC_SUR_APLAT,
	'--color-sur-plein-secondaire': BLANC_SUR_APLAT,
	'--color-hachure-sur-plein': BLANC_SUR_APLAT,
	'--color-ombre-defilement':
		'ombre de défilement d’un tableau, valeur d’avant #2946 gardée au sombre (non retravaillée)',
	'--shadow-modale': OMBRE_NOIRE,
	'--shadow-survol-carte': OMBRE_NOIRE,
	'--shadow-medaillon': OMBRE_NOIRE,
	...Object.fromEntries(
		[...Array.from({ length: 12 }, (_, i) => `--teinte-${i + 1}`), '--teinte-copropriete'].map(
			(n) => [n, APLAT_DE_PERIMETRE],
		),
	),
};
