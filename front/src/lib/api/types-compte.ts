//  Le compte, tel que `GET /auth/me` le sert (`UserRead`).
//
//  Sorti de `types.ts` le 21/12/2026 : les deux champs de la passkey de l'administrateur
//  (#3775, lot 1b) le faisaient passer son plafond de 500 lignes — la même raison et la
//  même forme que `types-fil.ts`. `types.ts` le ré-exporte : les écrans qui le lisent là
//  n'ont rien à changer.
import type { AccesMenu } from '#lib/acces-menu.ts';

export interface User {
	id: number;
	nom: string;
	prenom: string;
	/** « Prénom NOM » rendu par le serveur (`utils/noms`, #2633) — l'écran le lit. */
	nom_affiche: string;
	/** Modère-t-il — CS ou admin ? Servi par `auth/deps.est_moderateur` (#2633), lu par `estModerateur`. */
	est_moderateur: boolean;
	/** Les publics du menu de ce compte — servis par `utils/acces_menu` (#2969), lus par `pageAuMenu`. */
	acces_menu: AccesMenu[];
	email: string;
	telephone?: string | null;
	societe?: string | null;
	fonction?: string | null;
	statut: string;
	role: string;
	roles: string[]; // multi-rôles cumulables
	actif: boolean;
	/** Mot de passe TEMPORAIRE (#3019) : l'écran mène au changement, l'API refuse le reste. */
	mot_de_passe_a_changer?: boolean;
	/**  La passkey de l'administrateur inscrit après le lot 1b (#3775) : exigée à chaque
	 *  connexion ; à enregistrer avant tout autre geste (`#lib/passkey-obligatoire`). */
	passkey_exigee?: boolean;
	passkey_a_enregistrer?: boolean;
	/** Compte créé par Google ou Apple, sans mot de passe (#3775) : servi à son titulaire. */
	sans_mot_de_passe?: boolean;
	/** Son mot de passe a été réinitialisé : ses passkeys et ses comptes liés restent à garder ou
	 *  retirer (`#lib/moyens-d-entree`). Servi à son titulaire. */
	moyens_a_revoir?: boolean;
	opt_out_telemetrie?: boolean;
	/** La question de la mesure d'audience attend sa réponse (#4226) : servi au titulaire. */
	telemetrie_a_demander?: boolean;
	/** Sa fenêtre s'affiche à cette ouverture du site (#4255) : ni à la première connexion, ni une fois fermée. */
	telemetrie_question_a_poser?: boolean;
	telemetrie_question_reposee?: boolean;
	telemetrie_muette?: boolean;
	// Modération de la Communauté, que `UserRead` renvoie : déclarés pour que TypeScript
	// vérifie le nom du champ — une faute de frappe rouvrait l'accès à un membre banni.
	communaute_interdit?: boolean;
	communaute_ban_count?: number;
	communaute_ban_jusqu_au?: string | null;
	/**
	 * Le MOTIF du refus d'accès à la Communauté, ou `null` si l'accès est ouvert.
	 *
	 * Calculé par l'API (`app/utils/communaute.py`), qui est la seule à porter la
	 * règle. Le front l'AFFICHE, il ne le recalcule pas : il en portait sa propre
	 * copie dans `sondages/+page.svelte`, avec un libellé encore différent de
	 * celui de l'API et de celui de l'administration (29/08/2026).
	 */
	communaute_motif_refus?: string | null;
	onboarding_complete: boolean;
	onboarding_etape: number;
	photo_url?: string;
	preferences_notifications: string;
	/** La case courriel « Des autres bâtiments » a un effet pour ce compte (#4133) : servi. */
	regle_autres_batiments_mail?: boolean;
	/** Préférence d'AFFICHAGE, jamais un droit : n'afficher que ses bâtiments (#339). */
	restreindre_a_mes_batiments?: boolean;
	/** Le décor des jours de fête, pour soi — vrai par défaut (#2312). */
	decor_fetes?: boolean;
	/** La langue de l'interface choisie au profil ; `null` : celle de l'appareil (#3296). */
	langue?: string | null;
	/** La saisie d'une affaire choisie au profil : `null` = selon le rôle (#2595). */
	saisie_affaire?: 'essentielle' | 'complete' | null;
	/** Le mode qui s'applique — choix du profil, sinon défaut du rôle, calculé par l'API (#2595). */
	saisie_affaire_effective?: 'essentielle' | 'complete';
	demarche_arrivant?: string | null;
	batiment_id?: number | null;
	batiment_nom?: string | null; // "Bât. A"
	/** Pour un locataire : le nom de son propriétaire, s'il l'a donné (`UserRead`). */
	nom_proprietaire?: string | null;
	/** Pour un aidant ou mandataire : le copropriétaire aidé, saisi à l'inscription (`UserRead`). */
	nom_aide?: string | null;
	prenom_aide?: string | null;
	/** Le copropriétaire aidé, « Prénom NOM » rendu par le serveur — vide sans lui (#2633). */
	nom_aide_affiche?: string;
	/** L'étage où la personne HABITE — distinct de `Lot.etage`, qui décrit un bien. */
	etage?: number | null;
	/** « Bât. A, T3, 2ème » — le logement nommé par le serveur (`utils/logement`, #2500), vide s'il n'y a rien à dire. */
	libelle_logement?: string | null;
	last_seen_actualites?: string | null;
	delegations_aidant?: { delegation_id: number; mandant_id: number; mandant_nom: string }[];
	cree_le: string;
	derniere_connexion?: string | null;
	/** L'avertissement avant purge pour inactivité (#1580) ; la reconnexion l'efface. */
	purge_avertie_le?: string | null;
}
