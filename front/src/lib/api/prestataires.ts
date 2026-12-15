//  Les PRESTATAIRES : fiches, contrats d'entretien, relevés de compteurs et
//  notations.
//
//  ⚠️ Les huit méthodes « devis » sont parties avec la prestation ponctuelle
//  (#603). `ApiError` et `BASE` les ont suivies : ils ne servaient qu'à
//  `deleteDevisFichier`, seul appel de ce fichier à ne pas passer par `api`.
//
//  ⚠️ Fragment de `lib/api/` — extrait de `index.ts` le 27/08/2026 (#453). Ce
//  fichier portait VINGT ET UN domaines et 437 lignes ; `client.ts`, `types.ts`,
//  `documents.ts` et `communaute.ts` en étaient déjà sortis en leur temps, la
//  coupe suit donc une couture existante et non le compteur de lignes.
//
//  ⚠️ La surface publique NE BOUGE PAS : `index.ts` réexporte tout, et les
//  quarante et un `from '#lib/api/index.ts'` du front ne changent pas d'une ligne.
import { api, postFormData } from './client';
import type { ExerciceLu, ResumeAffaires } from './synthese';
import type { Equipement } from '#lib/equipements.ts';

/**  Les affaires closes d'un prestataire (#1646) — `routers/prestataires_metriques`.
 *   L'ensemble, puis chaque exercice comptable, le plus récent d'abord. */
/** Une affaire qu'on peut juger — `AffaireAvis` (`prestataires_notations.py`). */
export interface AffaireAvis {
	id: number;
	numero: string;
	titre: string;
	statut: string;
	intervient: boolean;
	intervenants: string;
}

/** Une intervention du prestataire et les avis de ce couple — `Intervention` (R3d). */
export interface Intervention {
	ticket_id: number;
	numero: string;
	titre: string;
	date: string;
	avis: Notation[];
}

/** Un exercice du récapitulatif par intervention — `ExerciceInterventions` (R3d). */
export interface ExerciceInterventions {
	annee: number;
	libelle: string;
	nb_interventions: number;
	nb_notees: number;
	compte: Record<'mauvais' | 'neutre' | 'excellent', number>;
	interventions: Intervention[];
	avis_generaux: Notation[];
}

/** Une affaire close d'un exercice — `AffaireExercice` (`routers/prestataires_metriques.py`). */
export interface AffaireExercice {
	id: number;
	titre: string;
	cloture: string | null;
	issue: string;
}

export interface MetriquesPrestataire {
	prestataire_id: number;
	ensemble: ResumeAffaires;
	exercices: (ResumeAffaires & ExerciceLu & { affaires: AffaireExercice[] })[];
}

//  ── Ce que le serveur RENVOIE (#1572) ───────────────────────────────────────────
//
//  Lus dans `routers/prestataires.py`, `prestataires_schemas.py` et `compteurs.py`,
//  route par route — jamais supposés (même motif que `communaute.ts`). Les dates
//  arrivent en chaîne ISO (`AAAA-MM-JJ` pour une `date`, sans fuseau pour un instant).

/**  Une personne à joindre chez un prestataire — `PrestataireContact`. */
export interface ContactPrestataire {
	telephone: string | null;
	prenom: string | null;
	nom: string | null;
	fonction: string | null;
	email: string | null;
}

/**  Un contact LU — `PrestataireContactLu` : son « Prénom NOM » rendu par le serveur (#2633). */
export interface ContactPrestataireLu extends ContactPrestataire {
	nom_affiche: string;
}

/**  Un prestataire — `PrestataireRead`, que rendent la liste, les archives, la
 *   création et la correction. */
export interface Prestataire {
	id: number;
	nom: string;
	/** Le CODE d'un équipement — l'écran en rend le libellé (`#lib/equipements`). */
	specialite: string;
	/** La valeur de `TypePrestataire` (`maintenance_depannage`, `travaux`…). */
	type_prestataire: string;
	telephone: string | null;
	/** Les numéros du champ, découpés et sans doublon — SERVIS (`utils/telephones`, #2633). */
	telephones: string[];
	email: string | null;
	contacts: ContactPrestataireLu[];
	adresse: string | null;
	/** Texte riche (HTML). */
	description: string | null;
	actif: boolean;
	/** Calculé par la règle d'archivage (`REGLES["prestataire"]`, #1538). */
	archivee: boolean;
	assiste_ia: boolean;
	/** La moyenne de ses avis, au dixième — `null` sans avis (#2507, `utils/notes_prestataires`). */
	note_moyenne: number | null;
	nb_notations: number;
	/** La plus proche visite prévue de ses contrats en cours (#2507). */
	prochaine_visite: string | null;
}

