/**
 * **Les clés à contexte** du catalogue anglais (`#lib/i18n/contexte`, #3382) : un même mot
 * français qui porte deux notions, la minoritaire suffixée de son contexte. Chacune dit les
 * fichiers où elle sert et pourquoi ; `lib-contextes.fautesDesContextes` refuse une clé à
 * contexte non déclarée ou employée ailleurs, un fichier déclaré qui emploie la clé nue ou
 * n'emploie plus la sienne, et un contexte traduit comme la clé nue (il ne servirait à rien).
 */
export const CLES_A_CONTEXTE = {
	//  `|singulier` : le nom invariable du français, accordé en anglais par
	//  `$tn('…|singulier', '…', n)` — la clé nue est le pluriel du même appel (#3333).
	'{n} mois|singulier': {
		raison: '« 1 mois » / « 2 mois » : « 1 month » / « 2 months » (#3333)',
		fichiers: ['lib/taches-colonnes.ts'],
	},
	'{note}/5 ({n} avis)|singulier': {
		raison: '« (1 avis) » / « (3 avis) » : « (1 review) » / « (3 reviews) » (#3333)',
		fichiers: ['lib/components/NoteEtoiles.svelte', 'lib/components/NotationsPrestataire.svelte'],
	},
	'{equipement} : {rang}ᵉ dossier résolu en {mois} mois|singulier': {
		raison: '« en 1 mois » / « en 5 mois » : « in 1 month » / « in 5 months » (#3333)',
		fichiers: ['lib/components/SyntheseRecidive.svelte'],
	},
	'Contrats dont la fin ou le préavis tombe en {annee}. La zone hachurée indique la période de préavis ({mois} mois).|singulier':
		{
			raison: 'un préavis d’« 1 mois » / de « 3 mois » : « 1 month » / « 3 months » (#3333)',
			fichiers: ['lib/components/reporting/VueRenouvellementsContrats.svelte'],
		},
	'({n} avis)|singulier': {
		raison: '« (1 avis) » / « (3 avis) » : « (1 review) » / « (3 reviews) » (#3333)',
		fichiers: ['lib/components/reporting/VuePrestataires.svelte'],
	},
	'Moyen|reunion': {
		raison:
			'le moyen d’une réunion du conseil (sur place, visioconférence, téléphone) : ' +
			'« Meeting method », le terme de l’API ; la robustesse d’un mot de passe garde ' +
			'« Medium » (#3333, tranché le 13/12/2026)',
		fichiers: ['lib/components/reporting/FormulairePoint.svelte'],
	},
	'en cours|envoi': {
		raison:
			'un envoi WhatsApp en cours d’exécution : « Running » ; une affaire « En cours », ' +
			'« In progress » ; des constats en cours, « ongoing » (#3333, tranché le 13/12/2026)',
		fichiers: ['lib/components/HistoriqueEnvoisWhatsApp.svelte'],
	},
	'Fournisseur|ia': {
		raison:
			'le fournisseur d’un assistant IA se dit « Provider » ; celui d’un compteur (énergie, ' +
			'eau), « Supplier » (#3333)',
		fichiers: ['lib/components/OngletIA.svelte'],
	},
	'Relancer|syndic': {
		raison:
			'relancer le syndic sur une affaire se dit « Send a reminder » ; relancer une synthèse ' +
			'de l’assistant, « Rerun » (#3333)',
		fichiers: ['lib/components/reporting/TableauAffaires.svelte'],
	},
	'Valider|approbation': {
		raison:
			'valider un point du conseil ou une installation du registre, c’est l’approuver : ' +
			'« Approve » (comme « Valider pour {nom} ») ; valider une saisie, un import ou une ' +
			'synthèse, « Confirm » (#3333)',
		fichiers: [
			'lib/components/reporting/ValidationPoint.svelte',
			'lib/components/FicheRegistreInstallation.svelte',
			'lib/components/OngletInstallations.svelte',
		],
	},
	'Rétablir|installation': {
		raison:
			'rétablir une installation suspendue se dit « Reinstate » ; rétablir une saisie ' +
			'annulée (éditeur), « Redo » (#3333)',
		fichiers: [
			'lib/components/FicheRegistreInstallation.svelte',
			'lib/components/OngletInstallations.svelte',
		],
	},
	'Titre|rubrique': {
		raison:
			'le titre d’une rubrique ou d’une consigne se dit « Heading » ; celui d’une affaire, ' +
			'd’une idée, d’une annonce, d’un avis, d’une publication ou d’un contrat, « Title » ' +
			'(glossaire `titre` / `titre_de_rubrique`, décision du 13/12/2026)',
		fichiers: [
			'lib/components/FormulaireAnnonceHall.svelte',
			'lib/components/ChampsRubriqueConsigne.svelte',
		],
	},
	'Note|fiche': {
		raison:
			'le texte libre d’une fiche de clé ou de matériel se dit « Note » ; les étoiles d’un ' +
			'avis, « Rating » (#4379)',
		fichiers: ['lib/components/materiel/ChampsObjet.svelte'],
	},
};
