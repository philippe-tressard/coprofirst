/**
 * Les clés calculées des prestataires, de leurs contrats, notations et consommations
 * (#3301) — lues par `check-catalogue.mjs`, qui en décrit la forme. Chaque table reste
 * en français dans sa source (`#lib/prestataires`, `#lib/notations`) ; le composant la
 * traduit au rendu.
 */

export function declarations({ valeur }) {
	/** Les catégories de prestataire (`TYPES_PRESTATAIRE`, #lib/prestataires). */
	const types = () => valeur('src/lib/prestataires.ts', 'TYPES_PRESTATAIRE', true);
	const libellesTypes = () => types().map((o) => o.label);
	const libellesEtDescriptifs = () => types().flatMap((o) => [o.label, o.desc]);
	/** Le libellé d'un état de notation (`PAR_ETAT`, #lib/notations). */
	const etats = () =>
		Object.values(valeur('src/lib/notations.ts', 'PAR_ETAT', true)).map((e) => e.libelle);
	return [
		{
			fichier: 'lib/components/CartePrestataire.svelte',
			raison: 'la catégorie d’un prestataire (`typePrestataireLabel`, `TYPES_PRESTATAIRE`)',
			cles: libellesTypes,
		},
		{
			fichier: 'lib/prestataires-recherche.ts',
			raison:
				'la catégorie d’un prestataire, cherchée aussi dans la langue de l’écran ' +
				'(`texteCherchable`, `TYPES_PRESTATAIRE`, #3334)',
			cles: libellesTypes,
		},
		{
			fichier: 'lib/prestataires-gouttiere.ts',
			raison:
				'ce qui classe un prestataire dans la gouttière : sa catégorie, traduite avant que ' +
				'l’émoji en soit retiré, et son abrégé (`classeTypePrestataire`)',
			cles: () => [
				...libellesTypes(),
				...Object.values(
					valeur('src/lib/prestataires-gouttiere.ts', 'MARQUES_PRESTATAIRE', false),
				).map((m) => m[1]),
			],
		},
		{
			fichier: 'lib/components/ChampsPrestataire.svelte',
			raison: 'le libellé et le détail d’une catégorie à choisir (`TYPES_PRESTATAIRE`)',
			cles: libellesEtDescriptifs,
		},
		{
			fichier: 'lib/components/OngletPrestataires.svelte',
			raison: 'l’intertitre et le descriptif d’un groupe de l’annuaire (`TYPES_PRESTATAIRE`)',
			cles: libellesEtDescriptifs,
		},
		{
			fichier: 'lib/components/FiltresPrestataires.svelte',
			raison:
				'les filtres de l’annuaire : la catégorie et son détail (`TYPES_PRESTATAIRE`), le ' +
				'cadre (`FILTRES_CONTRAT`, #lib/prestataires)',
			cles: () => [
				...libellesEtDescriptifs(),
				...valeur('src/lib/prestataires.ts', 'FILTRES_CONTRAT', true).map((o) => o.label),
			],
		},
		{
			fichier: 'lib/components/FormulaireNotation.svelte',
			raison:
				'l’état d’une notation (`PAR_ETAT`) et les motifs à cocher (`POINTS_FORTS`, ' +
				'`POINTS_FAIBLES`, #lib/notations) — la phrase ENREGISTRÉE reste en français',
			cles: () => [
				...etats(),
				...valeur('src/lib/notations.ts', 'POINTS_FORTS', true),
				...valeur('src/lib/notations.ts', 'POINTS_FAIBLES', true),
			],
		},
		{
			fichier: 'lib/components/NotationsPrestataire.svelte',
			raison: 'l’état d’une notation ou d’une moyenne (`PAR_ETAT`, #lib/notations)',
			cles: etats,
		},
		{
			fichier: 'lib/notations.ts',
			raison:
				'la phrase générée d’un avis, rendue dans la langue du lecteur (`commentaireLu`, ' +
				'#3343) : ses préfixes sans leur espace finale (`FORME_COMMENTAIRE`) et ses motifs ' +
				'(`POINTS_FORTS`, `POINTS_FAIBLES`)',
			cles: () => {
				const forme = valeur('src/lib/notations.ts', 'FORME_COMMENTAIRE', true);
				return [
					forme.prefixeForts.trimEnd(),
					forme.prefixeFaibles.trimEnd(),
					...valeur('src/lib/notations.ts', 'POINTS_FORTS', true),
					...valeur('src/lib/notations.ts', 'POINTS_FAIBLES', true),
				];
			},
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	'{n} contact(s)': 'même forme dans les deux langues (le résumé de la section Contacts)',
	Contacts: 'même mot dans les deux langues',
	'Documents ({n})': 'même mot dans les deux langues',
	Excellent: 'même mot dans les deux langues (l’état d’une notation)',
	'MAINT.': 'abrégé de « maintenance », le même en anglais (gouttière d’un prestataire)',
};
