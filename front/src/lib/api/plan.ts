//  Le plan des lots à l'échelle (#3930, spec `plan-des-lots.md`) — `PlanResidence` et
//  `CandidatsPlan` (`api/app/utils/plan/lecture.py`), servis par `routers/plan.py`.
//
//  Les points arrivent PRÊTS À TRACER, en mètres : tournés de l'angle choisi, y vers le bas,
//  cadrés à partir de zéro. L'écran les pose dans un `viewBox` de `largeur × hauteur`, et
//  ne calcule rien.
import { api } from './client';
import type { RetouchePhotos } from './schema-coupe';

/** Une suite de points `[x, y]`, en mètres. */
export type PointsPlan = [number, number][];

/** Le contour d'un bâtiment lu dans la BD TOPO de l'IGN. */
export interface ContourPlan {
	id: number;
	/** L'identifiant de l'objet chez l'IGN. */
	reference: string;
	batiment_id: number | null;
	/** « Bât. A », servi — vide tant que le contour n'est rattaché à rien. */
	libelle: string;
	points: PointsPlan;
	/** Où poser le libellé. */
	centre: [number, number];
	/** L'emprise au sol, en m². */
	surface: number;
	/** Son rang, du plus grand au plus petit : « Contour 1 » est le plus grand. */
	rang: number;
	/** Porte son numéro sur le dessin (bâtiment rattaché, ou assez grand) — décidé par l'API. */
	notable: boolean;
}

export interface PlanResidence {
	situe: boolean;
	adresse_lue: string;
	angle: number;
	lu_le: string | null;
	/** La mention des sources, à afficher sous le plan (Licence Ouverte 2.0). */
	source: string;
	largeur: number;
	hauteur: number;
	parcelles: PointsPlan[];
	contours: ContourPlan[];
	/** Les bâtiments de la base, pour rattacher un contour. */
	batiments: { id: number; libelle: string }[];
}

export interface ParcelleCandidate {
	/** L'identifiant cadastral. */
	idu: string;
	/** « AK 0590 » */
	libelle: string;
	/** La contenance cadastrale, en m². */
	contenance: number;
	/** La distance au point de l'adresse, en mètres. */
	distance: number;
	/** La parcelle que le serveur propose de cocher. */
	proposee: boolean;
	points: PointsPlan;
}

export interface CandidatsPlan {
	adresse_lue: string;
	source: string;
	largeur: number;
	hauteur: number;
	/** Le point de l'adresse, à l'écran. */
	adresse: [number, number];
	parcelles: ParcelleCandidate[];
}

// ── Les niveaux et leurs zones (#3931) — `utils/plan/niveaux.py`, `atelier.py`, `controles.py` ──

export type NatureZone =
	| 'lot'
	| 'balcon'
	| 'terrasse'
	| 'escalier'
	| 'ascenseur'
	| 'cage'
	| 'couloir'
	| 'hall'
	| 'rampe'
	| 'sas'
	| 'local_technique';

/** Ce qu'un point du dessin signale (#3999) — `utils/plan/signes.py`. */
export type NatureSigne =
	'extincteur' | 'bac_sable' | 'plan_incendie' | 'bacs_tri' | 'sortie_parking';

/** Vers où pointe un signe, en degrés, dans le sens des aiguilles d'une montre : 0 vers le haut. */
export type AngleSigne = 0 | 90 | 180 | 270;

export interface SigneSaisi {
	nature: NatureSigne;
	point: [number, number];
	angle: AngleSigne;
}

export interface SignePlan extends SigneSaisi {
	libelle: string;
	/** Ce qu'on écrit à côté : « Sortie ». */
	texte: string;
}

/** Un signe nommé : l'entrée de la légende, et ce que l'éditeur propose de poser. */
export interface SigneChoix {
	nature: NatureSigne;
	libelle: string;
	texte: string;
	/** Il montre une direction. */
	oriente: boolean;
}

export interface EntreePlan {
	depuis: [number, number];
	vers: [number, number];
	libelle: string;
	/** La porte est au niveau qu'on regarde ; sinon la flèche n'est qu'un repère. */
	a_ce_niveau: boolean;
}

