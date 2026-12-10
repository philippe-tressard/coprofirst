/**
 * Les clés calculées de l'administration — « À traiter », utilisateurs, réglages du site,
 * pied de page, descriptifs des pages (#3301) — lues par `check-catalogue.mjs`, qui en
 * décrit la forme. Chaque table reste en français dans sa source (`#lib/roles`,
 * `#lib/comptes`, `#lib/types-acces`, `#lib/piedDePage`, `#lib/pages`) ; le composant la
 * traduit au rendu.
 */

/** Une traduction égale à sa clé, voulue : la raison dit pourquoi. */
export const IDENTIQUES = {
	'+ Admin': 'le rôle d’administrateur : « Admin » est le même mot dans les deux langues',
	'– Admin': 'le rôle d’administrateur : « Admin » est le même mot dans les deux langues',
	Version: 'même mot dans les deux langues',
	Page: 'même mot dans les deux langues',
	Notification: 'même mot dans les deux langues',
	'admin@example.com': 'adresse d’exemple, réservée (RFC 2606) : elle ne se traduit pas',
};

export function declarations({ valeur }) {
	/** Le statut d'un compte, ABRÉGÉ pour un tableau dense (`LIBELLES_STATUT_ABREGE`). */
	const statutsAbreges = () =>
		Object.values(valeur('src/lib/roles.ts', 'ATTRIBUTS_STATUT', true)).map((s) => s.abrege);
	/** Les étiquettes d'un compte et ce que chacune dit dans ses trois états. */
	const etiquettes = () =>
		valeur('src/lib/comptes.ts', 'ETIQUETTES_COMPTE', true)
			.flatMap((e) => [e.libelle, e.ok, e.manque, e.sansObjet])
			.filter(Boolean);
	return [
		{
			fichier: 'routes/(app)/admin/+page.svelte',
			raison:
				'le titre d’un paramétrage illisible (`TITRE_PARAMETRAGE_ILLISIBLE`, #lib/chargement)',
			cles: () => [valeur('src/lib/chargement.ts', 'TITRE_PARAMETRAGE_ILLISIBLE', true)],
		},
		{
			fichier: 'lib/components/FiltresUtilisateurs.svelte',
			raison: 'le filtre par type de compte (`LIBELLES_STATUT_ABREGE`, #lib/roles)',
			cles: statutsAbreges,
		},
		{
			fichier: 'lib/components/FormulaireUtilisateur.svelte',
			raison: 'le statut proposé à la correction d’un compte (`LIBELLES_STATUT_ABREGE`)',
			cles: statutsAbreges,
		},
		{
			fichier: 'lib/components/DemandesProfilATraiter.svelte',
			raison: 'le statut actuel et souhaité d’une demande de profil (`LIBELLES_STATUT_ABREGE`)',
			cles: statutsAbreges,
		},
		{
			fichier: 'lib/components/OngletATraiter.svelte',
			raison:
				'le statut d’un compte en attente (`LIBELLES_STATUT_ABREGE`) et le type d’une ' +
				'commande d’accès (`typeAccesLabel`, `TYPES_ACCES`, #lib/types-acces)',
			cles: () => [
				...statutsAbreges(),
				...valeur('src/lib/types-acces.ts', 'TYPES_ACCES', true).map((x) => x.label),
			],
		},
		{
			fichier: 'lib/components/OngletUtilisateurs.svelte',
			raison:
				'le statut d’un compte (`LIBELLES_STATUT_ABREGE`) et ses étiquettes ' +
				'(`ETIQUETTES_COMPTE`, #lib/comptes)',
			cles: () => [...statutsAbreges(), ...etiquettes()],
		},
		{
			fichier: 'lib/components/ReglagePiedDePage.svelte',
			raison:
				'le nom d’un élément du pied de page et pourquoi il ne se masque pas ' +
				'(`ELEMENTS_PIED`), l’intitulé de sa place (`PLACES_REGLABLES`, #lib/piedDePage)',
			cles: () => [
				...valeur('src/lib/piedDePage.ts', 'ELEMENTS_PIED', true, ['[].lien.cible']).flatMap((e) =>
					[e.libelle, e.verrouille].filter(Boolean),
				),
				...valeur('src/lib/piedDePage.ts', 'PLACES_REGLABLES', true).map((p) => p.titre),
			],
		},
		{
			fichier: 'lib/components/OngletDescriptifPages.svelte',
			raison:
				'le NOM d’une page, qui n’est pas administrable (`PAGES`, #lib/pages) ; ses ' +
				'titre, libellé de menu et descriptifs édités sont des données',
			cles: () =>
				valeur('src/lib/pages.ts', 'PAGES', true)
					.map((p) => p.nom)
					.filter(Boolean),
		},
	];
}
