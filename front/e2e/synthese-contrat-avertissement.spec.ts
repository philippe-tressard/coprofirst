/*
 *  **La description d'un contrat se lit par le conseil : l'administrateur en est averti.**
 *
 *  Décision du 14/12/2026 : on avertit, on n'interdit pas. Quand la synthèse ✨ proposée
 *  s'appuie sur un document que le conseil ne lit pas, ou le nomme, le SERVEUR le dit
 *  (`s_appuie_sur_reserve`, `document_visible` vue par un lecteur du conseil) ; l'écran
 *  demande confirmation AVANT d'enregistrer la description (le champ `notes`) —
 *  « Modifier » ramène au formulaire sans rien envoyer, « Confirmer » enregistre. Sans
 *  ce signal, rien ne change ; et il ne suit pas la correction vers une création.
 *
 *  Le test rend la vraie liste des contrats, API simulée, modèle compris : c'est l'écran
 *  qui décide de demander, et aucun test de l'API ne le voit.
 */
import type { Page, Request } from '@playwright/test';
import type { ContratEntretien, SyntheseProposee } from '../src/lib/api/prestataires';
import { expect, MEMBRE_CS, simulerApi, test } from './aides';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };
const OTIS = { id: 1, nom: 'Otis', specialite: 'ascenseur', actif: true, archivee: false };
const CONTRAT: ContratEntretien = {
	id: 11,
	copropriete_id: 1,
	perimetre_cible: ['résidence'],
	batiment_id: null,
	prestataire_id: 1,
	type_equipement: 'ascenseur',
	libelle: 'Ascenseur',
	numero_contrat: null,
	date_debut: '2025-01-01',
	duree_initiale_valeur: null,
	duree_initiale_unite: null,
	frequence_type: null,
	frequence_valeur: null,
	prochaine_visite: null,
	actif: true,
	archivee: false,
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
	synthese_disponible: true,
	nb_documents: 0, //  aucun document servi par cette simulation
	date_preavis: null,
	urgence_echeance: null,
	en_retard: false,
	frequence_libelle: '',
	equipement_effectif: 'ascenseur',
};
const TEXTE = '<p>Synthèse proposée par le modèle.</p>';

/** La liste des contrats, ouverte par l'administrateur ; `reserve` : ce que dit le serveur. */
async function proposerSynthese(page: Page, reserve: boolean) {
	const synthese: SyntheseProposee = { synthese: TEXTE, s_appuie_sur_reserve: reserve };
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin === '/api/prestataires') return [OTIS];
		if (chemin === '/api/prestataires/contrats') return [CONTRAT];
		if (chemin === '/api/prestataires/contrats/11/synthese') return synthese;
		if (chemin === '/api/prestataires/contrats/11') return CONTRAT;
	});
	await page.goto('/prestataires/contrats');
	const carte = page.locator('#contrat-11');
	await carte.getByRole('button', { name: 'Proposer une synthèse de ce contrat' }).click();
	const enregistrer = carte.getByRole('button', { name: 'Enregistrer' });
	await expect(enregistrer).toBeVisible(); //  cas zéro : la correction s'est ouverte
	return { carte, enregistrer };
}

const estEnregistrement = (r: Request) =>
	r.method() === 'PATCH' && new URL(r.url()).pathname === '/api/prestataires/contrats/11';

test('une synthèse appuyée sur un document que le conseil ne lit pas avertit avant d’enregistrer', async ({
	page,
}) => {
	const { carte, enregistrer } = await proposerSynthese(page, true);
	const envoyes: Request[] = [];
	page.on('request', (r) => estEnregistrement(r) && envoyes.push(r));

	await enregistrer.click();
	const boite = page.getByRole('dialog');
	await expect(boite).toContainText('lisible par le conseil syndical');

	//  « Modifier » : retour au formulaire, rien n'est parti.
	await boite.getByRole('button', { name: 'Modifier' }).click();
	await expect(boite).toHaveCount(0);
	await expect(enregistrer).toBeVisible();
	await expect.poll(() => envoyes.length).toBe(0);

	//  « Confirmer » : les notes partent, synthèse comprise.
	await enregistrer.click();
	const requete = page.waitForRequest(estEnregistrement);
	await page.getByRole('dialog').getByRole('button', { name: 'Confirmer' }).click();
	expect((await requete).postDataJSON().notes).toBe(TEXTE);
	await expect(carte.getByRole('button', { name: 'Enregistrer' })).toHaveCount(0);
});

test('après une synthèse réservée, un nouveau contrat s’enregistre sans avertissement', async ({
	page,
}) => {
	await proposerSynthese(page, true);
	await page.getByRole('button', { name: /Nouveau contrat/ }).click();
	//  La correction se referme : seul le formulaire de création reste ouvert.
	await page.getByLabel('Titre').fill('Portail');
	await page.locator('select[id$="-prestataire"]').selectOption('1');
	const requete = page.waitForRequest(
		(r) => r.method() === 'POST' && new URL(r.url()).pathname === '/api/prestataires/contrats',
	);
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await requete;
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('sans document réservé, la synthèse s’enregistre sans avertissement', async ({ page }) => {
	const { enregistrer } = await proposerSynthese(page, false);
	const requete = page.waitForRequest(estEnregistrement);
	await enregistrer.click();
	expect((await requete).postDataJSON().notes).toBe(TEXTE);
	await expect(page.getByRole('dialog')).toHaveCount(0);
});
