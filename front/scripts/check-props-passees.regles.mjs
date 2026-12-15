/**
 * Le plafond de `check-props-passees.mjs` : les props déclarées que le relevé
 * trouve jamais passées, et qu'on n'a pas encore confirmées une à une (#3460).
 *
 * Chaque entrée se résorbe en retirant la prop avec la branche qu'elle garde, ou en
 * la passant là où elle manque — puis en l'effaçant d'ici : le contrôle échoue
 * sur une entrée qui n'est plus candidate. La liste ne fait que décroître ; une
 * prop neuve jamais passée n'y entre pas.
 *
 * #3510 (14/12/2026) en a soldé vingt-deux, dont un faux positif du relevé (l'apostrophe
 * d'un commentaire, `InvitePoint`). Les dix qui restent attendent chacune
 * une décision que le retrait ne peut pas prendre en passant ; le motif est noté
 * au-dessus de l'entrée.
 */
export const PLAFOND = {
	//  Retirer `perimetreMode` et `documentsControle` rend candidates les props de
	//  `SectionPerimetre` (`mode`) et de `SectionsPiecesJointes` qu'elles relaient
	//  (`creneauDocuments` va avec la seconde) : deux sections de base à reprendre.
	'ChampsCommuns.svelte': ['creneauDocuments', 'perimetreMode', 'documentsControle'],
	//  `e2e/gouttiere-nature.spec.ts` compte `.ec-date` pour prouver que la date ne
	//  revient pas en bas de carte : sans la branche, l'assertion ne prouverait plus rien.
	'EnteteCarte.svelte': ['date'],
	//  Retirer le bouton retire « ← Retour » du catalogue anglais, que l'app reprend
	//  (`tables-clients.json`, ios#540) : un contrat des apps, pas un retrait en passant.
	//  `lint:entetes` la tient aussi pour le contrat d'`EntetePage`.
	'EntetePage.svelte': ['retour'],
	//  La section Périmètre de l'affichage ne rend rien : le lieu est le badge 🔹 de
	//  l'en-tête (`PastillesAffaire`, dans `CarteTicket`). La déclarer absente ou passer
	//  le libellé servi est un choix du cadre R4.
	'FicheLecture.svelte': ['perimetreLibelle'],
	//  La retirer écrit l'intitulé de la table : `lint:pliage-transmis` exige alors la
	//  gouvernance de la section par la déclaration (en-tête de la prop).
	'FormulaireDocument.svelte': ['libelleTitre'],
	//  Gardées exprès par `check-pied-formulaire.mjs` (partie D, #822 et #3415) pour le
	//  jour où un formulaire aura une raison de dire son verbe : un arbitrage à rendre.
	'PiedFormulaire.svelte': ['libelle', 'libelleAnnuler'],
	//  Va avec `TITRE_HISTORIQUE` (`#lib/archives`, dette de `lint:exports-morts`) : le
	//  fil n'a plus de titre propre depuis #2017 (rubrique « La suite »), mais #516
	//  garde les deux titres côte à côte. Un seul arbitrage pour les deux.
	'RubriqueHistorique.svelte': ['titre'],
};
