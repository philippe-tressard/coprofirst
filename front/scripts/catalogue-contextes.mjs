/**
 * **Les clés à contexte** du catalogue anglais (`#lib/i18n/contexte`, #3382) : un même mot
 * français qui porte deux notions, la minoritaire suffixée de son contexte. Chacune dit les
 * fichiers où elle sert et pourquoi ; `lib-contextes.fautesDesContextes` refuse une clé à
 * contexte non déclarée ou employée ailleurs, un fichier déclaré qui emploie la clé nue ou
 * n'emploie plus la sienne, et un contexte traduit comme la clé nue (il ne servirait à rien).
 */
export const CLES_A_CONTEXTE = {
	'Titre|rubrique': {
		raison:
			'le titre d’une rubrique ou d’une consigne se dit « Heading » ; celui d’une affaire, ' +
			'd’une idée, d’une annonce, d’un avis, d’une publication ou d’un contrat, « Title » ' +
			'(glossaire `titre` / `titre_de_rubrique`, décision du 13/12/2026)',
		fichiers: [
			'lib/components/FormulaireAnnonceHall.svelte',
			'lib/components/ConsignesArrivant.svelte',
			'lib/components/ConsignesArrivantAnglais.svelte',
		],
	},
};
