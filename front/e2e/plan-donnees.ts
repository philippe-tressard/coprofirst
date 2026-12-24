//  La copropriété inventée des tests du plan des lots (#3931, #3992) : ses niveaux, leurs lots et
//  ce que l'API en sert. Partagée par la vue Plan (`plan-niveaux`) et l'éditeur
//  (`plan-editeur`) ; les réponses simulées ont le type du client (#3446).
import type { Page } from '@playwright/test';
import type {
	AtelierNiveau,
	ControlesPlan,
	NiveauPlan,
	NiveauResume,
	PlanResidence,
	PointsPlan,
	SchemaCoupe,
	SigneChoix,
	ZonePlan,
} from '../src/lib/api';
import { MEMBRE_CS } from './aides';
import { rect } from './plan-formes';

export const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

export function lot(id: number, numero: string) {
	return { id, numero, nom_du_lot: `Logement (lot ${800 + id})`, nature: 'logement' };
}

export function zone(id: number, points: PointsPlan, reste: Partial<ZonePlan>): ZonePlan {
	const [a, , c] = points;
	return {
		id,
		nature: 'lot',
		nom: '',
		teinte: 'logement',
		libelle: (reste.lots ?? []).map((l) => l.numero).join(' · '),
		centre: [(a[0] + c[0]) / 2, (a[1] + c[1]) / 2],
		points,
		portes: [],
		seuils: [],
		partagee: false,
		colonne: null,
		circulation_perimetre_id: null,
		lots: [],
		...reste,
	};
}

/** Un niveau de 24 × 12 m : deux logements au-dessus d'un couloir, rien au-dessous. */
export function niveau(
	id: number,
	etage: number,
	libelle: string,
	lots: [number, number],
): NiveauPlan {
	return {
		id,
		batiment_id: 1,
		batiment: 'Bât. 1 (D)',
		etage,
		libelle,
		lots,
		revision: 4,
		contours: [rect(0, 0, 24, 12)],
		orientations: { haut: 'Jardins', droite: '', bas: 'Rue Inventée', gauche: '' },
		cadre: [-2, -2, 28, 16],
		cadre_atelier: [-2, -2, 28, 16],
		entrees: [],
		legende: [
			{ teinte: 'logement', libelle: 'Logement' },
			{ teinte: 'commune', libelle: 'Partie commune' },
		],
		signes: [],
		legende_signes: [],
		portions: [],
		zones: [
			zone(id * 10 + 1, rect(0, 0, 12, 5), { lots: [lot(lots[0], `${lots[0]}`)] }),
			zone(id * 10 + 2, rect(12, 0, 12, 5), { lots: [lot(lots[1], `${lots[1]}`)] }),
			zone(id * 10 + 3, rect(0, 5, 24, 2), {
				nature: 'couloir',
				teinte: 'commune',
				libelle: 'Couloir',
			}),
		],
	};
}

export const ETAGE_2 = niveau(2, 2, '2ème étage', [21, 22]);
export const ETAGE_1 = niveau(1, 1, '1er étage', [11, 12]);
export const SIGNES: SigneChoix[] = [
	{ nature: 'extincteur', libelle: 'Extincteur', texte: '', oriente: false },
	{ nature: 'sortie_parking', libelle: 'Sortie du parking', texte: 'Sortie', oriente: true },
];
/** Un sous-sol commun aux bâtiments : un box, qui a une porte, une place ouverte, un local nommé,
 *  un extincteur et la sortie. */
