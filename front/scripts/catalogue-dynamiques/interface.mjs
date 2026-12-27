/**
 * Les clés calculées des composants transverses et des modules communs (#3300) — lues par
 * `check-catalogue.mjs`, qui en décrit la forme. Chaque table est LUE dans sa source,
 * jamais recopiée.
 */
import { readdirSync } from 'node:fs';
import { join } from 'node:path';

export function declarations({ lire, valeur, SOURCE }) {
	const titreArchives = () => [valeur('src/lib/archives.ts', 'TITRE_ARCHIVES', true)];
	return [
		{
			fichier: 'lib/components/ExtraitRecherche.svelte',
			raison:
				'la fin de « Trouvé dans … » et la source datée d’un extrait (`TROUVE_DANS`, ' +
				'`SOURCE_DATEE`, #lib/recherche-affaires)',
			cles: () => [
				...Object.values(valeur('src/lib/recherche-affaires.ts', 'TROUVE_DANS', true)),
				...Object.values(valeur('src/lib/recherche-affaires.ts', 'SOURCE_DATEE', true)),
			],
		},
		{
			fichier: 'lib/components/PhraseModeSaisie.svelte',
			raison: 'le nom du mode de saisie d’une affaire (`LIBELLE_MODE`, #lib/saisie-affaire)',
			cles: () => Object.values(valeur('src/lib/saisie-affaire.ts', 'LIBELLE_MODE', true)),
		},
		{
			fichier: 'lib/components/ListeEtArchives.svelte',
			raison: 'le titre de la section des Archives (`TITRE_ARCHIVES`, #lib/archives)',
			cles: titreArchives,
		},
		{
			fichier: 'lib/components/ArchivesParAnnee.svelte',
			raison: 'le titre par défaut de la section des Archives (`TITRE_ARCHIVES`, #lib/archives)',
			cles: titreArchives,
		},
		{
			fichier: 'lib/components/CarteModifiable.svelte',
			raison: 'le titre de correction d’un objet (`libelleModifier` de #lib/entites)',
			cles: () =>
				readdirSync(join(SOURCE, 'lib', 'entites'))
					.filter((n) => n.endsWith('.ts'))
					.flatMap((n) => [
						...lire(`src/lib/entites/${n}`).matchAll(/libelleModifier:\s*(['"])(.+?)\1/g),
					])
					.map((m) => m[2]),
		},
		{
			fichier: 'lib/components/RaccourcisRapides.svelte',
			raison: 'le libellé d’un raccourci de l’accueil (`RACCOURCIS`, #lib/raccourcis)',
			cles: () =>
				[...lire('src/lib/raccourcis.ts').matchAll(/^\t\tlibelle: '([^']+)'/gm)].map((m) => m[1]),
		},
		{
			fichier: 'lib/components/CarteErreur.svelte',
			raison:
				'le message d’une adresse sans onglet (`resoudreOnglet`, #lib/deepLink), que la page ' +
				'd’erreur rend par `page.error.message`',
			cles: () =>
				[...lire('src/lib/deepLink.ts').matchAll(/throw error\(\d+, '([^']+)'\)/g)].map(
					(m) => m[1],
				),
		},
		{
			fichier: 'lib/components/ChargementDiffere.svelte',
			raison: 'le message d’un morceau d’écran non chargé (`MORCEAU_NON_CHARGE`, #lib/chargement)',
			cles: () => Object.values(valeur('src/lib/chargement.ts', 'MORCEAU_NON_CHARGE', true)),
		},
		{
			fichier: 'lib/roles.ts',
			raison:
				'le libellé d’un rôle ou d’un statut, entier ou abrégé (`ATTRIBUTS_ROLE`, `ATTRIBUTS_STATUT`, ' +
				'`LIBELLES_HERITES`), traduit par le `t` que chaque appelant passe',
			cles: () => [
				...Object.values(valeur('src/lib/roles.ts', 'ATTRIBUTS_ROLE', true)).map((a) => a.libelle),
				...Object.values(valeur('src/lib/roles.ts', 'ATTRIBUTS_STATUT', true)).flatMap((a) => [
					a.libelle,
					a.abrege,
				]),
				...Object.values(valeur('src/lib/roles.ts', 'LIBELLES_HERITES', true)),
			],
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	NEW: 'le badge de nouveauté est déjà écrit en anglais',
	Messages: 'même mot dans les deux langues',
	Message: 'même mot dans les deux langues',
	Admin: 'même mot dans les deux langues',
	Imports: 'même mot dans les deux langues',
	'📥 Imports': 'même mot dans les deux langues',
	Services: 'même mot dans les deux langues',
	'🔌 Services': 'même mot dans les deux langues',
	WhatsApp: 'nom de service',
	Installation: 'même mot dans les deux langues',
	Installations: 'même mot dans les deux langues',
	Maintenance: 'même mot dans les deux langues',
	'🗃️ Kanban': 'nom de méthode, le même en anglais',
	'📁 Archives': 'même mot dans les deux langues',
	'📊 Reporting': 'même mot dans les deux langues',
};
