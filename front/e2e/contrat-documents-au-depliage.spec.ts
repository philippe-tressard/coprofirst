/*
 *  **Les documents d'un contrat se lisent au dépliage de sa carte (#3483).**
 *
 *  L'onglet Contrats demandait `GET /documents?contrat_id=` pour CHAQUE contrat,
 *  courants et archivés, dès son ouverture — une lecture par carte, pour la
 *  seule capsule « 📄 N » des cartes repliées. Ce nombre est désormais servi
 *  avec le contrat (`nb_documents`, compté par l'API comme la liste le serait).
 *
 *  Ce que le test tient : à l'ouverture, aucune lecture des documents, et la
 *  capsule dit le nombre servi ; au dépliage, UNE lecture, celle du contrat
 *  déplié, et la liste s'affiche ; replier puis redéplier ne relit pas. Et la
 *  capsule suit la liste lue : un document retiré la fait baisser, comme avant.
 */
import type { Page } from '@playwright/test';
import type { Document } from '../src/lib/api/documents';
import type { ContratEntretien } from '../src/lib/api/prestataires';
import { expect, simulerApi, test } from './aides';

const contrat = (id: number, libelle: string, nb: number, archivee = false): ContratEntretien => ({
	id,
	copropriete_id: 1,
	perimetre_cible: ['résidence'],
	batiment_id: null,
	prestataire_id: 1,
	type_equipement: 'ascenseur',
	libelle,
	numero_contrat: null,
	date_debut: '2025-01-01',
	duree_initiale_valeur: null,
	duree_initiale_unite: null,
	frequence_type: null,
	frequence_valeur: null,
	prochaine_visite: null,
	actif: !archivee,
	archivee,
	notes: null,
	document_id: null,
	resilie_le: null,
	remplace_par_id: null,
	resilie: false,
	remplace_par: null,
	remplace: [],
	date_fin: null,
	reconduit: false,
	echu: false,
	synthese_disponible: false,
	date_preavis: null,
	urgence_echeance: null,
	en_retard: false,
	frequence_libelle: '',
	equipement_effectif: 'ascenseur',
	nb_documents: nb,
});
const COURANTS = [contrat(11, 'Ascenseur', 2), contrat(12, 'Ascenseur B', 0)];
const ARCHIVES = [contrat(20, 'Ancien ascenseur', 1, true)];

const document = (id: number, titre: string, contratId = 11): Document => ({
	id,
	titre,
	description: '',
	fichier_nom: `${titre}.pdf`,
	taille_octets: 100,
	mime_type: 'application/pdf',
	categorie_id: null,
	contrat_id: contratId,
	ticket_id: null,
	evenement_id: null,
	document_parent_id: null,
	diagnostic_rapport_id: null,
	regle_residence_id: null,
	perimetre: 'résidence',
	batiment_id: null,
	publie_le: '2025-01-02T10:00:00',
	annee: null,
	date_ag: null,
	date_document: null,
	batiments_ids_json: null,
	perimetre_cible: null,
	perimetre_libelle: '',
});

/** Ouvre l'onglet et rend les `contrat_id` de chaque lecture des documents. */
async function ouvrir(page: Page): Promise<string[]> {
	const lus: string[] = [];
	const retires = new Set<number>();
	page.on('request', (r) => {
		const retrait = /\/api\/documents\/(\d+)$/.exec(new URL(r.url()).pathname);
		if (r.method() === 'DELETE' && retrait) retires.add(Number(retrait[1]));
	});
	await simulerApi(page, (chemin, adresse) => {
		if (chemin === '/api/prestataires')
			return [
				{ id: 1, nom: 'Otis', specialite: 'ascenseur', type_prestataire: 'maintenance_depannage' },
			];
		if (chemin === '/api/prestataires/contrats') return COURANTS;
		if (chemin === '/api/prestataires/contrats/archives') return ARCHIVES;
		if (chemin === '/api/documents') {
			const id = new URL(adresse).searchParams.get('contrat_id');
			if (id) lus.push(id);
			//  Autant de documents que le nombre servi : l'état d'avant, qui les
			//  lisait tous, affiche les mêmes capsules — seules les lectures diffèrent.
			if (id === '11')
				return [document(1, 'Contrat signé'), document(2, 'Avenant')].filter(
					(d) => !retires.has(d.id),
				);
			if (id === '20') return [document(3, 'Ancien contrat', 20)];
			return [];
		}
	});
	await page.goto('/prestataires/contrats');
	return lus;
}

test('l’ouverture de l’onglet ne lit aucun document ; le dépliage lit le sien', async ({
	page,
}) => {
	const lus = await ouvrir(page);
	const carte = page.locator('#contrat-11');
	const titre = carte.getByRole('button', { name: 'Ascenseur', exact: true });
	//  Cas zéro : la carte est là, et sa capsule dit le nombre SERVI.
	await expect(carte.locator('.badge', { hasText: '📄' })).toHaveText('📄 2');
	await expect(page.locator('#contrat-12 .badge', { hasText: '📄' })).toHaveText('📄 0');
	//  Les archives sont arrivées : l'ancien chemin les aurait lues aussi.
	await page.getByRole('button', { name: /Archives/ }).click();
	await expect(page.locator('#contrat-20 .badge', { hasText: '📄' })).toHaveText('📄 1');
	expect(lus).toEqual([]);

	await titre.click();
	await expect(carte).toHaveClass(/expanded/);
	await expect(carte.getByText('Avenant')).toBeVisible();
	await expect(carte.getByText('Documents (2)')).toBeVisible();
	expect(lus).toEqual(['11']);

	//  Replier puis redéplier ne relit pas la liste.
	await titre.click();
	await expect(carte).not.toHaveClass(/expanded/);
	await titre.click();
	await expect(carte.getByText('Avenant')).toBeVisible();
	expect(lus).toEqual(['11']);

	//  Un document retiré : la capsule et le titre suivent la liste relue, pas le
	//  nombre servi à l'ouverture.
	await carte.getByRole('button', { name: 'Retirer Avenant' }).click();
	await page.getByRole('dialog').getByRole('button', { name: 'Supprimer' }).click();
	await expect(carte.getByText('Avenant')).toHaveCount(0);
	await expect(carte.locator('.badge', { hasText: '📄' })).toHaveText('📄 1');
	await expect(carte.getByText('Documents (1)')).toBeVisible();
});
