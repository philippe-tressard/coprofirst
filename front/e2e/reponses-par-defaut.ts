/*
 *  Ce que l'API simulée rend sans qu'un spec le demande — `simulerApi` (`e2e/aides.ts`).
 *  Sorti d'`aides.ts`, qui atteignait 500 lignes (#4043).
 */
import type { ArriveeDuConseil } from '../src/lib/api';
import { CONDITIONS_TEMOINS, REGLAGES_BADGES_TEMOINS, STOCK_VIDE } from './demandes-acces';
import { REFERENTIELS_TEMOINS } from './referentiels-temoins';

/**
 * Le tableau de bord de télémétrie VIDE (`TableauTelemetrie`) — exporté : un spec
 * qui teste un panneau en remplit un champ et garde les autres, sinon l'onglet
 * lirait `undefined.par_profil` et lèverait une exception.
 */
export const TABLEAU_TELEMETRIE_VIDE = {
	scope: 'jour',
	kpi: { vues: 0, pages: 0 },
	chart: [],
	chart_label: 'Vues par heure',
	top_pages: [],
	top_users: [],
	erreurs: [],
	performance: { indicateurs: [], pages: [] },
	gestes: [],
	arrivees: [],
	adoption: {
		periode: 'aujourd’hui',
		global: { libelle: 'Tous les comptes', actifs: 0, comptes: 0, taux: null },
		refus: 0,
		par_profil: [],
		par_type: [],
		par_batiment: [],
	},
	retour: {
		comptes_mesures: 0,
		refus: 0,
		dormants: [
			{ seuil: 60, nombre: 0 },
			{ seuil: 90, nombre: 0 },
		],
		liste_dormants: [],
		arrivants: {
			periode: '30 derniers jours',
			fenetre_jours: 7,
			valides: 0,
			revenus: 0,
			jamais_revenus: 0,
			en_attente: 0,
			taux: null,
		},
	},
	filtre_gestionnaire: {
		propose: false,
		gestionnaire_designe: true,
		applique: 'avec',
		non_distingue_jusqu_au: null,
	},
};

/**
 * Quelques équipements, de la forme que rend `GET /equipements` (#2442) — ceux que
 * les specs citent. Ils s'administrent en base : sans eux, sélecteurs et libellés
 * resteraient vides. Une spec qui en veut d'autres les rend par `simulerApi`.
 */
export const EQUIPEMENTS_TEMOINS = (
	[
		['ascenseur', 'Ascenseur', 'arrow-up-down', 'ASC.', false],
		['plomberie', 'Plomberie', 'droplet', 'PLOMB.', false],
		['extincteurs', 'Extincteurs', 'fire-extinguisher', 'EXTINC.', false],
		['toiture', 'Toiture', 'home', 'TOIT.', false],
		['assurance', 'Assurance', 'shield', 'ASSUR.', true],
		['syndic', 'Syndic', 'building-2', 'SYNDIC', true],
		['autre', 'Autre', 'wrench', 'AUTRE', true],
	] as const
).map(([code, libelle, icone, abreviation, systeme], i) => ({
	id: i + 1,
	code,
	libelle,
	icone,
	abreviation,
	description: null,
	ordre: i + 1,
	actif: true,
	systeme,
	pour_affaires: code !== 'assurance' && code !== 'syndic',
	perimetres: [] as string[],
}));

/**
 * Les réponses dont la FORME ne se devine pas au chemin — un objet qui porte des
 * listes. L'heuristique (« liste vide », « objet vide » pour la configuration)
 * leur donnait une forme que le serveur ne rend jamais, et l'écran levait une
 * exception que rien n'écoutait (#1475). Chacune reprend le type de son client.
 */
