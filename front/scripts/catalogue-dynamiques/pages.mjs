/**
 * Les textes PAR DÉFAUT des pages — titre, descriptif, onglets et leurs groupes —, lus
 * dans `PAGES` (`#lib/pages`, `#lib/pages-roles`) : `getPageConfig(…, $t)` les traduit
 * après la fusion, et ce qu'une copropriété a réécrit reste dans sa langue (#3300).
 */
export function declarations({ valeur }) {
	const textes = () =>
		valeur('src/lib/pages.ts', 'PAGES', true)
			.flatMap((p) => [
				p.titre,
				p.descriptif,
				...(p.onglets ?? []).flatMap((o) => [o.label, o.descriptif, o.groupe]),
			])
			.filter(Boolean);
	return [
		{
			fichier: 'lib/stores/pageConfig.ts',
			raison: 'le titre, le descriptif et les onglets par défaut d’une page (`PAGES`)',
			cles: textes,
		},
		{
			fichier: 'lib/components/BarreOnglets.svelte',
			raison: 'le libellé, le descriptif et le groupe par défaut d’un onglet (`PAGES`)',
			cles: textes,
		},
	];
}
