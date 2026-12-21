import type { AccesMenu } from '#lib/acces-menu.ts';

//  Formes de données échangées avec l'API. Rassemblées ici depuis trois
//  endroits différents de l'ancien `api.ts`, où elles étaient intercalées
//  entre les clients — donc introuvables autrement qu'au grep.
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
	opt_out_telemetrie?: boolean;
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

/**
 * **« Saisi pour »**, tel qu'un écran le REÇOIT — les trois champs, plus le nom
 * déjà composé par le serveur.
 *
 * ⚠️ `saisi_pour_affichage` n'est pas une redite : il vaut `null` quand personne
 * n'est nommé, là où le propriétaire retombe sur l'auteur. C'est lui qui décide
 * si l'écran affiche « Saisi pour X », et le recomposer côté client demanderait
 * de relire la règle des trois cas dans chaque écran.
 *
 * 🔴 Hérité plutôt que recopié (15/09/2026) : la notion sert aux tickets, aux
 * actualités et aux événements. Trois interfaces portant les mêmes quatre
 * lignes auraient divergé au premier ajout — c'est ce qui vient d'arriver au
 * périmètre d'un badge, calculé à deux endroits.
 *
 * Pendants : `PorteSaisiPour` (`#lib/saisi-pour`, ce qu'on ENVOIE) et
 * `SaisiPourSortie` (`api/app/utils/saisi_pour.py`).
 */
export interface PorteSaisiPourLu {
	saisi_pour_user_id?: number | null;
	saisi_pour_nom?: string | null;
	saisi_pour_email?: string | null;
	saisi_pour_affichage?: string | null;
}

//  Les affaires liées et les candidates d'une fusion vivent dans leur module
//  (#2173) ; ré-exportées ici pour les écrans qui les lisent dans `types`.
export type { AffaireLiee, CandidateFusion } from './affaires-liees';
//  Une affaire et ce qu'elle porte : `types-affaire.ts` (#3853), ré-exportés ici.
export type { AffaireVisee, CorrespondanceAffaire, Ticket, TransfertVerse } from './types-affaire';

/** Une réponse du syndic à une relance GROUPÉE — jamais ventilée dans les fils.
 *
 *  ⚠️ `tickets` liste ce que la RELANCE contenait, pas ce que la réponse
 *  mentionne : aucune machine ne sait à quel dossier chaque phrase se rapporte,
 *  et c'est précisément pourquoi on ne la ventile pas. C'est un contexte de
 *  lecture, jamais un rattachement. */
export interface ReponseRelance {
	id: number;
	expediteur: string;
	contenu: string;
	recue_le: string;
	relance_le: string | null;
	tickets: string[];
}

/** Message d'un fil de ticket. Vit ici, pas dans la page : le client TypeScript
 *  est la source unique des types d'API (cf. skill api-scaffold, checklist finale). */
export interface TicketMessage {
	id: number;
	contenu: string;
	interne: boolean;
	auteur_id: number | null;
	/** Le nom affiché de l'auteur, SERVI (`nom_auteur` : sa qualité s'il a été détaché,
	 *  « Ancien résident » sans compte) — jamais composé ici (#2680). */
	auteur_nom: string;
	/** CE lecteur en est l'auteur (`auth/deps.est_auteur`) — sa bulle se range à droite. */
	est_auteur: boolean;
	cree_le: string;
	fichiers_urls?: string[];
}

//  Une entrée du fil et la correction de sa Suite vivent dans leur module (#2646).
export type { TicketEvolution, CorrectionEvolution } from './types-fil';

/**  Un canal de diffusion, tel qu'il partira — ou pourquoi il ne partira pas (#498).
 *
 *   ⚠️ `inactif_motif` est ce qui distingue cet aperçu d'une maquette : bridge
 *   éteint, aucun destinataire joignable, droit manquant. L'écran doit le dire
 *   AVANT l'envoi plutôt que laisser croire à une diffusion qui n'aura pas lieu. */
export interface ApercuCanal {
	canal: 'email' | 'whatsapp';
	actif: boolean;
	inactif_motif?: string | null;
	destinataires: string[];
	/** Ceux que le canal visait et qui ne recevront rien, avec le motif (#2006). */
	ecartes: { qui: string; motif: string }[];
	sujet?: string | null;
	corps_html?: string | null;
	texte?: string | null;
	/** Le message WhatsApp est réduit à « avertissement + périmètre + lien ». */
	ampute: boolean;
	avec_photo: boolean;
}

