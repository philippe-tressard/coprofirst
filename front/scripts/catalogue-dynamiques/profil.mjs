/**
 * Les clés calculées du Profil, de ses réglages et des notifications (#3300) — lues par
 * `check-catalogue.mjs`, qui en décrit la forme. Chaque table reste en français dans sa
 * source ; le composant la traduit au rendu.
 */

export function declarations({ lire, valeur }) {
	return [
		{
			fichier: 'routes/(app)/profil/+page.svelte',
			raison:
				'le libellé d’un profil d’utilisateur (`ATTRIBUTS_STATUT`, #lib/roles) et l’état ' +
				'd’une demande de modification (#lib/demandes)',
			cles: () => [
				...Object.values(valeur('src/lib/roles.ts', 'ATTRIBUTS_STATUT', true)).map(
					(s) => s.libelle,
				),
				...[...lire('src/lib/demandes.ts').matchAll(/libelle:\s*'([^']+)'/g)].map((m) => m[1]),
			],
		},
		{
			fichier: 'lib/comptes.ts',
			raison: 'l’annonce d’un accueil envoyé à la validation d’un compte (`ANNONCE_ACCUEIL`)',
			cles: () => [valeur('src/lib/comptes.ts', 'ANNONCE_ACCUEIL', true)],
		},
		{
			fichier: 'lib/components/ChoixTheme.svelte',
			raison: 'le libellé et le détail des trois thèmes (`OPTIONS_THEME`, #lib/theme)',
			cles: () =>
				valeur('src/lib/theme.ts', 'OPTIONS_THEME', true).flatMap((o) => [o.label, o.desc]),
		},
		{
			fichier: 'lib/components/ChoixDecorFete.svelte',
			raison: 'le nom d’une fête (`FETES`, #lib/fetes)',
			cles: () => Object.values(valeur('src/lib/fetes.ts', 'FETES', true)).map((f) => f.libelle),
		},
		{
			fichier: 'lib/components/PreferencesAffichageNotifs.svelte',
			raison: 'le titre des deux canaux de notification (`CANAUX_NOTIFS`, #lib/preferences)',
			cles: () => valeur('src/lib/preferences.ts', 'CANAUX_NOTIFS', true).map((c) => c.titre),
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	Urgent: 'même mot dans les deux langues',
	Port: 'le port d’un serveur : même mot dans les deux langues',
	alias: 'une adresse alias : même mot dans les deux langues',
	Halloween: 'nom de la fête, le même en anglais',
};
