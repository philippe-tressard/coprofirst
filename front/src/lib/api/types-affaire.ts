//  Une affaire telle que l'API la sert, et ce qu'elle porte (transfert versé,
//  correspondance, affaire visée).
//
//  Sortis de `types.ts` le 21/12/2026 : le nombre de suites servi pour la gouttière
//  (#3853) le faisait passer son plafond de 500 lignes — la même raison et la même
//  forme que `types-fil.ts` et `types-flux.ts`. `types.ts` les ré-exporte : les
//  écrans qui les lisent là n'ont rien à changer.

import type { PorteSaisiPourLu } from './types';
import type { AffaireLiee } from './affaires-liees';
import type { Lecture } from './lectures';

/**  Un transfert de courriel versé dans une affaire (#1482), tel que le voit qui
 *   peut le défaire — celui qui a transféré, ou l'administrateur. */
export interface TransfertVerse {
	id: number;
	cree_le: string;
	transfere_par_nom: string;
	/** Les Suites qu'il a écrites dans l'affaire. */
	suites: number;
	/** Il a créé l'affaire : l'annuler l'archive. */
	affaire_creee: boolean;
	/** Pourquoi il ne se défait plus — absent s'il se défait. */
	bloque?: string | null;
	/** Réaffecter ou détacher : il faut aussi modérer. */
	peut_deplacer: boolean;
}

/** L'affaire où un transfert est désormais — l'écran y conduit. */
export interface AffaireVisee {
	ticket_id: number;
	numero: string;
}

/**  Une affaire trouvée par la recherche libre (27/09/2026) : OÙ le texte a été
 *   trouvé, et le passage découpé en segments — jamais du HTML, donc rien à
 *   assainir. Rendu par `GET /tickets/recherche`, dans l'ordre de pertinence. */
export interface CorrespondanceAffaire {
	ticket_id: number;
	ou:
		| 'numero'
		| 'titre'
		| 'categorie'
		| 'lieu'
		| 'personne'
		| 'prestataire'
		| 'equipement'
		| 'description'
		| 'suite'
		| 'message'
		| 'piece_jointe';
	extrait: { texte: string; surligne: boolean }[];
	date?: string | null;
	auteur?: string | null;
}

