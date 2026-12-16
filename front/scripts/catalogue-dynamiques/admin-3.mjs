/**
 * Les clés calculées de l'administration — canaux (WhatsApp, courriel), télémétrie,
 * maintenance et tâches planifiées (#3301) — lues par `check-catalogue.mjs`, qui en
 * décrit la forme. Chaque table reste en français dans sa source ; l'écran, ou la
 * fonction qui reçoit `t`, la traduit au rendu.
 */

export function declarations({ lire, valeur }) {
	const taches = 'src/lib/taches.ts';
	const colonnes = 'src/lib/taches-colonnes.ts';
	return [
		{
			fichier: 'lib/taches.ts',
			raison:
				'le nom d’une tâche planifiée (`LIBELLE_TACHE`), le bouton qui la lance ' +
				'(`LIBELLE_ACTION`), le libellé et l’aide d’un statut (`STATUTS_TACHE`)',
			cles: () => [
				...Object.values(valeur(taches, 'LIBELLE_TACHE', true)),
				...Object.values(valeur(taches, 'LIBELLE_ACTION', true)),
				...Object.values(valeur(taches, 'STATUTS_TACHE', true)).flatMap((s) => [s.libelle, s.aide]),
			],
		},
		{
			fichier: 'lib/components/TachesPlanifiees.svelte',
			raison: 'ce que fait une tâche, sous sa ligne dépliée (`AIDE_TACHE`, #lib/taches)',
			cles: () => Object.values(valeur(taches, 'AIDE_TACHE', true)),
		},
		{
			fichier: 'lib/taches-colonnes.ts',
			raison:
				'une clé du « Détail » d’une exécution (`LIBELLES_DETAIL`) et son résultat ' +
				'(`LIBELLES_RESULTAT`)',
			cles: () => [
				...Object.values(valeur(colonnes, 'LIBELLES_DETAIL', false)),
				...Object.values(valeur(colonnes, 'LIBELLES_RESULTAT', false)),
			],
		},
		{
			fichier: 'lib/components/TableExecutionsTache.svelte',
			raison:
				'le titre d’une colonne de l’historique d’une tâche (`COLONNES`, #lib/taches-colonnes) — ' +
				'une table de fonctions, dont les titres se lisent dans la source',
			cles: () => [...lire(colonnes).matchAll(/\btitre:\s*'([^']+)'/g)].map((m) => m[1]),
		},
		{
			fichier: 'lib/components/GestesAboutis.svelte',
			raison: 'le nom d’un geste mesuré (`GESTES_MESURES`, #lib/aboutissement)',
			cles: () => Object.values(valeur('src/lib/aboutissement.ts', 'GESTES_MESURES', true)),
		},
		{
			fichier: 'lib/ecrans-non-visites.ts',
			raison:
				'le nom par défaut d’un écran non visité : le libellé de menu d’une page et celui ' +
				'de ses onglets (`PAGES`, #lib/pages)',
			cles: () =>
				valeur('src/lib/pages.ts', 'PAGES', true).flatMap((p) => [
					p.navLabel,
					...(p.onglets ?? []).map((o) => o.label),
				]),
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	'1234567890@g.us': 'un identifiant de groupe WhatsApp d’exemple : il ne se traduit pas',
	Action: 'même mot dans les deux langues',
	'Group JID': 'le nom technique de l’identifiant d’un groupe WhatsApp, déjà en anglais',
	INBOX: 'le nom technique du répertoire de réception IMAP',
	Purges: 'même mot dans les deux langues',
	'SSL/TLS (port 465)': 'un protocole et son port : rien à traduire',
	'STARTTLS (port 587)': 'un protocole et son port : rien à traduire',
	Template: 'mot déjà anglais dans l’écran français',
	'http://whatsapp-bridge:8090': 'une adresse d’exemple du bridge : elle ne se traduit pas',
	'noreply@example.com': 'adresse d’exemple, réservée (RFC 2606) : elle ne se traduit pas',
	'smtp.example.com': 'nom d’hôte d’exemple, réservé (RFC 2606) : il ne se traduit pas',
	'ssl0.ovh.net': 'le nom d’un serveur IMAP réel, donné en exemple',
	'user@example.com': 'adresse d’exemple, réservée (RFC 2606) : elle ne se traduit pas',
	'{n} page': 'même mot dans les deux langues',
	'{n} pages': 'même mot dans les deux langues',
	'✏️ Code': 'même mot dans les deux langues',
	'🏆 Top pages': 'déjà en anglais dans l’écran français',
};
