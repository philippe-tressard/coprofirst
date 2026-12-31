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
			fichier: 'lib/components/materiel/CarteObjet.svelte',
			raison: 'l’état servi (`ETATS_OBJET`) et le nom de l’objet (`NATURES_OBJET`)',
			cles: () => [
				...valeur(TABLES, 'ETATS_OBJET', true).map((e) => e.label),
				...natures().map((n) => n.objet),
			],
		},
		{
			fichier: 'lib/components/materiel/ChampsObjet.svelte',
			raison: 'le type, à la création, et son exemple (`NATURES_OBJET`)',
			cles: () => natures().flatMap((n) => [n.label, n.exemple]),
		},
		{
			fichier: 'lib/components/materiel/FormulaireConfier.svelte',
			raison: 'à qui l’on confie (`DETENTEURS_OBJET`)',
			cles: () => valeur(TABLES, 'DETENTEURS_OBJET', true).map((d) => d.label),
		},
		{
			fichier: 'lib/components/materiel/OngletMateriel.svelte',
			raison:
				'les bandeaux, les filtres et les étiquettes (`NATURES_OBJET`, `SUIVIS_OBJET`) et le bouton de création déclaré par ' +
				'l’entité (`MATERIEL`, #lib/entites/materiel)',
			cles: () => [
				...natures().flatMap((n) => [n.pluriel, n.etiquettes]),
				...valeur(TABLES, 'SUIVIS_OBJET', true).map((s) => s.label),
				valeur('src/lib/entites/materiel.ts', 'MATERIEL', true).libelleNouveau,
			],
		},
	];
}
