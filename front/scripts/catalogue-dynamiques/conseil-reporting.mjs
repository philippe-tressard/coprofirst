/**
 * Les clés calculées du reporting de l'Espace CS et du point CS / Syndic (#3301) — lues
 * par `check-catalogue.mjs`, qui en décrit la forme. Chaque table reste en français dans
 * sa source (`#lib/reporting`, `#lib/entretien-periodique`, `#lib/points-conseil`,
 * `#lib/prestataires`) ; le composant la traduit au rendu.
 */

export function declarations({ valeur }) {
	/** L'état d'un point (`ETATS_POINT`, #lib/points-conseil). */
	const etatsPoint = () =>
		Object.values(valeur('src/lib/points-conseil.ts', 'ETATS_POINT', true)).map((e) => e.libelle);
	/** Les trois groupes du Qui (`GROUPES_PRESENTS`, #lib/points-conseil). */
	const groupes = () =>
		valeur('src/lib/points-conseil.ts', 'GROUPES_PRESENTS', true).map((g) => g.libelle);
	/** Le groupe « CS et présents » (`LIBELLE_CS_ET_PRESENTS`, #lib/points-conseil). */
	const csEtPresents = () => [valeur('src/lib/points-conseil.ts', 'LIBELLE_CS_ET_PRESENTS', true)];
	return [
		{
			fichier: 'lib/components/reporting/BilanVisites.svelte',
			raison: 'les compteurs du bilan des visites (`COMPTEURS_VISITE`, #lib/entretien-periodique)',
			cles: () =>
				valeur('src/lib/entretien-periodique.ts', 'COMPTEURS_VISITE', true).map((c) => c.libelle),
		},
		{
			fichier: 'lib/components/reporting/CrGlobal.svelte',
			raison:
				'l’état du point, les groupes du Qui et le groupe « CS et présents » ' +
				'(#lib/points-conseil)',
			cles: () => [...etatsPoint(), ...groupes(), ...csEtPresents()],
		},
		{
			fichier: 'lib/components/reporting/FormulairePoint.svelte',
			raison: 'l’intitulé de chaque groupe du Qui (`GROUPES_PRESENTS`, #lib/points-conseil)',
			cles: groupes,
		},
		{
			fichier: 'lib/components/reporting/PointConseil.svelte',
			raison: 'l’état du point (`ETATS_POINT`, #lib/points-conseil)',
			cles: etatsPoint,
		},
		{
			fichier: 'lib/components/reporting/SaisieCrAffaire.svelte',
			raison: 'la case « CS et présents » (`LIBELLE_CS_ET_PRESENTS`, #lib/points-conseil)',
			cles: csEtPresents,
		},
		{
			fichier: 'routes/point-cs/[jeton]/+page.svelte',
			raison: 'la marque « CS et présents » (`LIBELLE_CS_ET_PRESENTS`, #lib/points-conseil)',
			cles: csEtPresents,
		},
		{
			fichier: 'lib/components/reporting/TableauAffaires.svelte',
			raison:
				'le motif du signal « a évolué » (`MOTIFS_EVOLUTION`, `MOTIF_EVOLUTION_PAR_DEFAUT`, ' +
				'#lib/reporting) et l’état d’une visite (`ETATS_VISITE`, #lib/entretien-periodique)',
			cles: () => [
				...Object.values(valeur('src/lib/reporting.ts', 'MOTIFS_EVOLUTION', true)),
				valeur('src/lib/reporting.ts', 'MOTIF_EVOLUTION_PAR_DEFAUT', true),
				...Object.values(valeur('src/lib/entretien-periodique.ts', 'ETATS_VISITE', true)).map(
					(e) => e.libelle,
				),
			],
		},
		{
			fichier: 'lib/components/reporting/VuePrestataires.svelte',
			raison: 'la catégorie d’un prestataire (`typePrestataireLabel`, `TYPES_PRESTATAIRE`)',
			cles: () => valeur('src/lib/prestataires.ts', 'TYPES_PRESTATAIRE', true).map((o) => o.label),
		},
		{
			fichier: 'lib/components/reporting/VueRenouvellementsContrats.svelte',
			raison: 'les mois de la frise (`MOIS_LABELS`, #lib/reporting)',
			cles: () => valeur('src/lib/reporting.ts', 'MOIS_LABELS', true),
		},
		{
			fichier: 'lib/components/reporting/VueSuiviAffaires.svelte',
			raison: 'les modes du Suivi des affaires (`MODES_SUIVI`, #lib/reporting)',
			cles: () => valeur('src/lib/reporting.ts', 'MODES_SUIVI', true).map((m) => m.libelle),
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	'{n} audit': 'même mot dans les deux langues (le nombre de diagnostics d’une année)',
	'{n} audits': 'même mot dans les deux langues (le nombre de diagnostics d’une année)',
	Permanent: 'même mot dans les deux langues (un diagnostic à validité permanente)',
};