export interface Ticket extends PorteSaisiPourLu {
	id: number;
	/** « Me concerne » pour qui lit, par la règle de l'accès (#2215) ; `null` sans lecteur. */
	me_concerne?: boolean | null;
	/** « Rédigé avec l'assistant IA » (#985). */
	assiste_ia?: boolean;
	numero: string;
	titre: string;
	description: string;
	categorie: string;
	statut: string;
	priorite: string;
	/** Vide quand le compte de l'auteur a été supprimé : « Ancien résident » (#1688). */
	auteur_id: number | null;
	auteur_nom?: string | null;
	auteur_batiment_nom?: string | null;
	lot_id?: number;
	batiment_id?: number;
	perimetre_cible?: string[];
	photos_urls?: string[];
	/** Documents joints (PDF, bureautique) — les images restent dans photos_urls. */
	fichiers_urls?: string[];
	destinataire_syndic?: boolean;
	destinataire_cs?: boolean;
	/**  À QUI le ticket appartient : le « Saisi pour » s'il existe, l'auteur
	 *   sinon. C'est ce nom que le fil affiche et que la case « Envoyer une
	 *   copie à … » annonce — le même, parce que c'est la même personne qui
	 *   recevra le courriel (12/09/2026). */
	proprietaire_nom?: string | null;
	relance_count?: number;
	/**  Les suites que ce lecteur voit, hors synthèse : la gouttière (#3853). */
	nombre_suites?: number;
	/**  Qui a la main, en un mot (« Syndic »), ou l'état final — SERVI ; vide pour une
	 *   actualité sans suivi (`utils/qui_a_la_main`). */
	a_la_main?: string;
	/**  Le ou les prestataires, quand le dossier EST chez eux — servi, sinon vide. */
	prestataires_en_main?: string;
	cree_le: string;
	mis_a_jour_le: string;
	/**  Ce que la carte repliée montre en vignette : les pièces du ticket, ou
	     celles de l'entrée d'Historique la plus récente qui en porte. Calculé par
	     le serveur (#464) — le front ne rejoue pas la règle. */
	apercu_pieces?: string[];
	/**  Les affaires liées, dans les deux sens — celles que le lecteur peut lire (#1342). */
	affaires_liees?: AffaireLiee[];
	/**  🔀 L'affaire qui l'a absorbée à sa clôture (#1704) — si le lecteur la lit. */
	fusionnee_dans?: AffaireLiee | null;
	/**  …et le fait, pour tous : son suivi est clos, plus de Suite (`refuser_si_absorbee`). */
	fusionnee?: boolean;
	/**  Le ticket a-t-il quitté la liste active pour les Archives ? Calculé par la
	     règle du SITE (`app/utils/archivage.py`, #515) : 30 jours après « Résolu »,
	     immédiat sur « Annulé », le délai étant réglable en administration.

	     🔴 L'écran appliquait sa propre règle — 7 jours, en dur, sur
	     `mis_a_jour_le` — pendant que le site en annonçait 30. Le front ne la rejoue
	     plus : deux règles pour la même notion trancheraient différemment, et un
	     ticket apparaîtrait dans la liste sans être dans les Archives. */
	archivee?: boolean;
	/**  ✨ Une synthèse VALIDÉE l'accompagne (#1643) — la pastille de la carte repliée.
	     Calculé par le serveur (`lecture_groupee.syntheses_validees`). */
	synthese_validee?: boolean;
	/** 🔒 Réservé à l'auteur, à la personne concernée et au conseil syndical.
	     Le contrepoids de l'ouverture en lecture par périmètre (#710).

	     ⚠️ Ce n'est PAS le 🔒 d'une actualité, qui restreint au périmètre visé :
	     celui-là s'appelle `reserve_perimetre`. Celui-ci referme sans regarder le
	     périmètre — sinon il ne mordrait pas sur un ticket à portée
	     « résidence », le cas le plus fréquent. */
	confidentiel?: boolean;
	/**  À QUI l'on parle — une actualité (#1091). Absent = tout le monde ;
	 *   « Conseil syndical » SEUL la réserve au conseil : rien ne sort (#1096). */
	public_cible?: string[] | null;
	/**  🔒 L'Accès d'une actualité : lisible du seul périmètre visé. */
	reserve_perimetre?: boolean;
	/**  Archivée par une personne, et non par le temps (#1091). */
	archive_manuel?: boolean;
	/**  Les filtres de la vue Affaires où elle paraît — `actualite`, `calendrier`,
	 *   `activite` (#1092). DÉRIVÉS par le serveur : l'écran ne redérive rien. */
	natures?: string[];
	/**  ⚠️ DÉRIVÉE par le serveur, en LECTURE SEULE — ne jamais l'envoyer.
	 *   La date où une actualité cesse d'être utile (`fin`, sinon `debut`,
	 *   sinon jamais) — `null` pour une affaire suivie, qui se clôt (#1093). */
	perime_le?: string | null;
	/**  Section « Intervenant » et récurrence d'un Entretien (#1092, lot 5).
	 *   `prestataire_id` et `prestataire_nom` disent le PREMIER des prestataires
	 *   (clients antérieurs) ; `prestataire_nom` est dérivé, en lecture seule. */
	prestataire_id?: number | null;
	prestataire_nom?: string | null;
	/**  Les prestataires de l'affaire, dans l'ordre de saisie (#2704) — DÉRIVÉ. */
	prestataires?: { id: number; nom: string }[];
	/**  À l'ENVOI seulement : la liste entière, dans l'ordre (#2704). */
	prestataire_ids?: number[];
	/**  Le cadre de l'intervention (#1445) : le contrat, `null` hors contrat.
	 *   `contrat` est DÉRIVÉ par le serveur — le rythme pour tous, le libellé
	 *   et le numéro pour le conseil seul. */
	contrat_id?: number | null;
	contrat?: {
		id: number;
		libelle?: string | null;
		numero_contrat?: string | null;
		frequence_type?: string | null;
		frequence_valeur?: number | null;
		/** « ↺ Mensuel », vide sans fréquence — SERVI (#2633). */
		frequence_libelle?: string;
	} | null;
	/**  Le code d'un équipement (`#lib/equipements`), posé par le conseil (#1097). */
	equipement?: string | null;
	frequence_type?: string | null;
	frequence_valeur?: number | null;
	/** Le rythme SAISI en clair, vide sans fréquence — SERVI (#2633). */
	frequence_libelle?: string;
	/**  Section « Quand » (#1092), en ISO — quand ça se passe. C'est ce qui
	 *   fait paraître l'objet au calendrier, devenu une vue et non plus un
	 *   objet. */
	debut?: string | null;
	fin?: string | null;
	/**  ⏳ Le délai d'une affaire datée, DÉRIVÉ par le serveur sur la ligne du fil. */
	echeance?: import('./types-flux').EcheanceAffaire | null;
	/**  📌 Épinglé — maintenu en tête de la liste (05/09/2026).
	 *
	 *   ⚠️ `urgente` (plus bas) n'est pas une colonne : l'urgence d'un ticket EST sa
	 *   `priorite`, que le serveur lit pour la servir. La case 🚨 de l'écran pilote
	 *   `priorite` — voir `optionsDuTicket()`. */
	epingle?: boolean;
	//  ── Servis par l'API (#2508, `schemas_affaire_servie`) : le site et l'app iOS
	//  les LISENT, aucun ne les recalcule. Toujours présents dans une réponse.
	/** ⚡ L'affaire presse (`categories_ticket.ticket_urgent`). */
	urgente: boolean;
	/** « Étude & travaux » — la valeur brute si elle est inconnue. */
	categorie_libelle: string;
	/** « Chez le syndic » — la valeur brute si elle est inconnue. */
	statut_libelle: string;
	/** ⏸ Jour de reprise d'un dossier en stand-by, `null` hors pause. */
	stand_by_reprise?: string | null;
	/** 📅 Passage « à confirmer » : la date de fin proposée à la clôture. */
	a_confirmer_le?: string | null;
	/** L'état du suivi d'une actualité en clair — vide sans suivi (#2633). */
	suivi_actualite_libelle: string;
	/** Résolue ou annulée : elle quitte le suivi. */
	close: boolean;
	/** La colonne du Kanban, `null` hors tableau (`kanban_tickets.colonne_du_ticket`). */
	colonne_kanban: string | null;
	/** Le nom AFFICHÉ : la personne « saisie pour », sinon le rédacteur (#1104). */
	nom_proprietaire: string;
	/** Le badge NEW : créée depuis moins de 48 h (`nouveaute.est_nouveau`). */
	nouveau: boolean;
	/** 🔹 Le lieu lisible, vide pour le périmètre par défaut. */
	perimetre_libelle?: string;
	/** Qui la lit — la pastille servie (`utils/lecture_pastille`, #2633). */
	lecture?: Lecture | null;
	/** Ce qu'une Suite présélectionne, selon l'état — `null` pour une actualité. */
	destinataires_par_etat?: Record<string, string[]> | null;
	/** Les gestes de CE lecteur (`auth/gestes_affaire`) — fermés par défaut. */
	peut_archiver?: boolean;
	peut_changer_etat?: boolean;
	peut_deplacer_au_kanban?: boolean;
	peut_repondre?: boolean;
	peut_modifier?: boolean;
	/** ✏️ Le crayon : ouvrir la correction (`auth/deps.peut_editer`, #2633). */
	peut_corriger?: boolean;
	/** 🛠️ Désigner les prestataires (`gestes_affaire.peut_changer_prestataires`, #2704). */
	peut_changer_prestataires?: boolean;
	/** 📅 « Ajouter à mon agenda » : datée, ni close ni annulée, pas finie (`rendez_vous.agenda_propose`, #3164). */
	agenda_propose?: boolean;
	/**  Le ticket paraît-il au KANBAN ? Coché d'office pour « Étude & travaux »,
	 *   décochable par le conseil (#833).
	 *
	 *   ⚠️ Elle dit SI, jamais OÙ : la colonne se déduit du `statut`, par le
	 *   serveur (`colonne_kanban`, #2508). Un second champ d'état créerait deux
	 *   notions de suivi sur le même objet. */
	suivi_kanban?: boolean;
	/**  Le suivi d'une ACTUALITÉ (10/10/2026) : `null` sans suivi, sinon « ouvert »,
	 *   « résolu » ou « annulé » — un repère, `statut` restant « publie »
	 *   (`#lib/suivi-actualite`). */
	suivi_actualite?: string | null;
	/**  Conservée (#2014) : le jour où, échue, l'affaire a perdu ses pièces jointes —
	 *   archivées hors ligne — et ses auteurs. `null` : intacte. */
	conservee_le?: string | null;
}
