//  Le plan des lots à l'échelle (#3930, spec `plan-des-lots.md`) — `PlanResidence` et
//  `CandidatsPlan` (`api/app/utils/plan/lecture.py`), servis par `routers/plan.py`.
//
//  Les points arrivent PRÊTS À TRACER, en mètres : tournés de l'angle choisi, y vers le bas,
//  cadrés à partir de zéro. L'écran les pose dans un `viewBox` de `largeur × hauteur`, et
//  ne calcule rien.
import { api } from './client';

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

export const plan = {
	lire: () => api.get<PlanResidence>('/plan'),
	parcelles: () => api.post<CandidatsPlan>('/plan/parcelles'),
	situer: (parcelles: string[]) => api.post<PlanResidence>('/plan/situer', { parcelles }),
	tourner: (angle: number) => api.put<PlanResidence>('/plan/angle', { angle }),
	rattacher: (contourId: number, batimentId: number | null) =>
		api.put<PlanResidence>(`/plan/contours/${contourId}`, { batiment_id: batimentId }),
};
