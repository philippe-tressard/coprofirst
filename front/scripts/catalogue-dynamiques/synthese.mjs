/**
 * Les clés calculées du domaine « synthese » (#3300) — synthèse d'affaire, carnet
 * d'entretien, diagnostics, fil d'activité et fil d'évolutions. Lues par
 * `check-catalogue.mjs`, qui en décrit la forme : chaque liste se LIT dans sa source,
 * jamais recopiée.
 */
export function declarations({ lire, valeur }) {
	/** Les libellés du workflow d'une affaire (`STATUT_TICKET_LABELS`, #lib/tickets), lus
	 *  dans les trois tables dont il se compose. */
	const statuts = () => [
		...valeur('src/lib/tickets.ts', 'STATUTS_TICKET', true).map((s) => s.label),
		...Object.values(valeur('src/lib/tickets.ts', 'STATUTS_TICKET_HISTORIQUES', true)).map(
			(s) => s.label,
		),
		...Object.values(valeur('src/lib/tickets.ts', 'STATUTS_TICKET_SANS_CYCLE', true)).map(
			(s) => s.label,
		),
	];
	/** Le libellé d'une étape de la synthèse (`libelleEtape`, #lib/synthese) : le workflow,
	 *  et l'étape propre à la synthèse, écrite dans `libelleEtape`. */
	const etapes = () => [
		...statuts(),
		...[...lire('src/lib/synthese.ts').matchAll(/CLOSE_AVANT_REOUVERTURE\) return '([^']+)'/g)].map(
			(m) => m[1],
		),
	];
	const natures = () => valeur('src/lib/tickets-categories.ts', 'NATURES', true);
	return [
		{
			fichier: 'lib/flux.ts',
			raison:
				'le libellé d’une rubrique du fil (`NATURES_DU_FIL`) et la nature d’une affaire ' +
				'(`NATURES`, #lib/tickets-categories), en infobulle de la gouttière, et leur abrégé',
			cles: () => [
				...Object.values(valeur('src/lib/flux.ts', 'NATURES_DU_FIL', true)).flatMap((n) => [
					n.libelle,
					n.abrege,
				]),
				...natures().flatMap((n) => [n.libelle, n.abrege]),
			],
		},
		{
			fichier: 'lib/components/CarnetEntretien.svelte',
			raison:
				'la nature « Affaire » de la gouttière et son abrégé (`NATURES`, #lib/tickets-categories)',
			cles: () =>
				natures()
					.filter((n) => n.val === 'activite')
					.flatMap((n) => [n.libelle, n.abrege]),
		},
		{
			fichier: 'lib/components/ConstatsLots.svelte',
			raison: 'la gravité d’un constat (`GRAVITES_CONSTAT`, #lib/constats)',
			cles: () =>
				Object.values(valeur('src/lib/constats.ts', 'GRAVITES_CONSTAT', true)).map(
					(g) => g.libelle,
				),
		},
		{
			fichier: 'lib/components/SyntheseTuiles.svelte',
			raison: 'l’étape la plus longue d’une affaire (`libelleEtape`, #lib/synthese)',
			cles: etapes,
		},
		{
			fichier: 'lib/components/SyntheseFrise.svelte',
			raison: 'l’étape d’un segment de la frise (`libelleEtape`, #lib/synthese)',
			cles: etapes,
		},
		{
			fichier: 'lib/components/SyntheseChronologie.svelte',
			raison: 'l’étape d’un jalon de la chronologie (`libelleEtape`, #lib/synthese)',
			cles: etapes,
		},
		{
			fichier: 'lib/components/SyntheseMoyenne.svelte',
			raison: 'la catégorie de la moyenne (`nomCategorie` : `CATEGORIES_TICKET`)',
			cles: () =>
				valeur('src/lib/tickets-categories.ts', 'CATEGORIES_TICKET', true).map((c) => c.label),
		},
		{
			fichier: 'lib/components/ChangementsEvolution.svelte',
			raison: 'l’état avant et après d’une entrée du fil (`statutLabels` : `STATUT_TICKET_LABELS`)',
			cles: statuts,
		},
		{
			fichier: 'lib/components/EvolForm.svelte',
			raison:
				'l’état courant (`statutLabels` : `STATUT_TICKET_LABELS`) et le titre par défaut du ' +
				'formulaire (`SUITE`, #lib/gestes) ; un titre déjà traduit par l’hôte passe tel quel',
			cles: () => {
				const suite = valeur('src/lib/gestes.ts', 'SUITE', true);
				return [...statuts(), suite.libelle, suite.libelleModifier];
			},
		},
	];
}

/** Une traduction égale à sa clé, voulue (`check-catalogue.mjs`). */
export const IDENTIQUES = {
	Document: 'même mot dans les deux langues (la rubrique du fil)',
	Plan: 'même mot dans les deux langues (un plan de la résidence)',
	Information: 'même mot dans les deux langues (la gravité la plus faible d’un constat)',
	Bug: 'même mot dans les deux langues (une catégorie d’affaire)',
	'DOC.': 'même abrégé dans les deux langues (la rubrique Document du fil)',
	BUG: 'même abrégé dans les deux langues (la gouttière d’un bug au fil, #3848)',
	'CAL.': 'même abrégé dans les deux langues (la nature Calendrier, « Calendar »)',
};
