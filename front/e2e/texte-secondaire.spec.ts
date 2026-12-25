/*
 *  **Un texte secondaire se lit aussi** (#4042, suite de #4040).
 *
 *  L'onglet d'un service coupé, le tiret d'une page hors menu, le sous-texte d'une
 *  pastille, « — facultatif », un message interne, un canal qui ne partira pas, la fin
 *  d'un contrat hors de l'année et le crayon d'une catégorie de la FAQ pâlissaient par
 *  `opacity`, jusqu'à 1,8:1. Chacun garde sa marque sans la couleur ; la mesure périmée
 *  du découpage se tient dans `plan-decoupage.spec.ts`.
 */
import type { Page } from '@playwright/test';
import type {
	ApercuDiffusion,
	ReleveRenouvellements,
	ServiceCopropriete,
	TicketMessage,
} from '../src/lib/api';
import type { Perimetre } from '../src/lib/perimetres';
import { expect } from './aides';
import { noeud } from './perimetres-temoins';
import { type Cas, dit, mesurerDansLesDeuxThemes } from './texte-attenue-aides';

const WHATSAPP_COUPE: ServiceCopropriete = {
	code: 'diffusion',
	libelle: 'WhatsApp',
	description: 'Ce que fait le service.',
	perte: 'Ce qu’on perd en le coupant.',
	plafond: '',
	onglet: 'whatsapp',
	onglet_dedie: true,
	icone: 'whatsapp',
	coupable: true,
	cle_actif: 'whatsapp_enabled',
	etat: 'coupe',
	manque: [],
	autorise: true,
	refus: '',
};

const ARBRE: Perimetre[] = [
	noeud({ id: 1, code: 'résidence', libelle: 'Résidence', portee_globale: true, par_defaut: true }),
	noeud({ id: 2, code: 'bat:1', libelle: 'Bâtiment 1', batiment_id: 1 }),
	noeud({ id: 3, code: 'bat:1/jardin', libelle: 'Jardin', parent: 'bat:1' }),
];

const AFFAIRE = {
	id: 7,
	numero: 'TK-109008',
	titre: 'Portillon bloqué',
	description: 'Le portillon du parking ne se referme plus.',
	categorie: 'etude_travaux',
	statut: 'en_cours',
	priorite: 'normale',
	auteur_id: 2,
	auteur_nom: 'Alice DURAND',
	cree_le: '2026-09-29T10:00:00',
	mis_a_jour_le: '2026-09-29T10:00:00',
	perimetre_cible: [],
	photos_urls: [],
	fichiers_urls: [],
};

const INTERNE: TicketMessage = {
	id: 80,
	contenu: '<p>Devis attendu, voir <a href="/prestataires">le prestataire</a>.</p>',
	interne: true,
	auteur_id: 2,
	auteur_nom: 'Alice DURAND',
	est_auteur: false,
	cree_le: '2026-09-30T01:00:00',
	fichiers_urls: [],
};

const NE_PART_PAS: ApercuDiffusion = {
	canaux: [
		{
			canal: 'email',
			actif: false,
			inactif_motif: 'Aucun destinataire joignable.',
			destinataires: [],
			ecartes: [{ qui: 'Paul MARTIN', motif: 'pas d’adresse renseignée' }],
			sujet: 'Affaire — Fuite',
			corps_html: '<p>Fuite</p>',
			ampute: false,
			avec_photo: false,
		},
	],
	attribues_a_la_creation: [],
};

const RELEVE = {
	annee: 2031,
	preavis_mois: 3,
	compteurs: { contrats_en_preavis: 1, echeances_contrats_annee: 0, audits_a_planifier: 0 },
	contrats: [
		{
			id: 1,
			copropriete_id: 1,
			prestataire_id: 7,
			prestataire_nom: 'Ascenseurs Durand',
			note_moyenne: 2,
			nb_notations: 3,
			type_equipement: 'ascenseur',
			libelle: 'Entretien ascenseur',
			date_debut: '2031-01-01',
			date_fin: '2032-02-01',
			date_preavis: '2031-11-01',
			urgence_echeance: 'preavis',
			reconduit: false,
			echu: false,
			actif: true,
			echeance_dans_l_annee: true,
		},
	],
	diagnostics: [],
} as unknown as ReleveRenouvellements;

const QUESTION = {
	id: 1,
	categorie: 'Général',
	categorie_libelle: 'Général',
	question: 'Première question',
	reponse: '<p>a</p>',
	ordre: 0,
	actif: true,
};

async function nouveauDossier(page: Page) {
	await page.getByRole('button', { name: /Nouveau dossier/ }).click();
	await page
		.getByText(/Ascenseur, chauffage, éclairage/)
		.first()
		.click();
}