/**  Le contrat à l'autre bout d'un remplacement — `ContratLie` (`routers/prestataires_schemas.py`). */
export interface ContratLie {
	id: number;
	libelle: string;
	prestataire_id: number;
	prestataire_nom: string;
	date_debut: string;
	resilie_le: string | null;
}

/**  Un contrat d'entretien — `ContratRead` (`routers/prestataires.py`). */
export interface ContratEntretien {
	id: number;
	copropriete_id: number;
	/** Le périmètre couvert, en codes de l'arbre — `null` si absent ou illisible. */
	perimetre_cible: string[] | null;
	/** DÉRIVÉ du périmètre, gardé pour les lectures qui s'y appuient encore. */
	batiment_id: number | null;
	prestataire_id: number;
	/** Le code d'un équipement (`#lib/equipements`). */
	type_equipement: string;
	libelle: string;
	numero_contrat: string | null;
	date_debut: string;
	duree_initiale_valeur: number | null;
	/** `mois` ou `ans`. */
	duree_initiale_unite: string | null;
	/** `semaines`, `mois` ou `fois_par_an`. */
	frequence_type: string | null;
	frequence_valeur: number | null;
	prochaine_visite: string | null;
	actif: boolean;
	/** Calculé par `REGLES["contrat"]` (#1538). */
	archivee: boolean;
	notes: string | null;
	document_id: number | null;
	/** Le dernier jour du contrat quand il est résilié (`utils/remplacement_contrat`). */
	resilie_le: string | null;
	/** Le contrat qui prend la suite — saisi avec la date de résiliation. */
	remplace_par_id: number | null;
	/** DÉDUITS à la lecture : la résiliation est passée ; la suite ; ce que ce contrat remplace. */
	resilie: boolean;
	remplace_par: ContratLie | null;
	remplace: ContratLie[];
	/** L'échéance DÉDUITE (`utils/echeance_contrat.py`), jamais stockée. */
	date_fin: string | null;
	reconduit: boolean;
	/** Terme passé sans reconduction. */
	echu: boolean;
	/** Le geste ✨ est-il proposable ? Le SERVEUR répond, pas l'écran. */
	synthese_disponible: boolean;
	//  ── Ce qui s'en DÉDUIT, servi au site et à l'app iOS (#2507) ─────────────
	/** Le début du préavis — trois mois avant le terme. */
	date_preavis: string | null;
	/** Où en est le terme — `null` sans terme connu. */
	urgence_echeance: 'preavis' | 'annee' | 'futur' | null;
	/** La visite prévue est passée (le jour même n'en est pas une). */
	en_retard: boolean;
	/** « ↺ Mensuel », « ↺ 2×/an » — vide sans fréquence. */
	frequence_libelle: string;
	/** L'équipement couvert : le sien, sinon (« autre ») la spécialité du prestataire. */
	equipement_effectif: string;
	/** Les documents du contrat que le compte LIT — ce que `documents.list(…, id)` rendrait
	 *  (#3483) : la capsule « 📄 N » d'une carte repliée, sans une lecture par contrat.
	 *  `null` hors des routes des contrats. */
	nb_documents: number | null;
}

/**  La synthèse ✨ PROPOSÉE d'un contrat — `SyntheseProposee` (`routers/prestataires_schemas.py`). */
export interface SyntheseProposee {
	synthese: string;
	/** Elle s'appuie sur un document que le conseil ne lit pas, ou le nomme : le SERVEUR le dit,
	 *  l'écran avertit avant d'enregistrer les notes, que le conseil lit. */
	s_appuie_sur_reserve: boolean;
}

/**  Un relevé de compteur — `ReleveRead` (`routers/compteurs.py`). */
export interface ReleveCompteur {
	id: number;
	type_compteur: string;
	date_releve: string;
	index: number | null;
	note: string | null;
	photo_url: string | null;
	prestataire_id: number | null;
	cree_le: string;
	cree_par_id: number | null;
}

/**  La configuration d'un compteur — `CompteurConfigRead` (`routers/compteurs.py`). */
export interface CompteurConfig {
	id: number;
	type_compteur: string;
	label: string;
	prestataire_id: number | null;
	actif: boolean;
	ordre: number;
}

