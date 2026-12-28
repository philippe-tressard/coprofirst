// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 *  Les EXCEPTIONS de `check-formulaire-creation.mjs` — chacune avec sa raison.
 *
 *  Séparées du script le 17/12/2026 (#3452) : son épreuve l'avait porté à 487
 *  lignes, au-dessus du seuil de saturation (480). La détection (lui) et ce
 *  qu'elle tolère (ici) ne grossissent pas au même rythme — le motif de
 *  `check-libelles-soumission.regles.mjs` et `check-styles-nus.regles.mjs`.
 */
/**
 * Emplois légitimes hors du composant, avec leur raison.
 *
 * Une tolérance sans raison devient un dépotoir : chacune est nommée, et le
 * contrôle échoue si l'une cesse de servir.
 */
export const EXCEPTIONS = {
	//  ✅ VIDE, et c'est l'aboutissement de #672 — clos le 01/09/2026.
	//
	//  Le 31/08, l'élargissement de ce contrôle aux champs nus (`.field`, pas
	//  `<form>`) avait trouvé QUATRE écrans portant sept modales de création : le
	//  paradigme que #367 a supprimé après trois signalements de l'utilisateur.
	//  Ils y avaient échappé parce que le contrôle ne cherchait qu'un `<form>`,
	//  qu'aucun de ces formulaires ne porte.
	//
	//  `delegations`, `residence` et `OngletPerimetres` sont sortis le jour même.
	//  `mon-lot` a demandé un lot à lui : « Nouveau bail » vivait dans un fichier
	//  de 2 229 lignes, et le contrôle de modularité refusait d'y ajouter une
	//  ligne. Le corps est dans `FormulaireBail.svelte`, et la page est passée
	//  sous les 1 700.
	//
	//  ⚠️ Ne rien remettre ici sans un ticket et une date. Une exception sans
	//  échéance fait croire que la règle a des trous qu'elle n'a pas — et ce
	//  contrôle échoue si l'une d'elles cesse de servir, précisément pour que
	//  personne n'ait à y penser.
	//
	//  ── 12/09/2026, TRANCHÉE le 14/09 — ce n'est plus une attente (#931) ────
	//  🔴 `Saisie.svelte` n'est NI une création NI une édition : c'est une
	//  question posée avant un geste, la jumelle de `Confirmation.svelte` — qui
	//  passe ce contrôle pour la seule raison qu'elle n'a pas de champ.
	//
	//  Le ticket cherchait une TROISIÈME forme à arbitrer. Il n'y en a pas :
	//  `ux-patterns` §14 bis énonce depuis le 06/09 que la fenêtre reste légitime
	//  pour « ce qui n'est pas un formulaire d'entité », et sa liste nomme
	//  désormais la saisie qui accompagne un geste. Les deux règles qui
	//  interdisent la fenêtre parlent l'une et l'autre d'un OBJET — créé (#367)
	//  ou corrigé (§14 ter) ; aucune ne recouvre ce cas.
	//
	//  ⚠️ L'entrée RESTE, et ce n'est pas un oubli : ce contrôle lit une FORME
	//  (un champ dans une modale), pas une intention. Il ne peut pas distinguer
	//  « question posée avant un geste » d'un « formulaire d'entité », et lui
	//  apprendre à le faire reviendrait à lui confier l'arbitrage. La déclaration
	//  est donc l'endroit juste — elle nomme la décision au lieu de la cacher.
	'lib/components/Saisie.svelte':
		'saisie qui accompagne un geste, comme Confirmation — forme déclarée par ux-patterns §14 bis (#931, tranché le 14/09/2026)',
	//  ── 23/10/2026 (#2173) ───────────────────────────────────────────────────
	//  Fusionner les affaires liées DEPUIS la correction d'une affaire : la boîte
	//  du Suivi (`FusionAffaires`, un `<form>`) ne peut pas s'ouvrir dans la
	//  section, qui vit dans le `<form>` de la correction — deux formulaires
	//  imbriqués sont invalides. Ni création ni correction d'un objet : un geste
	//  (fusionner) et sa saisie, comme `Saisie`.
	'lib/components/ModaleFusionAffaires.svelte':
		'fusion depuis la correction : la boîte du Suivi, hors du <form> de la correction qui la contiendrait — saisie qui accompagne un geste, ux-patterns §14 bis (#2173)',
	//  ── 27/12/2026 (#4231) ───────────────────────────────────────────────────
	//  Donner ou retirer un rôle est une confirmation ; un rôle d'administration y
	//  demande en plus le mot de passe de qui agit. Le même cas que `Saisie`.
	'lib/components/QuestionRole.svelte':
		'confirmation d’un rôle et mot de passe de qui agit — saisie qui accompagne un geste, comme Saisie (ux-patterns §14 bis, #4231)',
};
