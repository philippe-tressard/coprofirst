/*
 *  L'annuaire de l'espace CS, API simulée : ce que le serveur rend, ce que l'écran lui
 *  envoie, et les gestes que partagent `annuaire-espace-cs.spec.ts` et
 *  `annuaire-lien-inscrit.spec.ts`.
 */
import type { Locator, Page } from '@playwright/test';
import type { Rapprochement } from '#lib/api/index.ts';
import { attendreHydratation, expect, simulerApi } from './aides';
import { sectionAnnuaire } from './sections';
import { nomServi } from './noms-servis';

export const CS = {
	ag_annee: 2025,
	ag_date: '2025-06-12',
	whatsapp_url: '',
	//  La forme RÉELLE de `membres_du_conseil(pour_administration=True)` —
	//  identifiant compris : c'est lui qui fait réconcilier le PUT (#1680).
	membres: [
		{
			id: 31,
			genre: 'Mme',
			prenom: 'Anne',
			nom: 'Durand',
			nom_affiche: nomServi({ prenom: 'Anne', nom: 'Durand' }),
			batiment_id: 2,
			batiment_nom: '2',
			etage: 3,
			est_gestionnaire_site: false,
			est_president: true,
			photo_url: null,
			ordre: 0,
			user_id: null,
		},
	],
};
export const SYNDIC = {
	nom_syndic: 'Cabinet Exemple',
	nom_syndic_source: 'saisie',
	membres: [
		{
			genre: 'M.',
			prenom: 'Paul',
			nom: 'Martin',
			nom_affiche: nomServi({ prenom: 'Paul', nom: 'Martin' }),
			fonction: 'Gestionnaire',
			telephone: '0102030405',
			est_principal: true,
		},
	],
};
//  Ce que le serveur rapproche (`Rapprochement`) : le logement de « Bernard », au
//  1er étage du bâtiment 4 ; et l'inscrit 42 pour « Jean Bernard » seulement (#4368).
//  L'étage en clair est SERVI (`etage_libelle`, #2633) : l'écran le lit.
const RAPPROCHE: Rapprochement = {
	user_id: 42,
	batiment_id: 4,
	batiment_nom: '4',
	etage: 1,
	etage_libelle: '1er étage',
	inscrit_nom_affiche: nomServi({ prenom: 'Jean', nom: 'Bernard' }),
	lien_a_revoir: false,
};
export const RIEN: Rapprochement = {
	user_id: null,
	batiment_id: null,
	batiment_nom: null,
	etage: null,
	etage_libelle: '',
	inscrit_nom_affiche: null,
	lien_a_revoir: false,
};

export function rapproche(p: URLSearchParams): Rapprochement {
	const lie = p.get('nom') === 'Bernard' && p.get('prenom') === 'Jean';
	const loge = p.get('nom') === 'Bernard' && p.get('localiser') === 'true';
	return {
		...(loge ? RAPPROCHE : RIEN),
		user_id: lie ? RAPPROCHE.user_id : null,
		inscrit_nom_affiche: lie ? RAPPROCHE.inscrit_nom_affiche : null,
		//  La règle du serveur, pour le seul compte lié de ces essais (`LIEE`).
		lien_a_revoir:
			p.get('user_id') === '7' && p.get('nom') !== 'Durand' && p.get('prenom') !== 'Anne',
	};
}

//  Ce que l'écran envoie, tel que les assertions le lisent.
export type Envoi = {
	chemin: string;
	corps: {
		membres: { id?: number; nom: string; user_id?: number | null; lien_retire?: boolean }[];
	};
};

/** Enregistre la section, et attend l'unique envoi qui en part. */
export async function enregistrer(section: Locator, envois: Envoi[]): Promise<void> {
	await section.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect.poll(() => envois.length).toBe(1);
}

export async function ouvrir(
	page: Page,
	syndic: typeof SYNDIC = SYNDIC,
	conseil: object = CS,
): Promise<Envoi[]> {
	const envois: Envoi[] = [];
	page.on('request', (r) => {
		const chemin = new URL(r.url()).pathname;
		if (r.method() === 'PUT' && chemin.startsWith('/api/'))
			envois.push({ chemin, corps: r.postDataJSON() });
	});
	await simulerApi(page, (chemin, adresse) => {
		if (chemin === '/api/admin/annuaire/cs') return conseil;
		if (chemin === '/api/admin/annuaire/syndic') return syndic;
		if (chemin === '/api/admin/annuaire/rapprochement')
			return rapproche(new URL(adresse).searchParams);
		if (chemin === '/api/auth/batiments') return [{ id: 4, numero: '4' }];
	});
	await page.goto('/espace-cs/annuaire');
	await attendreHydratation(page);
	return envois;
}

/** Les deux champs du nom de la fiche ouverte, et ce qu'elle dit du lien. */
export const ficheOuverte = (section: Locator) => ({
	prenom: section.getByPlaceholder('Prénom', { exact: true }),
	nom: section.getByPlaceholder('NOM', { exact: true }),
	lie: section.getByText(/🔗 Inscrit lié/),
	personne: section.getByText(/Aucun inscrit lié/),
	delier: section.getByRole('button', { name: 'Délier' }),
});

/** « + Nouveau membre CS », et ses deux champs du nom. */
export async function nouveauMembre(page: Page) {
	const conseil = sectionAnnuaire(page, 'Conseil Syndical');
	await conseil.getByRole('button', { name: /Nouveau membre CS/ }).click();
	return { conseil, ...ficheOuverte(conseil) };
}