export interface NiveauResume {
	id: number;
	/** Nul pour un niveau commun à plusieurs bâtiments. */
	batiment_id: number | null;
	/** « Bât. 1 (D) », ou « Commun ». */
	batiment: string;
	etage: number;
	libelle: string;
	/** Les lots placés sur ce niveau. */
	lots: number[];
}

export interface LotDeZone {
	id: number;
	nom_du_lot: string;
	/** La porte ou la place, sinon le numéro de l'acte. */
	numero: string;
	nature: string;
}

/** Une zone telle qu'on la trace : la vue Plan et « Mes lots » la partagent. */
export interface ZoneATracer {
	id: number;
	/** Ce qui la teinte : la nature du lot, ou celle de la partie commune. */
	teinte: string;
	libelle: string;
	centre: [number, number];
	points: PointsPlan;
	/** Le trait de chaque porte. */
	seuils: PointsPlan[];
	/** La pièce est aussi à des lots que `lots` tait : l'écran le dit (#4022). */
	partagee: boolean;
	lots: LotDeZone[];
}

export interface ZonePlan extends ZoneATracer {
	nature: NatureZone;
	/** Le nom saisi d'un local technique. */
	nom: string;
	portes: PointsPlan;
	colonne: number | null;
	circulation_perimetre_id: number | null;
}

export interface OrientationsPlan {
	haut: string;
	droite: string;
	bas: string;
	gauche: string;
}

/** Un niveau prêt à tracer. `GET /plan/mes-niveaux` rend celui de mes lots, voisins muets (#3990). */
/** Ce qu’on montre d’un sous-sol commun pour situer un lot : la portion du bâtiment qui le dessert. */
export interface PortionPlan {
	batiment_id: number;
	batiment: string;
	cadre: [number, number, number, number];
	lots: number[];
}

export interface NiveauATracer extends NiveauResume {
	contours: PointsPlan[];
	orientations: OrientationsPlan;
	/** Le cadre du dessin : `[x, y, largeur, hauteur]`, en mètres. */
	cadre: [number, number, number, number];
	/** Par où l’on entre dans le bâtiment : une flèche, de dehors vers la porte du hall. */
	entrees: EntreePlan[];
	/** Les teintes présentes, une fois chacune. */
	legende: { teinte: string; libelle: string }[];
	/** Les pictogrammes posés sur le dessin, et leur nom, une fois chacun. */
	signes: SignePlan[];
	legende_signes: SigneChoix[];
	zones: ZoneATracer[];
	/** Un niveau commun, bâtiment par bâtiment ; vide pour l’étage d’un seul bâtiment. */
	portions: PortionPlan[];
}

export interface NiveauPlan extends NiveauATracer {
	revision: number;
	/** Où l’on dessine : les bâtiments entiers, même quand un seul l’est déjà. */
	cadre_atelier: [number, number, number, number];
	zones: ZonePlan[];
}

export interface LotAPlacer extends LotDeZone {
	/** Le lot est à cet étage dans la base. */
	au_niveau: boolean;
	/** Déjà dessiné, sur ce niveau ou un autre. */
	place: boolean;
}

export interface AtelierNiveau {
	niveau: NiveauPlan;
	lots: LotAPlacer[];
	circulations: { id: number; libelle: string }[];
	/** `sur_le_dessin` : ce qu'on écrit sur la zone — « ESC » pour un escalier. */
	natures: { code: NatureZone; libelle: string; sur_le_dessin: string }[];
	signes: SigneChoix[];
}

export interface ZoneSaisie {
	nature: NatureZone;
	nom: string;
	points: PointsPlan;
	portes: PointsPlan;
	colonne: number | null;
	circulation_perimetre_id: number | null;
	lot_ids: number[];
}

export interface NiveauSaisi {
	/** La révision lue : le serveur refuse (409) si un autre a enregistré depuis. */
	revision: number;
	contours: PointsPlan[];
	orientations: OrientationsPlan;
	zones: ZoneSaisie[];
	signes: SigneSaisi[];
}

