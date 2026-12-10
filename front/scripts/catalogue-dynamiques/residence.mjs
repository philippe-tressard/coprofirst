/**
 * Les clés calculées du domaine « residence » (#3300) — fiche de la résidence, lots et
 * étages, règlement, charges, documents, annuaire. Lues par `check-catalogue.mjs`, qui en
 * décrit la forme : chaque liste se LIT dans sa source, jamais recopiée.
 */
export function declarations({ valeur }) {
	return [
		{
			fichier: 'lib/components/ChampsIdentiteCopropriete.svelte',
			raison:
				'le nom du mois où commence l’exercice comptable (`NOMS_MOIS`, #lib/date), ' +
				'traduit au rendu de la liste',
			cles: () => valeur('src/lib/date.ts', 'NOMS_MOIS', true),
		},
		{
			fichier: 'lib/components/TableauCharges.svelte',
			raison:
				'la mention sous le tableau des charges (`AVIS_CHARGES`, #lib/charges-lots), ' +
				'écrite une fois',
			cles: () => [valeur('src/lib/charges-lots.ts', 'AVIS_CHARGES', true)],
		},
		{
			fichier: 'lib/reglement.ts',
			raison:
				'les types de documents annoncés sous le dépôt du règlement ' +
				'(`LIBELLE_TYPES.documents`, #lib/fichiers)',
			cles: () => [valeur('src/lib/fichiers.ts', 'LIBELLE_TYPES', true).documents],
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	'{superficie} m²': 'le mètre carré s’écrit de même en anglais britannique',
	Type: 'même mot dans les deux langues',
	Total: 'même mot dans les deux langues',
	Question: 'même mot dans les deux langues',
	Plans: 'même mot dans les deux langues',
};
