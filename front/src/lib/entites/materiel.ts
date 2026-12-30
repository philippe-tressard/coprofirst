/**
 * La CLÉ et le MATÉRIEL de la copropriété, déclarés une fois (#4362) — la clé du toit, le
 * trousseau du local technique, la tondeuse : ce que le conseil garde, prête et doit
 * pouvoir retrouver.
 *
 * Une seule entité pour les deux : mêmes champs, mêmes gestes (je prends, je rends, confier,
 * perdu), mêmes droits. Seul « ce qu'elle ouvre » n'appartient qu'à la clé.
 *
 * Ce n'est ni un badge (`ACCES` : il appartient à un lot), ni un équipement (`EQUIPEMENT` :
 * ce sur quoi l'on intervient).
 *
 * ## Les correspondances
 *
 * | Section du cadre | À l'écran | Pourquoi elle |
 * |---|---|---|
 * | Titre | Nom | ce qui l'identifie : « Toit du bâtiment 2 », « Tondeuse » |
 * | Nature | Type | clé ou matériel : ce que l'objet EST |
 * | Suivi | Rangement | où il se trouve quand personne ne l'a, combien, sous quel repère |
 * | Périmètre | Ce qu'elle ouvre | une clé ouvre des lieux, comme un badge |
 *
 * ## Qui consomme cette déclaration
 *
 *   • `materiel/ChampsObjet.svelte` — la saisie (`sectionPresente`, `pliageDe`)
 *   • `materiel/CarteObjet.svelte`, `materiel/OngletMateriel.svelte` — les libellés
 */

import type { EntiteDeclaree } from './types';

export const MATERIEL: EntiteDeclaree = {
	id: 'materiel',
	libelle: 'Clé ou matériel',
	libelleNouveau: 'Ajouter une clé ou un matériel',
	libelleModifier: 'Corriger la fiche',
	sections: [
		{
			id: 'titre',
			objet: 'Le nom par lequel on le cherche',
			requis: true,
			titreEcran: ['Nom'],
		},
		{
			id: 'nature',
			objet: 'Clé ou matériel',
			requis: true,
			titreEcran: ['Type'],
			absente: {
				edition: {
					motif: 'geste',
					explication:
						'Une clé ne devient pas un matériel : le repère de son étiquette dit déjà ' +
						'lequel des deux. Une saisie fautive s’archive et se refait.',
				},
			},
		},
		{
			id: 'equipement',
			sansObjet:
				'Une clé ouvre des lieux, une tondeuse se range : ni l’une ni l’autre n’est un ' +
				'équipement sur lequel on intervient.',
		},
		{
			id: 'suivi',
			objet: 'Où il se range · combien d’exemplaires · le repère de l’étiquette',
			requis: true,
			titreEcran: ['Rangement'],
		},
		{
			id: 'quand',
			sansObjet: 'Les dates sont celles des sorties : elles se posent par les gestes de la carte.',
		},
		{
			id: 'intervenant',
			sansObjet: 'Qui l’a en main se dit par « Confier à… », sur la carte, jamais dans la fiche.',
		},
		{
			id: 'perimetre',
			objet: 'Ce que la clé ouvre — une clé seulement',
			titreEcran: ['Ce qu’elle ouvre'],
			pliee: true,
		},
		{
			id: 'description',
			objet: 'Texte libre — la marque, le mode d’emploi, ce qu’il faut savoir',
			titreEcran: ['Note'],
			pliee: true,
		},
		{
			id: 'pieces_jointes',
			objet: 'Photos',
			titreEcran: ['Photos'],
			pliee: true,
		},
		{
			id: 'affaires_liees',
			sansObjet: 'Une panne ouvre un dossier depuis la carte ; la fiche n’en porte pas la liste.',
		},
		{
			id: 'au_nom_de',
			sansObjet: 'L’objet appartient à la copropriété : il n’est saisi pour personne.',
		},
		{
			id: 'destinataires',
			requis: true,
			sansObjet:
				'Le conseil syndical et l’administration, et eux seuls : c’est la route qui en ' +
				'décide, pas la saisie.',
		},
		{
			id: 'mise_en_avant',
			sansObjet: 'La liste se lit par filtre : rien ne s’y met en avant.',
		},
		{
			id: 'diffusion',
			sansObjet:
				'Rien ne s’annonce : où se range une clé et qui l’a ne sortent pas du conseil ' +
				'syndical. Qui reçoit un objet est prévenu dans l’application, d’office.',
		},
	],
};