export const SOUS_SOL: NiveauPlan = {
	...niveau(3, -2, 'SS 2', [31, 32]),
	batiment_id: null,
	batiment: 'Commun',
	legende: [
		{ teinte: 'box', libelle: 'Box' },
		{ teinte: 'parking', libelle: 'Parking' },
		{ teinte: 'local_technique', libelle: 'Local technique' },
	],
	signes: [
		{ nature: 'extincteur', point: [3, 7], angle: 0, libelle: 'Extincteur', texte: '' },
		{
			nature: 'sortie_parking',
			point: [20, 9],
			angle: 90,
			libelle: 'Sortie du parking',
			texte: 'Sortie',
		},
	],
	legende_signes: SIGNES,
	zones: [
		zone(31, rect(0, 0, 12, 5), {
			teinte: 'box',
			portes: [[6, 5]],
			seuils: [rect(5, 5, 2, 0).slice(0, 2)],
			lots: [lot(31, '31')],
		}),
		zone(32, rect(12, 0, 12, 5), { teinte: 'parking', lots: [lot(32, '32')] }),
		zone(33, rect(0, 9, 8, 3), {
			nature: 'local_technique',
			nom: 'Local vélos',
			teinte: 'local_technique',
			libelle: 'Local vélos',
		}),
	],
};
//  Comme l'API les range : du plus bas au plus haut, les niveaux communs après.
export const NIVEAUX: NiveauResume[] = [ETAGE_1, ETAGE_2, SOUS_SOL].map(
	({ id, batiment_id, batiment, etage, libelle, lots }) => ({
		id,
		batiment_id,
		batiment,
		etage,
		libelle,
		lots,
	}),
);

export const caseDe = (id: number) => ({
	id,
	numero: `${800 + id}`,
	numero_usage: `${id}`,
	nom_courant: null,
	nature: 'logement',
	libelle_nature: 'Logement',
	nom_du_lot: `Logement (lot ${800 + id})`,
	photos: [],
});
export const SCHEMA: SchemaCoupe = {
	batiments: [
		{
			id: 1,
			libelle: 'Bât. 1 (D)',
			niveaux: [
				{ etage: 2, libelle: '2ème étage', lots: [21, 22].map(caseDe) },
				{ etage: 1, libelle: '1er étage', lots: [11, 12, 13].map(caseDe) },
			],
		},
	],
	sous_sols: [],
	non_situes: [],
};

export const RESIDENCE: PlanResidence = {
	situe: true,
	adresse_lue: '1 rue Inventée 00001 Exempleville',
	angle: 0,
	lu_le: null,
	source: 'Sources : IGN',
	largeur: 30,
	hauteur: 20,
	parcelles: [rect(1, 1, 28, 18)],
	contours: [
		{
			id: 1,
			reference: 'BATIMENT_ESSAI_1',
			batiment_id: 1,
			libelle: 'Bât. 1 (D)',
			points: rect(3, 4, 24, 12),
			centre: [15, 10],
			surface: 288,
			rang: 1,
			notable: true,
		},
	],
	batiments: [{ id: 1, libelle: 'Bât. 1 (D)' }],
};

export const ATELIER: AtelierNiveau = {
	niveau: ETAGE_1,
	lots: [11, 12, 13].map((id) => ({ ...lot(id, `${id}`), au_niveau: true, place: id !== 13 })),
	circulations: [{ id: 5, libelle: 'Bât. 1 › Ascenseur' }],
	natures: [
		{ code: 'lot', libelle: 'Lot', sur_le_dessin: 'Lot' },
		{ code: 'balcon', libelle: 'Balcon', sur_le_dessin: 'Balcon' },
		{ code: 'escalier', libelle: 'Escalier', sur_le_dessin: 'ESC' },
		{ code: 'cage', libelle: 'Cage', sur_le_dessin: 'Cage' },
		{ code: 'couloir', libelle: 'Couloir', sur_le_dessin: 'Couloir' },
		{ code: 'local_technique', libelle: 'Local technique', sur_le_dessin: 'Local technique' },
	],
	signes: SIGNES,
};

export const CONTROLES: ControlesPlan = {
	alertes: [
		{
			code: 'ecart_tantiemes',
			niveau_id: 1,
			lieu: 'Bât. 1 (D), 1er étage',
			objets: ['Logement (lot 812)'],
			zones: [12],
			mesure: 22,
		},
	],
	lots_places: 4,
	lots_total: 5,
};

export function reponse(chemin: string): unknown {
	return {
		'/api/lots/schema-coupe': SCHEMA,
		'/api/plan': RESIDENCE,
		'/api/plan/niveaux': NIVEAUX,
		'/api/plan/niveaux/1': ETAGE_1,
		'/api/plan/niveaux/2': ETAGE_2,
		'/api/plan/niveaux/3': SOUS_SOL,
		'/api/plan/niveaux/1/atelier': ATELIER,
		'/api/plan/controles': CONTROLES,
	}[chemin];
}

export const pastille = (page: Page, nom: string) =>
	page.getByRole('button', { name: nom, exact: true });
