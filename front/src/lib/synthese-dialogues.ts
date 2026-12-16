/**
 * **Les boîtes de dialogue de la synthèse d'une affaire** — relancer, recommencer,
 * supprimer, valider — que `SyntheseAffaire` ouvre au geste.
 *
 * 🔴 Pourquoi un fichier à part (#3300) : traduites, ces quatre boîtes portaient
 * `SyntheseAffaire.svelte` à 518 lignes, au-dessus du plafond de 500 lignes
 * (`scripts/poste/scripts-ci-modularite.sh`, `standards/02` §6). Leurs textes sont
 * des données, sans état : elles sortent du composant sans rien lui retirer.
 *
 * La traduction arrive en paramètre (`t`), jamais lue à la portée du module :
 * l'appelant passe `$t` au moment du geste.
 */
import type { Traduire } from '#lib/i18n/index.ts';

export function dialoguesSynthese(t: Traduire) {
	return {
		relancer: {
			titre: t('Relancer la synthèse'),
			message: t(
				"L'assistant propose une nouvelle rédaction, que vous appliquerez ou annulerez. Votre consigne s'ajoute au prompt de l'usage ; appliquée, elle est gardée pour la prochaine relance.",
			),
			libelle: t('Consigne complémentaire'),
			placeholder: t('Plus court, insister sur les relances restées sans réponse…'),
			libelleValider: t('Relancer'),
		},
		recommencer: {
			titre: t('Recommencer la synthèse'),
			message: t(
				"L'assistant propose une nouvelle rédaction, sans consigne complémentaire — appliquée, celle-ci est effacée. Les rédactions précédentes restent dans l'historique.",
			),
			libelleConfirmer: t('Recommencer'),
		},
		supprimer: {
			titre: t('Supprimer la synthèse'),
			message: t(
				"La synthèse et son entrée de l'historique sont retirées, y compris du carnet d'entretien. Vous pourrez en produire une nouvelle.",
			),
			libelleConfirmer: t('Supprimer'),
		},
		valider: {
			titre: t('Valider la synthèse'),
			message: t(
				"Validée, la synthèse est lue par tous ceux qui lisent le dossier, et versée au carnet d'entretien. Le conseil peut encore la corriger ou la supprimer.",
			),
			libelleConfirmer: t('Valider'),
		},
	};
}
