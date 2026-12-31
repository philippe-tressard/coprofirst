/*
 *  « Ma résidence » › Fiche, une fiche inventée dans chaque rubrique — partagé par
 *  `gouttiere-fiches-residence` et `pliages-ecrans`.
 */
import type { Page, Request } from '@playwright/test';
import { attendreHydratation, simulerApi } from './aides';

interface Options {
	adresse?: string;
	reponses?: (chemin: string) => unknown;
}

const CATEGORIES = [
	{ id: 11, code: 'plan_residence', nom: 'Plans' },
	{ id: 12, code: 'reglement_copropriete', nom: 'Règlement' },
	{ id: 13, code: 'pv_ag', nom: 'PV d’AG' },
];

const DEPOT = '2026-10-05T09:00:00';

function document(id: number, categorie: number, titre: string, champs: object = {}) {
	return {
		id,
		titre,
		description: '',
		fichier_nom: `${titre}.pdf`,
		mime_type: 'application/pdf',
		categorie_id: categorie,
		perimetre: 'résidence',
		publie_le: DEPOT,
		annee: null,
		date_ag: null,
		date_document: null,
		perimetre_cible: [],
		perimetre_libelle: '',
		...champs,
	};
}

//  Par CODE de catégorie : l'écran demande ses rubriques ainsi (#1841).
const PAR_CATEGORIE: Record<string, object[]> = {
	plan_residence: [document(1, 11, 'Plan de masse')],
	reglement_copropriete: [document(2, 12, 'Règlement de 1998', { date_document: '1998-03-12' })],
	pv_ag: [document(3, 13, 'PV AG 2025', { annee: 2025, date_ag: '2025-06-12' })],
};

const DIAGNOSTICS = [
	{
		id: 7,
		code: 'amiante',
		nom: 'Amiante',
		texte_legislatif: 'article R1334-14 du code de la santé publique.',
		frequence: '10 ans',
		ordre: 1,
		non_applicable: false,
		rapports: [
			{ id: 71, titre: 'Repérage 2019', date_rapport: '2019-04-02', publie_le: DEPOT },
			{ id: 72, titre: 'Repérage 2024', date_rapport: '2024-09-18', publie_le: DEPOT },
		].map((r) => ({
			...r,
			diagnostic_type_id: 7,
			fichier_nom: 'amiante.pdf',
			taille_octets: 10,
			mime_type: 'application/pdf',
			synthese: null,
		})),
	},
];

/**
 *  La Fiche ouverte sur `adresse`, une fiche dans chaque rubrique ; rend les dépôts envoyés.
 *  `reponses` passe devant (un `undefined` laisse la réponse d'ici).
 */
export async function residence(
	page: Page,
	{ adresse = '/residence', reponses = () => undefined }: Options = {},
): Promise<Request[]> {
	const depots: Request[] = [];
	await simulerApi(page, (chemin) => {
		const propre = reponses(chemin);
		if (propre !== undefined) return propre;
		if (chemin === '/api/documents/categories') return CATEGORIES;
		if (chemin === '/api/copropriete') return { id: 1, nom: 'Résidence témoin' };
		if (chemin === '/api/regles-residence')
			return [{ id: 5, titre: 'Couleur des volets', contenu: '', ordre: 1 }];
		if (chemin === '/api/diagnostics/types') return DIAGNOSTICS;
	});
	//  Enregistrée APRÈS `simulerApi` : Playwright essaie d'abord la dernière route.
	await page.route(
		(url) => url.pathname === '/api/documents',
		(route) => {
			const requete = route.request();
			if (requete.method() === 'POST') {
				depots.push(requete);
				return route.fulfill({ json: document(900, 12, 'Déposé') });
			}
			const categorie = new URL(requete.url()).searchParams.get('categorie') ?? '';
			return route.fulfill({ json: PAR_CATEGORIE[categorie] ?? [] });
		},
	);
	await page.goto(adresse);
	await attendreHydratation(page);
	return depots;
}