/**  Un avis sur un prestataire — `NotationRead`. */
export interface Notation {
	id: number;
	prestataire_id: number;
	/** De 1 à 5 — l'ancien format, gardé pour les notes existantes. */
	note: number;
	/** L'état lu : Mauvais, Neutre ou Excellent (`etat_de_note` côté serveur). */
	etat: 'mauvais' | 'neutre' | 'excellent';
	/** L'exercice comptable de l'avis, calculé au serveur (R3d). */
	exercice_annee: number | null;
	exercice_libelle: string | null;
	/** L'affaire jugée — le couple prestataire / affaire ; `null` pour un avis général. */
	ticket_id: number | null;
	ticket_titre: string | null;
	/** Servi : l'utilisateur est l'auteur de cet avis, il peut le corriger. */
	peut_modifier: boolean;
	commentaire: string | null;
	contrat_id: number | null;
	/** Vide quand le compte de l'auteur a été supprimé (#1821). */
	auteur_id: number | null;
	/** « ? » quand l'auteur n'existe plus. */
	auteur_nom: string | null;
	cree_le: string;
}

/**  La synthèse d'un prestataire pour le reporting — `GET /prestataires/synthese/{id}`,
 *   un dict composé à la main : la fiche, ses contrats ACTIFS et ses avis.
 *
 *   Les contrats sont lus par `lire_contrats`, comme ceux de la liste : `date_fin`,
 *   `reconduit`, `echu`, `archivee` et `synthese_disponible` y sont calculés. Ils
 *   gardaient leur valeur par défaut jusqu'à #1687. */
export interface SynthesePrestataire extends Prestataire {
	contrats: ContratEntretien[];
	notations: Omit<Notation, 'prestataire_id' | 'auteur_id'>[];
	note_moyenne: number | null;
	nb_notations: number;
	nb_contrats: number;
	/** Le libellé du contrat et sa prochaine visite. */
	prochaines_visites: { contrat: string; date: string }[];
}

export const prestataires = {
	list: () => api.get<Prestataire[]>('/prestataires'),
	create: (data: unknown) => api.post<Prestataire>('/prestataires', data),
	update: (id: number, data: unknown) => api.patch<Prestataire>(`/prestataires/${id}`, data),
	//  📦 UN mot pour UN geste (#1538) : c'était `delete`, une route `DELETE`
	//  qui ne supprimait rien, sous une corbeille intitulée « Archiver ».
	//  `archivee: false` ressort l'objet des Archives.
	archiver: (id: number, archivee: boolean) =>
		api.patch<void>(`/prestataires/${id}/archivage`, { archivee }),
	/**  Ce qui est rangé — à part, pour que les autres lecteurs de `list` ne
	 *   voient pas surgir une entreprise archivée. */
	archives: () => api.get<Prestataire[]>('/prestataires/archives'),
	contrats: () => api.get<ContratEntretien[]>('/prestataires/contrats'),
	contratsArchives: () => api.get<ContratEntretien[]>('/prestataires/contrats/archives'),
	/**  Propose la synthèse d'un contrat — et n'enregistre RIEN.
	 *
	 *   🔴 Appelée UNIQUEMENT par l'icône ✨ d'une carte de contrat, cliquée par
	 *   un membre du conseil syndical. Aucune tâche, aucun automatisme : chaque
	 *   synthèse est facturée, et chacune doit être voulue. */
	synthetiserContrat: (id: number) =>
		api.post<SyntheseProposee>(`/prestataires/contrats/${id}/synthese`, {}),
	createContrat: (data: unknown) => api.post<ContratEntretien>('/prestataires/contrats', data),
	updateContrat: (id: number, data: unknown) =>
		api.patch<ContratEntretien>(`/prestataires/contrats/${id}`, data),
	archiverContrat: (id: number, archivee: boolean) =>
		api.patch<void>(`/prestataires/contrats/${id}/archivage`, { archivee }),
	releves: (type_compteur?: string) =>
		api.get<ReleveCompteur[]>(
			`/prestataires/releves${type_compteur ? '?type_compteur=' + encodeURIComponent(type_compteur) : ''}`,
		),
	createReleve: (data: unknown) => api.post<ReleveCompteur>('/prestataires/releves', data),
	updateReleve: (id: number, data: unknown) =>
		api.patch<ReleveCompteur>(`/prestataires/releves/${id}`, data),
	deleteReleve: (id: number) => api.delete(`/prestataires/releves/${id}`),
	uploadRelevePhoto: (id: number, file: File) =>
		postFormData<ReleveCompteur>(`/prestataires/releves/${id}/photo`, { file }),
	compteurConfigs: () => api.get<CompteurConfig[]>('/prestataires/compteurs-config'),
	createCompteurConfig: (data: unknown) =>
		api.post<CompteurConfig>('/prestataires/compteurs-config', data),
	updateCompteurConfig: (id: number, data: unknown) =>
		api.patch<CompteurConfig>(`/prestataires/compteurs-config/${id}`, data),
	deleteCompteurConfig: (id: number) => api.delete(`/prestataires/compteurs-config/${id}`),
	// Notations
	notations: (prestataireId?: number) =>
		api.get<Notation[]>(
			`/prestataires/notations${prestataireId ? '?prestataire_id=' + prestataireId : ''}`,
		),
	createNotation: (data: {
		prestataire_id: number;
		etat: 'mauvais' | 'neutre' | 'excellent';
		commentaire?: string;
		contrat_id?: number;
		ticket_id?: number;
		confirmer_ajout?: boolean;
	}) => api.post<Notation>('/prestataires/notations', data),
	/** Seul l'auteur corrige son avis (`PATCH`, 15/11/2026). */
	updateNotation: (
		id: number,
		data: {
			etat?: 'mauvais' | 'neutre' | 'excellent';
			commentaire?: string | null;
			ticket_id?: number | null;
			confirmer_ajout?: boolean;
		},
	) => api.patch<Notation>(`/prestataires/notations/${id}`, data),
	/** Toutes les affaires, à noter avec ce prestataire — `intervient` dit s'il y figure déjà. */
	affairesAnoter: (prestataireId: number) =>
		api.get<AffaireAvis[]>(`/prestataires/affaires-a-noter?prestataire_id=${prestataireId}`),
	/** Le récapitulatif R3d : les interventions par exercice, et leurs avis. */
	interventions: (prestataireId: number) =>
		api.get<ExerciceInterventions[]>(`/prestataires/${prestataireId}/interventions`),
	//  ✅ Appelée par `NotationsPrestataire.svelte` depuis le 06/09/2026 (#807).
	//  Elle a porté la déclaration « sans appelant » quelques heures : l'endpoint
	//  existait, réservé au CS, et aucun écran ne l'appelait — l'écran ne montrait
	//  que la MOYENNE des avis, donc il n'y avait nulle part où poser le bouton.
	deleteNotation: (id: number) => api.delete(`/prestataires/notations/${id}`),
	// Synthèse
	synthese: (prestataireId: number) =>
		api.get<SynthesePrestataire>(`/prestataires/synthese/${prestataireId}`),
	/**  Les métriques des affaires où il était l'intervenant désigné — RÉSERVÉES au
	 *   conseil syndical (`require_cs_or_admin`, arbitré le 04/10/2026). */
	metriques: (prestataireId: number) =>
		api.get<MetriquesPrestataire>(`/prestataires/${prestataireId}/metriques`),
};

