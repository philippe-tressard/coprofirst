/**
 * Les clés calculées du parcours d'une demande de badge (#4370) — lues par
 * `check-catalogue.mjs`, qui en décrit la forme. Les tables restent en français dans
 * `#lib/demandes-acces` et `#lib/types-acces` ; l'écran les traduit au rendu.
 */

const TABLES = 'src/lib/demandes-acces.ts';

export function declarations({ valeur }) {
	const libelles = (source, nom) => valeur(source, nom, true).map((x) => x.label);
	const types = () => libelles('src/lib/types-acces.ts', 'TYPES_ACCES');
	//  « non précisé » : le repli de `raisonLabel`, pour une demande d'avant les motifs.
	const raisons = () => [...libelles(TABLES, 'RAISONS_DEMANDE'), 'non précisé'];
	const marques = (source, nom) => Object.values(valeur(source, nom)).map((m) => m[1]);
	return [
		{
			fichier: 'lib/demandes-acces.ts',
			raison: 'le titre d’une étape (`TITRES_ETAPES`, `TITRES_SANS_SITE`)',
			cles: () =>
				['TITRES_ETAPES', 'TITRES_SANS_SITE'].flatMap((nom) =>
					Object.values(valeur(TABLES, nom, true)),
				),
		},
		{
			fichier: 'lib/gouttiere.ts',
			raison:
				'le classement d’une carte et son mot abrégé (`classeTraduite`) : une demande de badge ' +
				'(`TYPES_ACCES`, `MARQUES_TYPE`), un objet du conseil (`NATURES_OBJET`, `MARQUES_NATURE`)',
			cles: () => [
				...types(),
				...marques(TABLES, 'MARQUES_TYPE'),
				...libelles('src/lib/materiel.ts', 'NATURES_OBJET'),
				...marques('src/lib/materiel.ts', 'MARQUES_NATURE'),
			],
		},
		{
			fichier: 'lib/components/demandes-acces/BadgesDuDemandeur.svelte',
			raison: 'l’état d’un badge déjà enregistré (`statutAccesLabel`, #lib/types-acces)',
			cles: () => libelles('src/lib/types-acces.ts', 'STATUTS_ACCES'),
		},
		{
			fichier: 'lib/components/demandes-acces/CarteDemande.svelte',
			raison: 'le motif d’une demande (`raisonLabel`, `RAISONS_DEMANDE`)',
			cles: raisons,
		},
		{
			fichier: 'lib/components/demandes-acces/FileDemandesAcces.svelte',
			raison: 'le motif d’une demande (`raisonLabel`, `RAISONS_DEMANDE`)',
			cles: raisons,
		},
		{
			fichier: 'lib/components/demandes-acces/MesDemandesAcces.svelte',
			raison: 'le motif d’une demande (`raisonLabel`, `RAISONS_DEMANDE`)',
			cles: raisons,
		},
		{
			fichier: 'lib/components/demandes-acces/ChampsDemandeAcces.svelte',
			raison: 'le type demandé (`TYPES_ACCES`) et son motif (`RAISONS_DEMANDE`)',
			cles: () => [...types(), ...raisons()],
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	Stock: 'même mot dans les deux langues',
	'{n} code': 'même mot dans les deux langues',
	'{n} codes': 'même mot dans les deux langues',
};
