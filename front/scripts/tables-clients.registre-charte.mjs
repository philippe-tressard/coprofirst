/**
 * Le registre des tables clientes, part de la CHARTE : jetons CSS, palettes, tracé des
 * pictogrammes, et les tables qui disent quel jeton peint quoi (nature d'une affaire,
 * tranche du Reporting, zone et signe du plan des lots).
 *
 *  Une valeur garde son texte (`var(--…)`, `color-mix(…)`). La cascade résolue — au
 *  sombre, la charte sombre sur la palette claire, puis la palette sombre par-dessus —
 *  est publiée une fois, `palettesResolues` (#2754) : les apps n'ont plus à la refaire.
 *
 * La forme d'une entrée se lit en tête de `tables-clients.registre.mjs`, qui réunit les deux
 * parts ; un nom déclaré des deux côtés est refusé (`--selftest`).
 */
export const CHARTE = {
	jetonsCharte: {
		source: 'src/styles/socle.css@:root',
		quoi: 'les jetons de la charte au clair (couleurs, tailles, rayons…), palette « seine »',
		lecteur: 'scripts/generateurs/palettes.py',
	},
	jetonsCharteSombre: {
		source: "src/styles/palette-sombre.css@:root[data-theme='dark']",
		quoi: 'les jetons que le thème sombre redéfinit',
		lecteur: 'scripts/generateurs/palettes.py',
	},
	palettesClaires: {
		source: "src/styles/palettes.css@:root[data-palette='*']",
		quoi: "les jetons que chaque palette d'une résidence redéfinit au clair, par code",
		lecteur: 'scripts/generateurs/palettes.py',
	},
	palettesSombres: {
		source: "src/styles/palettes.css@:root[data-palette='*'][data-theme='dark']",
		quoi: 'les jetons que chaque palette redéfinit au sombre, par code',
		lecteur: 'scripts/generateurs/palettes.py',
	},
	palettesResolues: {
		derivee: true,
		quoi: 'les jetons --color-*, --fil-*, --kanban-*, --serie-* et --palier-* de chaque palette (seine comprise), au clair et au sombre, déjà résolus en #rrggbb ou rgba(…) : la cascade et les var() du site, calculées une fois (#2754)',
		lecteur: 'scripts/generateurs/palettes.py',
	},
	teinteNature: {
		source: "src/styles/normes.css@[data-nature='*']",
		quoi: "la teinte forte de la gouttière de chaque nature d'affaire",
		lecteur: 'scripts/generateurs/affaires.py',
	},
	tranchesRepartition: {
		source: "src/lib/components/reporting/BarresCroisees.svelte@[data-teinte='*']",
		quoi: "la couleur de chaque tranche d'une répartition du Reporting, selon la teinte servie",
		lecteur: 'scripts/generateurs/delegations_cs.py',
	},
	teintesPlan: {
		source: 'src/lib/plan/teintes.ts#TEINTES_PLAN',
		quoi: "le plan des lots : le jeton du fond et celui du trait de chaque `teinte` servie par /plan/niveaux* ; `voile`, facultatif, se peint par-dessus le fond à l'opacité `part` ; une teinte inconnue se peint comme `commune` (#4048)",
		lecteur: 'scripts/generateurs/plan.py',
	},
	signesPlan: {
		source: 'src/lib/plan/signes.ts#SIGNES_PLAN',
		quoi: 'le plan des lots : le pictogramme (nom Lucide) et le jeton de la pastille de chaque `nature` de signe servie par /plan/niveaux* ; le pictogramme et le cerne sont en --color-sur-plein (#4048)',
		lecteur: 'scripts/generateurs/plan.py',
	},
	attributsTrace: {
		source: 'src/lib/icones.ts#ATTRIBUTS_TRACE',
		quoi: 'les attributs du <svg> autour de chaque pictogramme (le trait du site)',
		lecteur: 'scripts/generateurs/pictogrammes.py',
	},
};