/** L'état d'une visite d'entretien périodique — CALCULÉ au serveur
 *  (`utils/entretien_periodique.etat_visite`), jamais par l'écran. */
export type EtatVisite = 'non_realisee' | 'a_venir' | 'a_planifier' | 'realisee' | 'annulee';

/** Une visite de l'exercice : une affaire Entretien sous contrat ou à récurrence
 *  — `GET /tickets/entretiens-periodiques`, que `tickets.entretiensPeriodiques`
 *  appelle (Reporting › Suivi des affaires, mode « Suivi entretiens périodiques », #2043). */
export interface VisitePeriodique {
	id: number;
	numero: string;
	titre: string;
	statut: string;
	debut: string | null;
	ferme_le: string | null;
	prestataire_nom: string | null;
	contrat_libelle: string | null;
	etat: EtatVisite;
}

export interface EntretienPeriodiqueResponse {
	exercice: number;
	visites: VisitePeriodique[];
}

//  ── Les ÉQUIPEMENTS (#2442) — `routers/equipements.py` ─────────────────────────
//
//  Le type vit dans `#lib/equipements`, qui n'importe rien : le cache d'affichage
//  en a besoin sans tirer le client (même motif que `Perimetre`).

/**  Ce qu'une écriture envoie — le code n'est reçu qu'à la création, puis figé. */
export interface EcritureEquipement {
	libelle: string;
	abreviation: string | null;
	icone: string;
	description: string | null;
	ordre: number;
	actif?: boolean;
	perimetres: string[];
}

/**  Ce qui cite un équipement — l'écran le dit AVANT de proposer la corbeille. */
export interface UsagesEquipement {
	contrats: number;
	affaires: number;
	prestataires: number;
}

export const equipements = {
	list: () => api.get<Equipement[]>('/equipements'),
	create: (data: EcritureEquipement & { code: string }) =>
		api.post<Equipement>('/equipements', data),
	update: (id: number, data: Partial<EcritureEquipement>) =>
		api.patch<Equipement>(`/equipements/${id}`, data),
	remove: (id: number) => api.delete(`/equipements/${id}`),
	usages: (id: number) => api.get<UsagesEquipement>(`/equipements/${id}/usages`),
};
