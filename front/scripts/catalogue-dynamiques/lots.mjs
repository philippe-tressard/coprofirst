/**
 * Les clés calculées du domaine « lots » — Mes lots & accès, baux, gestion locative,
 * accès, délégations (#3300) — lues par `check-catalogue.mjs`, qui en décrit la forme.
 * Les tables restent en français dans `#lib` ; l'écran les traduit au rendu.
 */
/** Une traduction égale à sa clé, voulue : la raison dit pourquoi. */
export const IDENTIQUES = {
	'{n} m': 'l’unité de l’échelle du plan des lots (#3930) : le mètre s’écrit pareil',
	Code: 'le code d’un badge ou d’une télécommande : même mot dans les deux langues',
	'Code {code}':
		'le code d’un périmètre ou d’un équipement, en valeur : même mot dans les deux langues',
	Notes: 'même mot dans les deux langues',
	Actions: 'même mot dans les deux langues',
	Info: 'même mot dans les deux langues',
	Auto: 'même mot dans les deux langues (affectation automatique)',
	Vacant: 'même mot dans les deux langues (un lot sans bail)',
	Active: 'même mot dans les deux langues (état d’une délégation)',
};

export function declarations({ valeur }) {
	const libellesTypesAcces = () =>
		valeur('src/lib/types-acces.ts', 'TYPES_ACCES', true).map((x) => x.label);
	const libellesStatutsAcces = () =>
		valeur('src/lib/types-acces.ts', 'STATUTS_ACCES', true).map((x) => x.label);
	const libellesTypesObjet = () =>
		valeur('src/lib/bail.ts', 'TYPES_OBJET_BAIL', true).map((x) => x.label);
	const sections = valeur('src/lib/entites/types.ts', 'SECTIONS_LIBELLE', true);
	const ticket = () => valeur('src/lib/entites/ticket.ts', 'TICKET', true);
	return [
		{
			fichier: 'lib/components/BadgeStatutBail.svelte',
			raison: 'l’état d’un bail (`LIBELLE_STATUT_BAIL` : `ETATS_BAIL`, #lib/bail)',
			cles: () =>
				Object.values(valeur('src/lib/bail.ts', 'ETATS_BAIL', true)).map((e) => e.libelle),
		},
		{
			fichier: 'lib/components/BadgesDuBail.svelte',
			raison: 'l’état d’un badge sous son bail (`statutAccesLabel`, #lib/types-acces)',
			cles: libellesStatutsAcces,
		},
		{
			fichier: 'lib/components/AccesConnexes.svelte',
			raison:
				'le type et le statut d’un accès reçu (`typeAccesLabel`, `statutAccesLabel`, ' +
				'#lib/types-acces)',
			cles: () => [...libellesTypesAcces(), ...libellesStatutsAcces()],
		},
		{
			fichier: 'lib/components/MesAcces.svelte',
			raison: 'le statut d’un accès (`statutAccesLabel`, #lib/types-acces)',
			cles: libellesStatutsAcces,
		},
		{
			fichier: 'lib/components/OngletAcces.svelte',
			raison: 'le statut d’un accès confié (`statutAccesLabel`, #lib/types-acces)',
			cles: libellesStatutsAcces,
		},
		{
			fichier: 'lib/components/ModaleAccesBail.svelte',
			raison: 'le statut d’un accès du bail (`statutAccesLabel`, #lib/types-acces)',
			cles: libellesStatutsAcces,
		},
		{
			fichier: 'lib/components/FormulairesAcces.svelte',
			raison: 'les pastilles du type d’accès demandé ou déclaré (`TYPES_ACCES`)',
			cles: libellesTypesAcces,
		},
		{
			fichier: 'lib/components/ChampsObjetRemis.svelte',
			raison: 'les pastilles du type d’objet remis (`TYPES_OBJET_BAIL`, #lib/bail)',
			cles: libellesTypesObjet,
		},
		{
			fichier: 'lib/components/InventaireBail.svelte',
			raison:
				'le type et l’état d’un objet remis (`TYPES_OBJET_BAIL`, `STATUTS_OBJET_BAIL`, #lib/bail)',
			cles: () => [
				...libellesTypesObjet(),
				...Object.values(valeur('src/lib/bail.ts', 'STATUTS_OBJET_BAIL', true)).map(
					(x) => x.libelle,
				),
			],
		},
		{
			fichier: 'lib/components/FormulaireBail.svelte',
			raison: 'le titre des sections Quand et Au nom de (`SECTIONS_LIBELLE`, #lib/entites/types)',
			cles: () => [sections.quand, sections.au_nom_de],
		},
		{
			fichier: 'lib/components/LotsLocataire.svelte',
			raison: 'le titre des baux terminés du locataire (`TITRE_ARCHIVES`, #lib/archives)',
			cles: () => [valeur('src/lib/archives.ts', 'TITRE_ARCHIVES', true)],
		},
		{
			fichier: 'lib/components/OngletGestionLocative.svelte',
			raison: 'le titre du sous-onglet des archives (`TITRE_ARCHIVES`, #lib/archives)',
			cles: () => [valeur('src/lib/archives.ts', 'TITRE_ARCHIVES', true)],
		},
		{
			fichier: 'lib/components/TransfertsVerses.svelte',
			raison: 'le nom de l’affaire et le titre d’une nouvelle (`TICKET`, #lib/entites/ticket)',
			cles: () => [ticket().libelle, ticket().libelleNouveau],
		},
		{
			fichier: 'routes/(app)/delegations/+page.svelte',
			raison: 'l’état d’une délégation (`STATUTS_DELEGATION`, #lib/delegations)',
			cles: () =>
				Object.values(valeur('src/lib/delegations.ts', 'STATUTS_DELEGATION', true)).map(
					(x) => x.libelle,
				),
		},
		{
			fichier: 'lib/components/ChampsPersonneExterieure.svelte',
			raison:
				'les fonctions proposées à la saisie d’une personne extérieure ' +
				'(`FONCTIONS_SUGGEREES`, #lib/personne-exterieure, #3777)',
			cles: () => valeur('src/lib/personne-exterieure.ts', 'FONCTIONS_SUGGEREES', true),
		},
	];
}
