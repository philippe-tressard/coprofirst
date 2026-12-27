/**
 * Les clés calculées de l'habillage et des écrans sans session (#3299) — lues par
 * `check-catalogue.mjs`, qui en décrit la forme.
 */
export function declarations({ lire, valeur }) {
	return [
		{
			fichier: 'lib/components/Nav.svelte',
			raison:
				'le libellé de menu par défaut d’une page (`navLabel` de `#lib/pages` et `#lib/pages-roles`) ; ' +
				'celui qu’une copropriété a réécrit reste dans sa langue',
			cles: () =>
				//  Les deux fichiers de `PAGES` (#3300) : lire `pages.ts` seul laissait
				//  « Délégations » (`pages-roles.ts`) en français au menu.
				['src/lib/pages.ts', 'src/lib/pages-roles.ts'].flatMap((f) =>
					[...lire(f).matchAll(/navLabel:\s*'([^']+)'/g)].map((m) => m[1]),
				),
		},
		{
			fichier: 'lib/components/PiedDePage.svelte',
			raison:
				'le libellé et l’infobulle des liens du pied de page (`ELEMENTS_PIED`, #lib/piedDePage)',
			cles: () =>
				valeur('src/lib/piedDePage.ts', 'ELEMENTS_PIED', true, ['[].lien.cible'])
					.filter((e) => e.lien)
					.flatMap((e) => [e.libelle, e.lien.infobulle].filter(Boolean)),
		},
		{
			fichier: 'lib/components/BandeauInstallation.svelte',
			raison:
				'le texte du bandeau « installation suspendue », écrit une fois (#lib/bandeaux-installation)',
			cles: () =>
				Object.values(valeur('src/lib/bandeaux-installation.ts', 'BANDEAU_SUSPENDUE', true)),
		},
		{
			fichier: 'lib/components/CarteErreur.svelte',
			raison:
				'le titre et la phrase d’une page d’erreur (#lib/erreur-page) ; un message propre ' +
				'à la route reste dans sa langue',
			cles: () =>
				[
					...Object.values(valeur('src/lib/erreur-page.ts', 'PAR_STATUT', false)),
					valeur('src/lib/erreur-page.ts', 'SERVEUR', false),
					valeur('src/lib/erreur-page.ts', 'DEMANDE', false),
				].flatMap((e) => [e.titre, e.phrase]),
		},
		{
			fichier: 'routes/auth/inscription/+page.svelte',
			raison: 'le libellé des profils offerts à l’inscription (`STATUTS_INSCRIPTION`, #lib/roles)',
			cles: () => {
				const attributs = valeur('src/lib/roles.ts', 'ATTRIBUTS_STATUT', true);
				return valeur('src/lib/roles.ts', 'STATUTS_INSCRIPTION', true).map(
					(s) => attributs[s].libelle,
				);
			},
		},
	];
}
