/**
 * Les clés calculées d'Espace CS › Matériel & clés (#4362) — lues par `check-catalogue.mjs`, qui
 * en décrit la forme. Les tables restent en français dans leur source (`#lib/materiel`,
 * `#lib/entites/materiel`) ; le composant les traduit au rendu.
 */

const TABLES = 'src/lib/materiel.ts';

export function declarations({ valeur }) {
	const natures = () => valeur(TABLES, 'NATURES_OBJET', true);
	return [
		{
			fichier: 'lib/materiel.ts',
			raison: 'le type et son mot de gouttière (`NATURES_OBJET`, `MARQUES_NATURE`)',
			cles: () => [
				...natures().map((n) => n.label),
				...Object.values(valeur(TABLES, 'MARQUES_NATURE')).map((m) => m[1]),
			],
		},
		{
			fichier: 'lib/components/materiel/CarteObjet.svelte',
			raison: 'l’état servi (`ETATS_OBJET`)',
			cles: () => valeur(TABLES, 'ETATS_OBJET', true).map((e) => e.label),
		},
		{
			fichier: 'lib/components/materiel/ChampsObjet.svelte',
			raison: 'le type, à la création (`NATURES_OBJET`)',
			cles: () => natures().map((n) => n.label),
		},
		{
			fichier: 'lib/components/materiel/FormulaireConfier.svelte',
			raison: 'à qui l’on confie (`DETENTEURS_OBJET`)',
			cles: () => valeur(TABLES, 'DETENTEURS_OBJET', true).map((d) => d.label),
		},
		{
			fichier: 'lib/components/materiel/OngletMateriel.svelte',
			raison:
				'les filtres (`NATURES_OBJET`, `SUIVIS_OBJET`) et le bouton de création déclaré par ' +
				'l’entité (`MATERIEL`, #lib/entites/materiel)',
			cles: () => [
				...natures().map((n) => n.pluriel),
				...valeur(TABLES, 'SUIVIS_OBJET', true).map((s) => s.label),
				valeur('src/lib/entites/materiel.ts', 'MATERIEL', true).libelleNouveau,
			],
		},
	];
}