/** Un lot du découpage proposé, ou des lots réunis (#3932, `utils/plan/proposition.py`). */
export interface LotDuDecoupage {
	lot_ids: number[];
	nom: string;
	/** En m², sans balcon ni terrasse. */
	surface: number;
	/** L'écart aux tantièmes, en pour cent ; nul s'il ne se mesure pas. */
	ecart: number | null;
	/** L'écart sera une alerte des contrôles. */
	a_verifier: boolean;
	reserve: 'sans_tantiemes' | 'autre_niveau' | null;
}

export interface DecoupagePropose {
	/** Un couloir couché : une rangée au-dessus, une au-dessous. Debout : gauche et droite. */
	horizontal: boolean;
	couloir: boolean;
	/** Faux : les surfaces sont égales, aucune clé de charges ne couvre ces lots. */
	tantiemes: boolean;
	/** Faux : la place manque pour ces lots, rangés ainsi ; `zones` est vide. */
	tient: boolean;
	rangees: [LotDuDecoupage[], LotDuDecoupage[]];
	zones: ZoneSaisie[];
	/** Le rang, dans les zones envoyées, de celles que la proposition remplace. */
	remplacees: number[];
	/** Ce qui reste sans zone, en m². */
	surface_libre: number;
}

export type CodeAlertePlan =
	| 'lots_non_places'
	| 'ecart_tantiemes'
	| 'tantiemes_non_mesures'
	| 'place_loin'
	| 'colonne_decalee'
	| 'chevauchement'
	| 'hors_contour';

export interface AlertePlan {
	code: CodeAlertePlan;
	niveau_id: number | null;
	lieu: string;
	objets: string[];
	zones: number[];
	/** Des pour cent (`ecart_tantiemes`), des mètres (`place_loin`), des m² sinon. */
	mesure: number | null;
}

export interface ControlesPlan {
	alertes: AlertePlan[];
	lots_places: number;
	lots_total: number;
}

export const plan = {
	niveaux: () => api.get<NiveauResume[]>('/plan/niveaux'),
	/** Les photos d'un sous-sol ou d'une place (#3856) ; rend celles de la cible, après le geste. */
	retoucherPhotos: (geste: RetouchePhotos) => api.post<{ photos: string[] }>('/plan/photos', geste),
	mesNiveaux: () => api.get<NiveauATracer[]>('/plan/mes-niveaux'),
	niveau: (id: number) => api.get<NiveauPlan>(`/plan/niveaux/${id}`),
	atelier: (id: number) => api.get<AtelierNiveau>(`/plan/niveaux/${id}/atelier`),
	creerNiveau: (corps: { batiment_id: number | null; etage: number; copier_de: number | null }) =>
		api.post<NiveauResume>('/plan/niveaux', corps),
	enregistrerNiveau: (id: number, corps: NiveauSaisi) =>
		api.put<NiveauPlan>(`/plan/niveaux/${id}`, corps),
	/** Propose un découpage du dessin envoyé ; n'enregistre rien. Sans `rangees`, l'API range. */
	decouper: (
		id: number,
		corps: Pick<NiveauSaisi, 'contours' | 'zones'> & { rangees: [number[][], number[][]] | null },
	) => api.post<DecoupagePropose>(`/plan/niveaux/${id}/decoupage`, corps),
	supprimerNiveau: (id: number) => api.delete<void>(`/plan/niveaux/${id}`),
	reporterCage: (zoneId: number) => api.post<NiveauPlan>(`/plan/zones/${zoneId}/reporter`),
	controles: () => api.get<ControlesPlan>('/plan/controles'),
	lire: () => api.get<PlanResidence>('/plan'),
	parcelles: () => api.post<CandidatsPlan>('/plan/parcelles'),
	situer: (parcelles: string[]) => api.post<PlanResidence>('/plan/situer', { parcelles }),
	tourner: (angle: number) => api.put<PlanResidence>('/plan/angle', { angle }),
	rattacher: (contourId: number, batimentId: number | null) =>
		api.put<PlanResidence>(`/plan/contours/${contourId}`, { batiment_id: batimentId }),
};