export interface ApercuDiffusion {
	canaux: ApercuCanal[];
	/** Champs qui n'existeront qu'après la création — nommés, jamais inventés. */
	attribues_a_la_creation: string[];
}

/**  Un élément du fil qu'une affiche de hall peut reprendre.
 *
 *   `cle` — et non `id` — parce que trois familles peuvent porter le même
 *   numéro : c'est le couple type + id qui désigne. */
export interface SourceAffiche {
	cle: string;
	type: string;
	famille: string;
	id: number;
	titre: string;
	date: string;
	epingle: boolean;
}

export interface Notification {
	id: number;
	type: string;
	titre: string;
	corps: string;
	lien?: string;
	lue: boolean;
	urgente: boolean;
	cree_le: string;
}

/** `POST /notifications/supprimer-lues` (et `…/supprimer-selection`, de l'app iOS) — #2535. */
export interface NotificationsSupprimees {
	supprimees: number;
}

//  Le fil de l'accueil et ses pastilles vivent dans leur module (#2397).
export type {
	EcheanceAffaire,
	EtiquetteFil,
	FluxItem,
	RendezVous,
	FluxSante,
	FluxResponse,
} from './types-flux';
export interface EpinglesCompte {
	total: number;
	publications: number;
	evenements: number;
}

export interface AnnonceHall {
	id: number;
	titre: string;
	message: string;
	/** « Rédigé avec l'assistant IA » (#1089). */
	assiste_ia?: boolean;
	apercu: string;
	perimetre_cible: string[];
	/** Le badge 🔹, SERVI (`perimetre_libelle`, #2633) — `""` pour le défaut. */
	perimetre_libelle?: string;
	perimetre_label: string;
	format_demande: string;
	format_effectif: string;
	format_label: string;
	images: string[];
	pdf_nom: string;
	taille_octets: number | null;
	destinataires: string[];
	envoye_le: string | null;
	/**  État EFFECTIF : archivée à la main, **ou** par la règle du site — 30 jours
	     après l'envoi (#515). C'est ce que les deux listes emploient. */
	archivee: boolean;
	/**  La décision HUMAINE seule. « Restaurer » n'a d'effet que sur elle : sur
	     une affiche archivée par le TEMPS, retirer le drapeau manuel ne la
	     ramènerait pas, et l'écran ne propose donc pas le geste. */
	archivee_manuellement?: boolean;
	/**  Les gestes de l'Historique, SERVIS par l'API pour qui lit (#2525) : archiver
	 *   tant qu'elle n'est pas rangée, restaurer ce qui a été rangé À LA MAIN (#515),
	 *   supprimer pour l'administrateur (`require_admin`). */
	peut_archiver: boolean;
	peut_restaurer: boolean;
	peut_supprimer: boolean;
	/**  L'actualité reprise, s'il y en a une — c'est ce qui donne son lien au
	 *   message WhatsApp de l'affiche. `publication_id` avant le 23/09/2026. */
	ticket_id: number | null;
	cree_le: string;
	auteur_nom: string;
}

export interface AnnonceHallInput {
	titre: string;
	message: string;
	assiste_ia?: boolean;
	perimetre_cible: string[];
	format_demande: string;
	images?: string[];
	//  Les TROIS canaux de la Diffusion (#480). Ils étaient absents : l'écran ne
	//  portait qu'une case, et le serveur ne consommait qu'un canal sur trois.
	envoyer_cs?: boolean;
	envoyer_syndic?: boolean;
	partager_whatsapp?: boolean;
	envoyer_auteur?: boolean;
}

/** Champs d'une actualité, prêts à alimenter le formulaire d'annonce de hall. */
export interface AnnonceHallPrefill {
	titre: string;
	message: string;
	perimetre_cible: string[];
	images: string[];
}

/**  Le miroir : une actualité pré-remplie DEPUIS une annonce de hall (#832).
 *
 *   ⚠️ Les noms de champs sont ceux de l'AFFAIRE (`description`,
 *   `photos_urls`), pas ceux de l'affiche (`message`, `images`) : c'est le
 *   formulaire d'actualité qui les consomme, et un renommage au point de
 *   collage se paierait à chaque lecture.
 */
export interface ActualitePrefill {
	titre: string;
	description: string;
	perimetre_cible: string[];
	photos_urls: string[];
}
