/*
 *  **Deux affaires liées, telles que l'API les sert** — partagé par les specs de la
 *  correction et de la fusion (`affaires-liees-correction`, `fusion-conciliation`,
 *  #3450). Écrit une fois : les deux copies divergeaient déjà, l'une sans le champ
 *  `close` que l'API sert avec chaque affaire (#2508).
 *
 *  AFFAIRE (60) est corrigée, la plus récente ; ANCIENNE (61) l'absorberait.
 */

export const ANCIENNE = {
	id: 61,
	numero: 'TK-A00061',
	titre: 'Tache au plafond du logement du dessous',
	statut: 'ouvert',
	//  L'état en clair est SERVI avec l'affaire liée (`statut_libelle`, #2633).
	statut_libelle: 'Ouvert',
	//  Plus ancienne que l'affaire corrigée : c'est elle qui absorbera.
	cree_le: '2026-09-10T08:00:00Z',
};

export const AFFAIRE = {
	id: 60,
	numero: 'TK-A00060',
	titre: 'Fuite sous l’évier du troisième',
	description: '<p>De l’eau coule sous l’évier.</p>',
	categorie: 'question',
	statut: 'en_cours',
	priorite: 'normale',
	auteur_id: 1,
	//  ✏️ Le crayon est SERVI (`peut_corriger`, #2633) : l'auteur le reçoit.
	peut_corriger: true,
	auteur_nom: 'CS Témoin',
	perimetre_cible: ['résidence'],
	public_cible: [],
	photos_urls: [],
	fichiers_urls: [],
	archivee: false,
	//  `close` est SERVI avec chaque affaire (#2508) : celle-ci est ouverte.
	close: false,
	natures: ['activite'],
	affaires_liees: [ANCIENNE],
	cree_le: '2026-09-20T10:00:00Z',
	mis_a_jour_le: '2026-09-20T10:00:00Z',
};