export const REPONSES_PAR_DEFAUT: Record<string, unknown> = {
	'/api/mesure-audience/reponses': { acceptent: [], refusent: [], sans_reponse: 0 },
	'/api/mesure-audience/anonymes': {
		assez: false,
		seuil: 5,
		pages: [],
		profils: [],
		batiments: [],
		acces: [],
		appareils: [],
	},
	//  `Equipement[]` : le cache des équipements, chargé par la mise en page (#2442).
	'/api/equipements': EQUIPEMENTS_TEMOINS,
	'/api/tickets/referentiels': REFERENTIELS_TEMOINS, // l'état qui clôt (fusion, #2511)
	//  `TableauTelemetrie` : l'onglet Télémétrie lit `adoption.par_profil`…
	'/api/telemetry/dashboard': TABLEAU_TELEMETRIE_VIDE,
	//  `FluxResponse` : `RaccourcisRapides` lit `sante.tickets_ouverts`.
	'/api/flux': { items: [], sante: {}, delai_recent_jours: 30 },
	//  `PlanResidence` : Admin › Lots et l'Espace CS lisent le plan de la résidence (#3930) —
	//  pas encore située, rien ne se trace.
	'/api/plan': { situe: false, parcelles: [], contours: [], batiments: [] },
	//  `ControlesPlan` : l'atelier des niveaux lit `alertes` et les comptes (#3931).
	'/api/plan/controles': { alertes: [], lots_places: 0, lots_total: 0 },
	//  `EtatDescriptif` : l'atelier d'Admin › Imports parcourt ses listes (#4043) — rien d'importé.
	'/api/lots/admin/etat-descriptif': {
		cles: [],
		lignes: [],
		constats: [],
		lettres_citees: [],
		batiments: [],
	},
	//  `santeMaintenance` : `TachesPlanifiees` lit `taches`, `anomalies_recentes`
	//  et la fenêtre qui les borne.
	'/api/admin/maintenance/sante': {
		taches: [],
		anomalies_recentes: [],
		anomalies_fenetre_jours: 7,
	},
	//  `PointCourant`, `ParticipantsPoint` : le point CS / Syndic du Suivi des
	//  affaires (#2041) — sans point ouvert, et un annuaire vide.
	'/api/points-conseil/courant': { compte_rendu: null, reprise: null },
	'/api/points-conseil/participants': {
		conseil: [],
		syndic: [],
		lieux: [],
		moyens: [],
		etats_validation: [],
		categories_seance: [],
	},
	'/api/points-conseil/historique': [],
	//  `ReleveRenouvellements` : Reporting › Renouvellements lit le relevé servi
	//  (#2525) — aucun contrat, aucun diagnostic.
	'/api/reporting/renouvellements': {
		annee: 2026,
		preavis_mois: 3,
		compteurs: { contrats_en_preavis: 0, echeances_contrats_annee: 0, audits_a_planifier: 0 },
		contrats: [],
		diagnostics: [],
	},
	//  `TextesLegauxSource` : l'administration lit la source des textes légaux et
	//  leur constat (#2065) — relus, rien à signaler.
	'/api/config/textes-legaux': {
		textes: { mentions_legales: '', politique_confidentialite: '' },
		champs: [],
		contact: '',
		etat: { a_relire: false, textes: [] },
	},
	//  `ConsommationIA`.
	'/api/config/llm-consommation': { mois: [], limites: [], mois_courant: '' },
	//  `PaletteCopropriete[]` : les palettes offertes sous le logo (#2379).
	'/api/config/palettes': [],
	//  `ServiceCopropriete[]` : l'administration marque l'onglet d'un service coupé.
	'/api/config/services': [],
	//  `JournalEnvoiWhatsApp[]`, `MessagePlanifieWhatsApp[]` : l'onglet WhatsApp.
	'/api/config/whatsapp-logs': [],
	'/api/config/whatsapp-scheduled': [],
	//  `JournalCourriels` : Espace CS › Courriels affaires (#1447).
	'/api/courriels-affaires': { limite: 20, messages: [] },
	//  `PropositionsLocation` : « Mes lots » d'un locataire lit ses trois listes.
	'/api/lots/ma-location/propositions': {
		proprietaire: null,
		appartement: [],
		cave: [],
		parking: [],
	},
	//  `TableauDesCharges` : « Mes lots » lit le tableau de ses charges (#2507) — vide,
	//  comme pour un compte sans part lisible. Un spec qui en montre un le simule
	//  par `chargesSimulees`.
	'/api/lots/mes-charges': { colonnes: [], lignes: [], non_appelees: [] },
	//  `InscriptionInstallation` : la carte Installation lit `etat` et `raison` (#1878).
	'/api/admin/installation/inscription': {
		etat: 'limitee',
		raison: 'installation non inscrite au registre',
		identifiant: null,
		canal: null,
		version_cible: null,
		epoque: null,
		echeance: null,
		renouvellement_en_retard: false,
		inscrite_le: null,
		dernier_renouvellement_le: null,
		dernier_rapport_le: null,
		derniere_erreur: null,
		contact: null,
		conditions_acceptees: null,
		conditions_en_vigueur: 1,
		peut_s_inscrire: true,
		essai_refuse: false,
		registre_url: 'https://registre.example',
	},
	//  `ConsignesArrivant` : Espace CS › Annuaire lit `consignes` (#1727).
	'/api/admin/consignes-arrivant': {
		consignes: [],
		personnalisees: false,
		accueil: '',
		rendu: { accueil: '', consignes: [] },
	},
	//  `reglement.acces()` : Ma résidence le lit pour montrer l'onglet Règlement.
	'/api/reglement/acces': { acces: true },
	//  `EtatReglement` : l'onglet Règlement lit `texte_disponible` et `lien_reglement`.
	'/api/reglement': {
		disponible: false,
		texte_disponible: false,
		lien_reglement: null,
		categorie_id: null,
		categorie_ag_id: null,
		provenance: null,
		noms_proteges: null,
	},
	//  `EtatTranscriptions` : l'administration lit la section des PV d'AG (29/10/2026).
	'/api/reglement/transcriptions': { disponible: false, pvs: [] },
	//  `UsageIA[]`, `CompteurConfig[]` : leur chemin contient « config », et l'heuristique
	//  leur rendait un objet. Les quatre suivants sont des objets qu'elle rendait en liste.
	//  Tous faisaient tomber leur écran, et le test finissait vert (#4043).
	'/api/config/llm-usages': [],
	'/api/prestataires/compteurs-config': [],
	//  `ResultatRecherche` : Espace CS › Fiches.
	'/api/admin/fiches/recherche': {
		lignes: [],
		filtres: { batiments: [], etages: [], natures: [] },
	},
	//  `StockBadges`, `ReglagesBadges`, `ConditionsDemande` : le traitement des demandes de
	//  badge (#4370) — rien en stock, aucun prix réglé.
	'/api/acces/stock': STOCK_VIDE,
	'/api/acces/reglages': REGLAGES_BADGES_TEMOINS,
	'/api/acces/commandes/conditions': CONDITIONS_TEMOINS,
	//  `SchemaCoupe` : Espace CS › Plan des lots.
	'/api/lots/schema-coupe': { batiments: [], sous_sols: [], non_situes: [] },
	//  `SuiviAffaires` : Espace CS › Reporting — aucun dossier ouvert.
	'/api/suivi-affaires': {
		jour: '2026-10-19',
		total: 0,
		anciennes: 0,
		fusionnees: 0,
		par_categorie: [],
		par_batiment: [],
		mode: 'affaires',
		affaires: [],
		delai_jours: 30,
		resumes_disponibles: false,
	},
	//  `Annuaire` : ni conseil ni syndic saisis.
	'/api/admin/annuaire': {
		cs: { ag_annee: null, ag_date: null, membres: [] },
		syndic: {
			nom_syndic: '',
			nom_syndic_source: 'aucune',
			adresse: '',
			site_web: null,
			membres: [],
		},
		whatsapp_url: null,
	},
};

/** Aucun lot au nom de la personne (`LotsAuNom`) : la forme que sert la vraie route (#4231). */
export const AUCUN_LOT_DU_NOM = { lignes: [], porteurs: [] };

/** Personne n'a rien dit de son arrivée ni de son achat (#4130) : le compte lui-même, et le conseil. */
export const ARRIVEE_NON_DITE: ArriveeDuConseil = {
	renseignee: false,
	traitee: false,
	emmenage: null,
	achat: null,
	date_arrivee: null,
	ancien_coproprietaire: null,
	ancien_inutile: false,
	achat_a_plusieurs: null,
	nom_interphone: null,
	interphone_inutile: false,
	societe: null,
	biens: [],
	version: '',
	lignes_de_la_societe: [],
};
