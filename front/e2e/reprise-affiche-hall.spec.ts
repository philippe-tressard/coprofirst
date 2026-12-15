/*
 *  **Reprendre une affiche de hall dans une affaire neuve : ce que la reprise
 *  remplit PART dans la charge** (#3512).
 *
 *  `appliquerReprise` vit dans `SectionsPropresTicket` depuis le découpage de
 *  `FormulaireTicket` (#3459) : ses écritures remontent au formulaire par des
 *  `bind:`, et seul le formulaire compose la charge. L'équivalence avec l'avant-
 *  découpage n'était établie que par lecture. Ce test part d'une PANNE, au
 *  périmètre par défaut et sans image, reprend l'affiche, et lit la requête : le
 *  titre, la description, le périmètre, les images et la catégorie (« Actualité »)
 *  doivent tous venir de la reprise. Chacun diffère de l'état de départ — un champ
 *  qui ne remonterait pas se verrait.
 */
import type { ActualitePrefill, AnnonceHall, Ticket } from '../src/lib/api/types';
import { enregistrer, ouvrirNouvelleAffaire } from './affaire-neuve';
import { expect, test } from './aides';

/** L'affiche proposée au sélecteur : ses champs à elle ne partent pas. */
const AFFICHE: AnnonceHall = {
	id: 41,
	titre: 'Coupure d’eau (affiche)',
	message: 'Texte de l’affiche, que la reprise ne recopie pas tel quel.',
	assiste_ia: false,
	apercu: '',
	perimetre_cible: ['bat:1'],
	perimetre_libelle: 'Bâtiment 1',
	perimetre_label: 'Bâtiment 1',
	format_demande: 'a4',
	format_effectif: 'a4',
	format_label: 'A4',
	images: ['/uploads/affiche-eau.jpg'],
	pdf_nom: 'affiche-eau.pdf',
	taille_octets: null,
	destinataires: [],
	envoye_le: '2026-12-10T09:30:00',
	archivee: false,
	archivee_manuellement: false,
	peut_archiver: true,
	peut_restaurer: false,
	peut_supprimer: false,
	ticket_id: null,
	cree_le: '2026-12-10T09:00:00',
	auteur_nom: 'CS Témoin',
};

/** Ce que le serveur rend pour la reprise — c'est CELA qui doit partir. */
const REPRISE: ActualitePrefill = {
	titre: 'Coupure d’eau jeudi matin',
	description: '<p>L’eau sera coupée de 9 h à 12 h au bâtiment 1.</p>',
	perimetre_cible: ['bat:1'],
	photos_urls: ['/uploads/affiche-eau.jpg'],
};

/** L'actualité créée, telle que le serveur la rend. */
const CREEE: Ticket = {
	urgente: false,
	categorie_libelle: 'Actualité',
	statut_libelle: 'Ouvert',
	suivi_actualite_libelle: '',
	close: false,
	colonne_kanban: null,
	nom_proprietaire: 'CS Témoin',
	nouveau: true,
	id: 9,
	numero: 'TK-124300',
	titre: REPRISE.titre,
	description: REPRISE.description,
	categorie: 'actualite',
	statut: 'ouvert',
	priorite: 'normale',
	auteur_id: 1,
	auteur_nom: 'CS Témoin',
	perimetre_cible: REPRISE.perimetre_cible,
	photos_urls: REPRISE.photos_urls,
	fichiers_urls: [],
	archivee: false,
	natures: ['actualite'],
	cree_le: '2026-12-14T10:00:00',
	mis_a_jour_le: '2026-12-14T10:00:00',
};

//  L'affiche est datée : la liste du sélecteur ne doit pas vieillir avec le calendrier.
test.beforeEach(async ({ page }) => {
	await page.clock.setFixedTime(new Date('2026-12-14T10:00:00+01:00'));
});

test('une affiche reprise dans une affaire neuve : titre, description, périmètre, images et catégorie partent', async ({
	page,
}) => {
	const { formulaire, envois } = await ouvrirNouvelleAffaire(
		page,
		/Ascenseur, chauffage, éclairage/,
		{
			creee: CREEE,
			reponses: (chemin) => {
				if (chemin === '/api/annonces-hall') return [AFFICHE];
				if (chemin === `/api/tickets/depuis-annonce-hall/${AFFICHE.id}`) return REPRISE;
				return undefined;
			},
		},
	);
	const titre = formulaire.getByRole('textbox', { name: /^Titre/ });
	//  Le point de départ : une panne, sans titre.
	await expect(titre).toHaveValue('');
	await formulaire
		.getByRole('combobox', { name: /Pré-remplir depuis une annonce de hall/ })
		.selectOption(String(AFFICHE.id));
	//  Ce que l'écran MONTRE avant d'envoyer : le titre repris, et le formulaire
	//  devenu celui d'une actualité.
	await expect(titre).toHaveValue(REPRISE.titre);
	await expect(page.getByRole('group', { name: 'Nouvelle actualité' })).toBeVisible();

	const charge = (await enregistrer(page, formulaire, envois)) as Record<string, unknown>;
	expect(charge).toMatchObject({
		titre: REPRISE.titre,
		categorie: 'actualite',
		perimetre_cible: REPRISE.perimetre_cible,
		photos_urls: REPRISE.photos_urls,
	});
	expect(String(charge.description)).toContain('L’eau sera coupée de 9 h à 12 h');
});
