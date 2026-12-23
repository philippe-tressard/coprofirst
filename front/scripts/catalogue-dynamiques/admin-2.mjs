/**
 * Les clés calculées de l'administration : registre des installations, équipements,
 * choix d'icône, assistant IA (#3301) — lues par `check-catalogue.mjs`, qui en décrit
 * la forme. Chaque table reste en français dans sa source (`#lib/registre-installations`,
 * `#lib/entites/equipement`, `#lib/equipements`, `#lib/perimetres`, `PRIX` de
 * `CoutUsageIA`) ; le composant, ou la fonction qui reçoit `t`, la traduit au rendu.
 */

const REGISTRE = 'src/lib/registre-installations.ts';

export function declarations({ lire, valeur }) {
	/** Le bouton et le titre de la création d'un équipement (`EQUIPEMENT`, #lib/entites). */
	const nouvelEquipement = () => [
		valeur('src/lib/entites/equipement.ts', 'EQUIPEMENT', true).libelleNouveau,
	];
	/** Les états du registre (`ETATS_REGISTRE`), d'où `LIBELLE_ETAT_REGISTRE` se déduit. */
	const etats = () => valeur(REGISTRE, 'ETATS_REGISTRE', true).map((e) => e.label);
	/** Les gestes de l'opérateur : leur libellé et ce qu'ils changent (`GESTES_REGISTRE`). */
	const gestes = () =>
		Object.values(valeur(REGISTRE, 'GESTES_REGISTRE', true)).flatMap((g) => [g.libelle, g.effet]);
	/** Les quatre phrases d'un point de conformité (`PointConformite`). */
	const phrases = (p) => [p.conforme, p.aCorriger, p.inconnu, p.explication];
	return [
		{
			fichier: 'lib/components/ApercuEquipement.svelte',
			raison: 'le libellé d’un équipement encore sans nom (`EQUIPEMENT.libelleNouveau`)',
			cles: nouvelEquipement,
		},
		{
			fichier: 'lib/components/OngletEquipements.svelte',
			raison: 'le bouton et le titre de création (`EQUIPEMENT.libelleNouveau`)',
			cles: nouvelEquipement,
		},
		{
			fichier: 'lib/components/CarteRegistreInstallation.svelte',
			raison: 'l’état d’une installation au registre (`LIBELLE_ETAT_REGISTRE`, `ETATS_REGISTRE`)',
			cles: etats,
		},
		{
			fichier: 'lib/components/OngletInstallations.svelte',
			raison:
				'le filtre par état (`ETATS_REGISTRE`) et la question d’un geste de l’opérateur ' +
				'(`GESTES_REGISTRE`, #lib/registre-installations)',
			cles: () => [...etats(), ...gestes()],
		},
		{
			fichier: 'lib/components/FicheRegistreInstallation.svelte',
			raison: 'le bouton d’un geste de l’opérateur et sa bulle (`GESTES_REGISTRE`)',
			cles: gestes,
		},
		{
			fichier: 'lib/components/GrilleIcones.svelte',
			raison:
				'ce qu’évoque une icône proposée : celles d’un équipement (`ICONES_EQUIPEMENT`, ' +
				'#lib/equipements) et d’un périmètre (`ICONES_PERIMETRE`, #lib/perimetres)',
			cles: () =>
				[
					...valeur('src/lib/equipements.ts', 'ICONES_EQUIPEMENT', true),
					...valeur('src/lib/perimetres/libelles.ts', 'ICONES_PERIMETRE', true),
				].map((i) => i.libelle),
		},
		{
			fichier: 'lib/components/CoutUsageIA.svelte',
			raison: 'le libellé et l’aide des trois prix d’un usage IA (`PRIX`, script du module)',
			cles: () =>
				[
					...lire('src/lib/components/CoutUsageIA.svelte').matchAll(
						/^\t\t\t(?:libelle|aide): '([^']+)'/gm,
					),
				].map((m) => m[1]),
		},
		{
			fichier: 'lib/registre-installations.ts',
			raison:
				'une ligne du journal (`LIBELLES_DECISION`, `SUIVI_ALERTE`), la gouttière d’une ' +
				'installation (`CANAUX`, `MARQUES_CANAL`) et les points de conformité du rapport ' +
				'(`POSTURE`, `COPIE_HORS_MACHINE`)',
			cles: () => [
				...Object.values(valeur(REGISTRE, 'LIBELLES_DECISION', false)),
				...Object.values(valeur(REGISTRE, 'SUIVI_ALERTE', false)),
				...valeur(REGISTRE, 'CANAUX', false).map((c) => c.label),
				//  `MARQUES_CANAL` a une clé calculée (`[CANAL_URGENCE]`) que `valeur` refuse :
				//  ses abrégés se lisent sur le texte, `['icône', 'ABRÉGÉ']`.
				...[
					...lire(REGISTRE)
						.split('const MARQUES_CANAL')[1]
						.split('};')[0]
						.matchAll(/\['[\w-]+', '([^']+)'\]/g),
				].map((m) => m[1]),
				...Object.values(valeur(REGISTRE, 'POSTURE', true)).flatMap(phrases),
				...phrases(valeur(REGISTRE, 'COPIE_HORS_MACHINE', true)),
			],
		},
	];
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	Rectangle: 'même mot dans les deux langues (un outil de l’éditeur du plan des lots, #3931)',
	'{batiment}, {niveau}': 'deux valeurs servies, déjà dans la langue de la requête (#3931)',
	'{largeur} × {hauteur} m': 'des mesures en mètres (#3931)',
	Activation: 'même mot dans les deux langues (la section d’un usage IA)',
	Prompt: 'le mot du métier, le même en anglais (la consigne donnée au modèle)',
	'Fibre, internet': 'mêmes mots dans les deux langues (une icône d’équipement)',
	'URG.': 'abrégé de « urgence », le même en anglais (gouttière d’une installation)',
	'CF-000003, Durand, 2.144…':
		'exemple de recherche : un identifiant, un nom, une version — rien à traduire',
	'{libelle} ($ / million)': 'l’unité d’un prix, la même en anglais (« par million de jetons »)',
};
