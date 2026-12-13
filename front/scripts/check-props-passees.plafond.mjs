/**
 * Le plafond de `check-props-passees.mjs` : les props déclarées que le relevé
 * trouve jamais passées, et qu'on n'a pas encore confirmées une à une (#3460).
 *
 * Chaque entrée se résorbe en retirant la prop avec la branche qu'elle garde, ou en
 * la passant là où elle manque — puis en l'effaçant d'ici : le contrôle échoue
 * sur une entrée qui n'est plus candidate. La liste ne fait que décroître ; une
 * prop neuve jamais passée n'y entre pas.
 *
 * ⚠️ `PiedFormulaire` › `libelle`, `libelleAnnuler` : gardées exprès par
 * `check-pied-formulaire.mjs` (partie D, #822 et #3415) pour le jour où un
 * formulaire aura une raison de dire son verbe — un arbitrage à rendre, pas une
 * candidate à retirer en passant. `EvolForm` et `FormulaireTicket` sont découpés
 * par un autre lot de l'audit du 13/12/2026 : leurs entrées attendent sa fin.
 */
export const PLAFOND = {
	'ArchivesParAnnee.svelte': ['titre', 'messageVide'],
	'BadgePerimetre.svelte': ['ton'],
	'CarteActualite.svelte': ['apercu'],
	'ChampMotDePasse.svelte': ['requis'],
	'ChampsCommuns.svelte': [
		'creneauDocuments',
		'epingleInterdit',
		'perimetreMode',
		'descriptionTitre',
		'descriptionHauteur',
		'documentsControle',
	],
	'ContenuBadge.svelte': ['taille'],
	'DestinatairePicker.svelte': ['requis'],
	'EnteteCarte.svelte': ['date'],
	'EntetePage.svelte': ['retour'],
	'EvolForm.svelte': ['defaultPartagerWhatsapp'],
	'FicheLecture.svelte': ['perimetreLibelle'],
	'FichiersUpload.svelte': ['disabled'],
	'FluxVignette.svelte': ['size'],
	'FormulaireAnnonceHall.svelte': ['auteurNom'],
	'FormulaireBail.svelte': ['avecDateEntree'],
	//  Retirée, l'intitulé de la table appelle la gouvernance du cadre (#3510).
	'FormulaireDocument.svelte': ['libelleTitre'],
	'LibelleGroupe.svelte': ['style'],
	'OptionsEvolutionTicket.svelte': ['premiere'],
	'PanneauOptionsPublication.svelte': ['epingleInterdit'],
	'PiedFormulaire.svelte': ['libelle', 'libelleAnnuler'],
	'RubriqueHistorique.svelte': ['titre', 'vide'],
	'Vignette.svelte': ['placeholder', 'count'],
	'reporting/InvitePoint.svelte': ['onAnnule'],
};
