/**
 * Les phrases coupées autour d'une balise (#3422, `lib-phrases-coupees.mjs`), par fichier.
 *
 * `PLAFONDS_PHRASES_COUPEES` : des phrases encore coupées, à recomposer (#3499). Il ne fait
 * que BAISSER : un fichier recomposé sort de la table, et rien ne s'y ajoute.
 *
 * `NON_PHRASES` : des jonctions qui ne coupent pas une phrase — un libellé suivi de valeurs,
 * un titre suivi d'une liste ou d'une phrase indépendante —, que l'anglais n'a pas à
 * réordonner. Chacune dit pourquoi ; le contrôle échoue si le compte n'y est plus.
 */
export const PLAFONDS_PHRASES_COUPEES = {
	'lib/components/CorrectionImportLot.svelte': 1,
	'lib/components/OngletGestionLocative.svelte': 1,
	'lib/components/OngletLegal.svelte': 2,
	'lib/components/RubriqueHistorique.svelte': 1,
	'lib/components/TachesPlanifiees.svelte': 1,
	'routes/(app)/faq/+page.svelte': 3,
	'routes/auth/inscription/+page.svelte': 1,
};

export const NON_PHRASES = {
	'lib/components/BandeauInstallation.svelte': {
		n: 2,
		raison: 'titre en gras du bandeau, puis une phrase indépendante',
	},
	'lib/components/CarteEquipement.svelte': {
		n: 1,
		raison: '« Utilisé par » : un intitulé suivi d’une liste séparée par des points',
	},
	'lib/components/MessagesPlanifiesWhatsApp.svelte': {
		n: 1,
		raison: 'une liste d’exemples de mise en forme (`*gras*`, `~barré~`), pas une phrase',
	},
	'lib/components/RubriqueHistorique.svelte': {
		n: 1,
		raison: '« Statut : » suivi de l’ancien et du nouveau statut en gras, séparés par une flèche',
	},
	'lib/components/reporting/VuePrestataires.svelte': {
		n: 1,
		raison: '« Catégorie : » suivi de sa valeur',
	},
};
