/**
 * Les clés calculées du domaine « admin » — imports (lots, accès, état descriptif), lots et
 * audit des lots, périmètres, fiche de la copropriété, conservation des affaires (#3301) —
 * lues par `check-catalogue.mjs`, qui en décrit la forme. Les tables restent en français
 * dans leur source ; l'écran les traduit au rendu.
 */

/** Les `libelle: '…'` d'un texte — une table écrite en littéraux. PURE. */
const libelles = (texte) => [...texte.matchAll(/libelle:\s*'([^']+)'/g)].map((m) => m[1]);

/** Le texte d'un appel `parAttribut({ … })` — la table des statuts d'un import. PURE. */
function tableDesStatuts(texte) {
	const debut = texte.indexOf('parAttribut({');
	if (debut < 0) throw new Error('table des statuts introuvable (`parAttribut({`)');
	return texte.slice(debut, texte.indexOf('});', debut));
}

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	Vigik: 'nom de marque du badge d’immeuble : le même en anglais',
	Source: 'la source d’un import : même mot dans les deux langues',
	'{n} association': 'le lien d’un compte à un lot : même mot dans les deux langues',
	'{n} associations': 'le lien d’un compte à un lot : même mot dans les deux langues',
	Direct: 'un lot desservi sans circulation : même mot dans les deux langues',
	Archive: 'même mot dans les deux langues',
	Relation: 'même mot dans les deux langues',
	'Administration › Services': 'le nom des deux onglets, déjà traduits ainsi',
};

export function declarations({ lire, valeur }) {
	const importsAcces = () => lire('src/lib/imports-acces.ts');
	const statutsAcces = () => libelles(tableDesStatuts(importsAcces()));
	const statutsLots = () =>
		libelles(tableDesStatuts(lire('src/lib/components/OngletImportLots.svelte')));
	const liens = () => valeur('src/lib/liens-lot.ts', 'TYPES_LIEN', true);
	return [
		{
			fichier: 'lib/components/BarreImport.svelte',
			raison:
				'le statut d’une ligne d’import, passé par l’écran (`STATUT_LABEL`, #lib/imports-acces ; ' +
				'la table des statuts d’`OngletImportLots`)',
			cles: () => [...statutsAcces(), ...statutsLots()],
		},
		{
			fichier: 'lib/components/OngletImportAcces.svelte',
			raison:
				'le modèle d’un import d’accès — titre, objet, colonnes, cases, décorations — et ' +
				'le statut d’une ligne (`IMPORT_TELECOMMANDES`, `IMPORT_VIGIK`, `STATUT_LABEL`, ' +
				'#lib/imports-acces)',
			cles: () => {
				const texte = importsAcces();
				return [
					...[
						...texte.matchAll(/(?:titre|objet|colonnesAttendues|entete|libelle):\s*'([^']+)'/g),
					].map((m) => m[1]),
					...statutsAcces(),
				];
			},
		},
		{
			fichier: 'lib/components/CorrectionImportAcces.svelte',
			raison:
				'le modèle d’un import d’accès — en-tête de la colonne clé et cases ' +
				'(`IMPORT_TELECOMMANDES`, `IMPORT_VIGIK`, #lib/imports-acces)',
			cles: () => [...importsAcces().matchAll(/(?:entete|libelle):\s*'([^']+)'/g)].map((m) => m[1]),
		},

		{
			fichier: 'lib/components/OngletImportLots.svelte',
			raison:
				'le statut d’une ligne d’import (table locale `parAttribut`) et le lien d’un occupant ' +
				'(`typeLienAbrege`, #lib/liens-lot)',
			cles: () => [...statutsLots(), ...liens().map((l) => l.abrege)],
		},
		{
			fichier: 'lib/components/OccupantsImportLot.svelte',
			raison: 'le lien d’un occupant à son lot (`typeLienAbrege`, #lib/liens-lot)',
			cles: () => liens().map((l) => l.abrege),
		},
		{
			fichier: 'lib/components/OngletAuditLots.svelte',
			raison: 'le lien d’un compte à un lot (`typeLienAbrege`, #lib/liens-lot)',
			cles: () => liens().map((l) => l.abrege),
		},
		{
			fichier: 'lib/components/CorrectionImportLot.svelte',
			raison: 'le choix du lien d’un occupant (`TYPES_LIEN`, #lib/liens-lot)',
			cles: () => liens().map((l) => l.libelle),
		},
		{
			fichier: 'lib/components/ChampsPerimetre.svelte',
			raison: 'les types d’accès fixes d’un périmètre (`TYPES_ACCES`, #lib/types-acces)',
			cles: () => valeur('src/lib/types-acces.ts', 'TYPES_ACCES', true).map((x) => x.label),
		},
		{
			fichier: 'lib/components/OngletCopropriete.svelte',
			raison:
				'ce qu’on dit d’un réglage tenu par l’exploitant (`REGLE_PAR_L_EXPLOITANT`, #lib/portee)',
			cles: () => [valeur('src/lib/portee.ts', 'REGLE_PAR_L_EXPLOITANT', true)],
		},
		{
			fichier: 'lib/components/CarteConservationAffaires.svelte',
			raison: 'le nom de la tâche de conservation (`LIBELLE_TACHE`, #lib/taches)',
			cles: () => [valeur('src/lib/taches.ts', 'LIBELLE_TACHE', true).conservation_affaires],
		},
	];
}
