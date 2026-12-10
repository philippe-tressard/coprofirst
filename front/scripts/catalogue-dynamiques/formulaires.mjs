/**
 * Les clés calculées du domaine « formulaires » (#3300) : sections communes, diffusion,
 * périmètre, pièces jointes, éditeur riche, partage — lues par `check-catalogue.mjs`,
 * qui en décrit la forme. Chaque liste se LIT dans sa source, jamais recopiée.
 */
/** Les traductions égales à leur clé, voulues. */
export const IDENTIQUES = {
	H2: 'niveau de titre HTML, identifiant technique (barre de l’éditeur riche)',
	H3: 'niveau de titre HTML, identifiant technique (barre de l’éditeur riche)',
	B: 'initiale de « Bold », la même en anglais (barre de l’éditeur riche)',
	I: 'initiale de « Italic », la même en anglais (barre de l’éditeur riche)',
	U: 'initiale de « Underline », la même en anglais (barre de l’éditeur riche)',
	Description: 'même mot dans les deux langues',
	Photos: 'même mot dans les deux langues',
	Documents: 'même mot dans les deux langues',
	'Outlook.com': 'nom d’un service',
	'Outlook — Microsoft 365': 'nom d’un service',
	Mac: 'nom d’un appareil',
	iPad: 'nom d’un appareil',
	iPhone: 'nom d’un appareil',
	JPG: 'nom d’un format de fichier (`FAMILLES_AFFICHAGE`, #lib/fichiers)',
	EXCEL: 'nom d’un format de fichier (`FAMILLES_AFFICHAGE`, #lib/fichiers)',
	WORD: 'nom d’un format de fichier (`FAMILLES_AFFICHAGE`, #lib/fichiers)',
	POWERPOINT: 'nom d’un format de fichier (`FAMILLES_AFFICHAGE`, #lib/fichiers)',
};

export function declarations({ lire, valeur }) {
	return [
		{
			fichier: 'lib/components/ChampFrequence.svelte',
			raison: 'le libellé et l’unité d’une fréquence (`FREQUENCES`, #lib/prestataires)',
			cles: () =>
				valeur('src/lib/prestataires.ts', 'FREQUENCES', true).flatMap((f) =>
					[f.label, f.nombre].filter(Boolean),
				),
		},
		{
			fichier: 'lib/components/CaseConfidentielle.svelte',
			raison:
				'l’aide d’une option de publication (`OPTIONS_PUBLICATION`, #lib/options-publication)',
			cles: () => options(valeur).map((o) => o.aide),
		},
		{
			fichier: 'lib/components/OptionsPublication.svelte',
			raison:
				'le geste et l’aide d’une option de publication (`OPTIONS_PUBLICATION`) ; ' +
				'`actionOption` ne compose plus aucun gabarit',
			cles: () => options(valeur).flatMap((o) => [o.action, o.aide]),
		},
		{
			fichier: 'lib/components/SectionOptionsPublication.svelte',
			raison: 'l’état d’une option cochée, au résumé de la section (`OPTIONS_PUBLICATION`)',
			cles: () => options(valeur).map((o) => o.etat),
		},
		{
			fichier: 'lib/components/SectionFormulaire.svelte',
			raison:
				'le motif d’une section éteinte (`inactivePour`, absence de motif `categorie` ou `api`), ' +
				'déclaré dans l’entité qui l’emploie (`TICKET`, `motifInactif`)',
			cles: () => motifsInactifs(valeur),
		},
		{
			fichier: 'lib/components/FichiersUpload.svelte',
			raison: 'les types acceptés d’un téléversement (`LIBELLE_TYPES`, #lib/fichiers)',
			cles: () =>
				Object.values(valeur('src/lib/fichiers.ts', 'LIBELLE_TYPES', true)).filter(Boolean),
		},
		{
			fichier: 'lib/components/MenuPartage.svelte',
			raison:
				'le nom et la précision d’un agenda (`AGENDAS`, `agendaParDefaut`, #lib/agendas) — ' +
				'les littéraux du fichier, la table et l’appareil',
			cles: () => {
				const source = lire('src/lib/agendas.ts');
				return [
					...[...source.matchAll(/\b(?:libelle|sous):\s*'([^']+)'/g)].map((m) => m[1]),
					...[...source.matchAll(/const sous =[^?]*\? '([^']+)' : '([^']+)'/g)].flatMap((m) => [
						m[1],
						m[2],
					]),
				];
			},
		},
		{
			fichier: 'lib/components/RichEditor.svelte',
			raison: 'le message d’un morceau d’écran non chargé (`MORCEAU_NON_CHARGE`, #lib/chargement)',
			cles: () => Object.values(valeur('src/lib/chargement.ts', 'MORCEAU_NON_CHARGE', true)),
		},
		{
			fichier: 'lib/components/DestinatairePicker.svelte',
			raison:
				'le libellé d’un profil destinataire (`DESTINATAIRES`) et celui de « tous » ' +
				'(`LIBELLE_TOUS`, #lib/destinataires)',
			cles: () => [tous(valeur), ...destinataires(valeur).map((d) => d.libelle)],
		},
		{
			fichier: 'lib/components/SectionDestinataires.svelte',
			raison: 'le badge « tous » de la section (`LIBELLE_TOUS`, #lib/destinataires)',
			cles: () => [tous(valeur)],
		},
		{
			fichier: 'lib/components/PastilleFichier.svelte',
			raison:
				'le type d’un fichier (`typeFichier`, #lib/fichiers) : une famille de ' +
				'`FAMILLES_AFFICHAGE`, ou le repli d’un nom sans extension',
			cles: () => [
				...new Set(Object.values(valeur('src/lib/fichiers.ts', 'FAMILLES_AFFICHAGE', true))),
				...[
					...lire('src/lib/fichiers.ts').matchAll(
						/export function typeFichier[\s\S]*?return '([^']+)'/g,
					),
				].map((m) => m[1]),
			],
		},
		{
			fichier: 'lib/entites/types.ts',
			raison: 'le libellé d’une section du cadre (`SECTIONS_LIBELLE`), traduit au rendu',
			cles: () => Object.values(valeur('src/lib/entites/types.ts', 'SECTIONS_LIBELLE', true)),
		},
	];
}

/** Les motifs que `motifInactif` peut rendre : ceux de `TICKET`, seule entité qui l'appelle
 *  pour un écran (`#lib/formulaire-affaire`). */
function motifsInactifs(valeur) {
	const motifs = new Set();
	for (const s of valeur('src/lib/entites/ticket.ts', 'TICKET', true).sections) {
		for (const m of Object.values(s.inactivePour ?? {})) motifs.add(m);
		for (const d of Object.values(s.absente ?? {}))
			if (d.motif === 'categorie' || d.motif === 'api') motifs.add(d.explication);
	}
	return [...motifs];
}

/** Le libellé de « tous les destinataires » et la table des profils (#lib/destinataires). */
function tous(valeur) {
	return valeur('src/lib/destinataires.ts', 'LIBELLE_TOUS', true);
}
function destinataires(valeur) {
	return valeur('src/lib/destinataires.ts', 'DESTINATAIRES', true);
}

/** Les options de publication, lues dans leur table. */
function options(valeur) {
	return valeur('src/lib/options-publication.ts', 'OPTIONS_PUBLICATION', true);
}
