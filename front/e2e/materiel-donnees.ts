/*
 *  Les fiches témoins d'Espace CS › Matériel & clés (#4362, #4415) et l'ouverture de l'onglet,
 *  API simulée : `materiel-cles.spec.ts` et `materiel-bandeaux.spec.ts` lisent les mêmes.
 */
import type { Locator, Page } from '@playwright/test';
import type { Detention, ObjetCommun } from '../src/lib/api';
import { attendreHydratation, simulerApi } from './aides';

export const ECRAN = '/espace-cs/materiel';

export function objet(id: number, ajouts: Partial<ObjetCommun> = {}): ObjetCommun {
	return {
		id,
		nature: 'cle',
		repere: `C-0${id}`,
		libelle: `Local technique ${id}`,
		quantite: 1,
		perdus: 0,
		disponibles: 1,
		etat: 'disponible',
		a_verifier: false,
		perimetre_cible: [],
		ouvre_libelle: '',
		rangement: 'Boîte à clés du local vélos',
		rangement_perimetre: [],
		rangement_lieu: '',
		en_panne: false,
		note: null,
		photos_urls: [],
		vu_le: null,
		vu_par_nom: null,
		archivee: false,
		cree_le: '2026-12-30T10:00:00',
		sorties: [],
		derniere: null,
		...ajouts,
	};
}

export const SORTIE: Detention = {
	id: 90,
	genre: 'compte',
	nom: 'CS TÉMOIN',
	fonction: null,
	telephone: null,
	courriel: null,
	moi: true,
	pris_le: '2026-12-30T10:00:00',
	retour_prevu: '2027-01-06',
	en_retard: false,
	rendu_le: null,
	perdu: false,
	saisi_par_nom: 'CS TÉMOIN',
	rendu_par_nom: null,
};

export const sortie = (o: ObjetCommun): ObjetCommun => ({
	...o,
	disponibles: 0,
	etat: 'sorti',
	sorties: [SORTIE],
});

/** L'onglet et ses fiches, courantes et archivées ; `reponses` pour ce qu'un geste rend. */
export async function ouvrir(
	page: Page,
	fiches: ObjetCommun[],
	{ ancre = '', reponses = {} as Record<string, unknown> } = {},
) {
	await simulerApi(page, (chemin) => {
		if (chemin in reponses) return reponses[chemin];
		if (chemin === '/api/materiel') return fiches.filter((o) => !o.archivee);
		if (chemin === '/api/materiel/archives') return fiches.filter((o) => o.archivee);
		return undefined;
	});
	await page.goto(ECRAN + ancre);
	await attendreHydratation(page);
}

const AJOUTER = 'Ajouter une clé ou un matériel';

/** Le formulaire d'une fiche neuve, ouvert. */
export async function ouvrirLAjout(page: Page): Promise<Locator> {
	await page.getByRole('button', { name: AJOUTER }).click();
	return page.getByRole('group', { name: AJOUTER });
}

/** Un matériel en saisie, son nom écrit ; l'ajout rendra `creee`. À appeler après `ouvrir`. */
export async function commencerUnMateriel(page: Page, creee: ObjetCommun) {
	await page.route('**/api/materiel', (route) =>
		route.request().method() === 'POST' ? route.fulfill({ json: creee }) : route.fallback(),
	);
	const formulaire = await ouvrirLAjout(page);
	await formulaire.getByRole('button', { name: /Matériel/ }).click();
	await formulaire.getByLabel(/^Nom/).fill(creee.libelle ?? '');
	return { formulaire, enregistrer: formulaire.getByRole('button', { name: 'Enregistrer' }) };
}

export const fiche = (page: Page, id: number) => page.locator(`#objet-${id}`);