/** Nomme le premier élément du sélecteur : le relevé n'en mesure qu'un. */
const temoin = (page: Page, selecteur: string) =>
	page
		.locator(selecteur)
		.first()
		.evaluate((e) => e.setAttribute('data-temoin', ''));

const CAS: Cas[] = [
	{
		quoi: 'l’onglet d’un service coupé',
		adresse: '/admin?onglet=services',
		api: { '/api/config/services': [WHATSAPP_COUPE] },
		portee: 'a.tab-btn:has(.badge)',
		marque: (page) =>
			expect(
				page.locator('a.tab-btn:has(.badge)').getByText('Coupé', { exact: true }),
			).toBeVisible(),
	},
	{
		quoi: 'le tiret d’une page hors menu',
		adresse: '/admin?onglet=pages',
		api: {},
		ouvrir: (page) => temoin(page, '.hors-menu'),
		portee: '[data-temoin]',
		marque: dit('[data-temoin]', '—'),
	},
	{
		quoi: 'le sous-texte d’une pastille non retenue',
		adresse: '/tickets',
		api: {},
		ouvrir: async (page) => {
			await nouveauDossier(page);
			await temoin(page, '.pastille:not(.active) .pastille-detail');
		},
		portee: '[data-temoin]',
		marque: (page) =>
			expect(page.locator('.pastille.active .pastille-detail')).toContainText('Ascenseur'),
	},
	{
		quoi: 'le sous-texte d’une pastille retenue',
		adresse: '/tickets',
		api: {},
		ouvrir: nouveauDossier,
		portee: '.pastille.active:has(.pastille-detail)',
		marque: dit('.pastille.active .pastille-detail', 'Ascenseur'),
	},
	{
		quoi: '« facultatif » d’une rangée de périmètres',
		adresse: '/tickets',
		api: { '/api/perimetres': ARBRE },
		ouvrir: async (page) => {
			await nouveauDossier(page);
			await page.getByRole('button', { name: /^Bâtiment 1/ }).click();
		},
		portee: '.perimetre-precision',
		marque: dit('.perimetre-precision', /Préciser dans Bâtiment 1\s+—\sfacultatif/),
	},
	{
		quoi: 'un message interne',
		adresse: '/tickets/7',
		api: { '/api/tickets/7': AFFAIRE, '/api/tickets/7/messages': [INTERNE] },
		portee: '.message-bubble.interne',
		marque: dit('.message-bubble.interne .badge', 'interne'),
	},
	{
		quoi: 'un canal qui ne partira pas',
		adresse: '/tickets',
		api: { '/api/tickets/apercu-diffusion': NE_PART_PAS },
		ouvrir: async (page) => {
			await nouveauDossier(page);
			await page.getByLabel(/Titre/).first().fill('Fuite au sous-sol');
			await page
				.getByLabel(/Description/)
				.first()
				.fill('Une fuite sous la colonne.');
			await page
				.getByRole('button', { name: /^Créer|^Enregistrer|^Signaler/ })
				.first()
				.click();
		},
		portee: '.apercu-canal-inactif',
		marque: dit('.apercu-canal-inactif', 'Ne partira pas'),
	},
	{
		quoi: 'la fin d’un contrat hors de l’année',
		adresse: '/espace-cs/reporting?vue=renouvellements',
		api: { '/api/reporting/renouvellements': RELEVE },
		//  L'étiquette pend SOUS sa barre, sur la carte : le relevé, qui remonte les
		//  parents, lirait le rouge de la barre et le dégradé de la piste.
		ouvrir: (page) =>
			page.locator('.marqueur-fin').evaluate((e) => {
				e.style.background = 'var(--color-bg)';
			}),
		portee: '.marqueur-fin',
		marque: dit('.marqueur-fin', '2032'),
	},
	{
		quoi: 'le crayon d’une catégorie de la FAQ',
		adresse: '/faq',
		api: {
			'/api/faq/all': [QUESTION],
			'/api/faq': [QUESTION],
			'/api/faq/gestes': { peut_rediger: true },
		},
		//  Le relevé lit du TEXTE : une lettre posée dans le bouton prend son encre et son
		//  opacité, celles du trait de l'icône.
		ouvrir: (page) => page.locator('.btn-edit-cat').evaluate((b) => b.append('x')),
		portee: '.btn-edit-cat',
		marque: (page) =>
			expect(page.locator('.btn-edit-cat')).toHaveAccessibleName('Renommer la catégorie'),
	},
];

mesurerDansLesDeuxThemes(CAS);
