/**
 * Les clés calculées de l'Espace CS — parc des badges, courriels des affaires, file des
 * validations (#3301) — lues par `check-catalogue.mjs`, qui en décrit la forme. Chaque
 * table reste en français dans sa source (`#lib/types-acces`, `#lib/courriels-affaires`,
 * `#lib/entites/acces`) ; le composant la traduit au rendu.
 */

export function declarations({ valeur }) {
	/** Le libellé d'un type d'accès (`TYPES_ACCES`, #lib/types-acces). */
	const typesAcces = () =>
		valeur('src/lib/types-acces.ts', 'TYPES_ACCES', true).map((x) => x.label);
	const statutsAcces = () => valeur('src/lib/types-acces.ts', 'STATUTS_ACCES', true);
	/** Les libellés de l'entité déclarée (`ACCES`, #lib/entites/acces). */
	const acces = () => valeur('src/lib/entites/acces.ts', 'ACCES', true);
	return [
		{
			fichier: 'lib/components/BadgesCopropriete.svelte',
			raison:
				'le type d’un accès, en filtre et dans l’export (`TYPES_ACCES`), et le bouton de ' +
				'création déclaré par l’entité (`ACCES`, #lib/entites/acces)',
			cles: () => [...typesAcces(), acces().libelleNouveau],
		},
		{
			fichier: 'lib/components/FormulaireAcces.svelte',
			raison:
				'le titre du formulaire (`ACCES`), les pastilles du type (`TYPES_ACCES`) et de ' +
				'l’état (`STATUT_ACCES_OPTIONS` : pictogramme et libellé de `STATUTS_ACCES`), et du ' +
				'détenteur (`DETENTEURS_ACCES`, #lib/saisie-acces)',
			cles: () => [
				acces().libelleNouveau,
				acces().libelleModifier,
				...typesAcces(),
				...statutsAcces().map((s) => `${s.emoji} ${s.label}`),
				...valeur('src/lib/saisie-acces.ts', 'DETENTEURS_ACCES', true).map((x) => x.label),
			],
		},
		{
			fichier: 'lib/components/TableParcAcces.svelte',
			raison: 'l’état d’un accès du parc (`statutAccesLabel`, #lib/types-acces)',
			cles: () => statutsAcces().map((s) => s.label),
		},
		{
			fichier: 'routes/(app)/espace-cs/+page.svelte',
			raison: 'le type d’accès d’une commande à traiter (`typeAccesLabel`, #lib/types-acces)',
			cles: typesAcces,
		},
		{
			fichier: 'lib/components/OngletCourriels.svelte',
			raison:
				'le verdict de la relève d’un courriel, ou ce qui en a été fait une fois classé ' +
				'(`VERDICTS_RELEVE`, `CLASSES_RELEVE`, #lib/courriels-affaires)',
			cles: () =>
				['VERDICTS_RELEVE', 'CLASSES_RELEVE'].flatMap((nom) =>
					Object.values(valeur('src/lib/courriels-affaires.ts', nom, true)).map((v) => v.libelle),
				),
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	'{n} photo': 'même mot dans les deux langues (#3856)',
	'{n} photos': 'même mot dans les deux langues (#3856)',
	PDF: 'format de fichier, le même en anglais',
	Reporting: 'même mot dans les deux langues (le nom de l’onglet du conseil)',
	'https://...': 'une adresse d’exemple, dans un champ vide',
	'https://chat.whatsapp.com/...': 'une adresse d’exemple, dans un champ vide',
	'TK-123456': 'un numéro d’affaire d’exemple, dans un champ vide',
	'TK-241422': 'un numéro d’affaire d’exemple, dans un champ vide',
	'4521, 417D5927…': 'des codes de badge d’exemple, dans un champ vide',
};
