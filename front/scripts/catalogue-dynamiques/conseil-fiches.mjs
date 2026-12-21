/**
 * Les clés calculées d'Espace CS › Fiches (#3780) — lues par `check-catalogue.mjs`, qui en
 * décrit la forme. Les deux tables restent en français dans leur source (`#lib/liens-lot`,
 * `#lib/types-acces`) ; le composant les traduit au rendu.
 */

export function declarations({ valeur }) {
	return [
		{
			fichier: 'lib/components/fiches/RechercheFiches.svelte',
			raison: 'le filtre « lien au lot » de la recherche (`TYPES_LIEN`, #lib/liens-lot)',
			cles: () => valeur('src/lib/liens-lot.ts', 'TYPES_LIEN', true).map((l) => l.libelle),
		},
		{
			fichier: 'lib/components/fiches/TableAccesFiche.svelte',
			raison: 'l’état d’un accès sur la fiche (`statutAccesLabel`, #lib/types-acces)',
			cles: () => valeur('src/lib/types-acces.ts', 'STATUTS_ACCES', true).map((s) => s.label),
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	Occupant: 'même mot dans les deux langues',
	Participation: 'même mot dans les deux langues',
};
