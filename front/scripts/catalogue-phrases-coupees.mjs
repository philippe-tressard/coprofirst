/**
 * Les phrases coupées autour d'une balise (#3422, `lib-phrases-coupees.mjs`), par fichier.
 *
 * `PLAFONDS_PHRASES_COUPEES` : des phrases encore coupées, à recomposer. VIDE depuis #3499,
 * et il le reste : une jonction neuve échoue — une clé par phrase, le mot en valeur par
 * `PhraseBalisee` —, ou se déclare dans `NON_PHRASES` si elle ne coupe pas une phrase.
 *
 * `NON_PHRASES` : des jonctions qui ne coupent pas une phrase — un libellé suivi de valeurs,
 * un titre suivi d'une liste ou d'une phrase indépendante —, que l'anglais n'a pas à
 * réordonner. Chacune dit pourquoi ; le contrôle échoue si le compte n'y est plus.
 */
export const PLAFONDS_PHRASES_COUPEES = {};

export const NON_PHRASES = {
	'lib/components/BandeauInstallation.svelte': {
		n: 2,
		raison: 'titre en gras du bandeau, puis une phrase indépendante',
	},
	'lib/components/CarteEquipement.svelte': {
		n: 1,
		raison: '« Utilisé par » : un intitulé suivi d’une liste séparée par des points',
	},
	'lib/components/ChangementsEvolution.svelte': {
		n: 1,
		raison: '« Statut : » suivi de l’ancien et du nouveau statut en gras, séparés par une flèche',
	},
	'lib/components/FormulaireAnnonceHall.svelte': {
		n: 1,
		raison:
			'l’aide du format (une phrase complète, au conditionnel), puis « Prévu : {format} » en gras, indépendant (#3499)',
	},
	'lib/components/MessagesPlanifiesWhatsApp.svelte': {
		n: 1,
		raison: 'une liste d’exemples de mise en forme (`*gras*`, `~barré~`), pas une phrase',
	},
	'lib/components/CorrectionImportAcces.svelte': {
		n: 1,
		raison:
			'« Indices du fichier » : une liste séparée par des points, dont l’intitulé de la colonne clé suivi de sa valeur en `<code>` (#3499)',
	},
	'lib/components/reporting/VuePrestataires.svelte': {
		n: 1,
		raison: '« Catégorie : » suivi de sa valeur',
	},
};
