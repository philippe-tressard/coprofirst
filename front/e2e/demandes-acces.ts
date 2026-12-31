/*
 *  Une demande de badge ou de télécommande et le stock, tels que l'API les sert (#4370) — les
 *  témoins des specs du traitement et des écrans qui en montrent la file.
 *
 *  Personnes, lots et codes fictifs.
 */
import type {
	ApercuCanal,
	ConditionsDemande,
	DemandeDetail,
	DemandeLigne,
	DemandeSuivie,
	LigneStock,
	ReglagesBadges,
	StockBadges,
} from '../src/lib/api';

export const STOCK_VIDE: StockBadges = {
	lignes: [],
	total_vigik: 0,
	a_initialiser: false,
	dernier_envoi_le: null,
};

export const REGLAGES_BADGES_TEMOINS: ReglagesBadges = {
	prix_vigik_centimes: null,
	prix_telecommande_centimes: null,
	site_vigik: '',
	site_telecommande: '',
	stock_vigik: 'par_batiment',
	seuil: 2,
};

export const CONDITIONS_TEMOINS: ConditionsDemande = { prix: [], facture_au_bailleur: false };

/** Une ligne de stock comptée, au-dessus du seuil. */
export const ligneStock = (libelle: string, reste: Partial<LigneStock> = {}): LigneStock => ({
	type: 'vigik',
	batiment_id: 2,
	libelle,
	nombre: 5,
	compte: true,
	sans_batiment: false,
	en_attente: 0,
	bas: false,
	...reste,
});

export const DEMANDE: DemandeLigne = {
	id: 5,
	type: 'telecommande',
	type_libelle: 'Télécommande',
	quantite: 2,
	raison: 'supplementaire',
	commentaire: null,
	statut: 'en_attente',
	cree_le: '2026-12-28T10:00:00',
	traite_le: null,
	demandeur_nom: 'Anne DURAND',
	sans_compte: false,
	lot: 'Parking (lot 12)',
	batiment_situation: 'Bât. 4',
	etape: 'stock',
	rang: 1,
	total: 5,
	en_attente_de_stock: false,
};

/** La même, ouverte : le propriétaire demande un Vigik parce qu'il a perdu le sien. */
export const DEMANDE_OUVERTE: DemandeDetail = {
	...DEMANDE,
	type: 'vigik',
	type_libelle: 'Vigik',
	quantite: 1,
	raison: 'perte',
	commentaire: 'Là le soir.',
	lot: 'Logement (lot 214)',
	batiment_situation: 'Bât. 2',
	etape: 'ancien',
	total: 6,
	user_id: 7,
	lot_id: 12,
	commentaire_cs: null,
	motif_refus: null,
	traite_par: null,
	etapes: (['ancien', 'stock', 'affectation', 'site', 'remise', 'facturation'] as const).map(
		(cle) => ({ cle, fait_le: null, fait_par: null }),
	),
	peut_refuser: true,
	peut_effacer: false,
	badges: [
		{
			id: 31,
			type: 'vigik',
			type_libelle: 'Vigik',
			code: 'V-1001',
			statut: 'actif',
			statut_libelle: 'actif',
			lot: 'Logement (lot 214)',
		},
	],
	liste_envoyee_le: null,
	liste_verifiee_le: null,
	remplacables: [
		{
			id: 31,
			type: 'vigik',
			type_libelle: 'Vigik',
			code: 'V-1001',
			statut: 'actif',
			statut_libelle: 'actif',
			lot: 'Logement (lot 214)',
		},
	],
	anciens: [],
	disponibles: ['V-2101', 'V-2102'],
	stock_libelle: 'Vigik, bât. 2',
	stock_compte: true,
	codes: [],
	ouvre: 'Bâtiment 2',
	site: '',
	site_url: null,
	saisie_le: null,
	saisie_par: null,
	locataire: false,
	proprietaire_nom: 'Anne DURAND',
	remettants: [{ id: 1, nom: 'CS Témoin' }],
	remis_par_id: null,
	remis_par_nom: null,
	remis_le: null,
	remis_lieu: null,
	montant_propose_centimes: 1200,
	montant_centimes: null,
	recap_a: ['Anne DURAND'],
	envoi_impossible: null,
};

/** La demande après ses `n` premières étapes. */
export function demandeA(n: number, suite: Partial<DemandeDetail> = {}): DemandeDetail {
	const etapes = DEMANDE_OUVERTE.etapes.map((e, i) =>
		i < n ? { ...e, fait_le: '2026-12-29T10:00:00', fait_par: 'CS Témoin' } : e,
	);
	return {
		...DEMANDE_OUVERTE,
		etapes,
		etape: etapes[n]?.cle ?? null,
		rang: Math.min(n + 1, etapes.length),
		...suite,
	};
}

/** Une demande telle que la suit celui qui l'a faite. */
export const DEMANDE_SUIVIE: DemandeSuivie = {
	id: 5,
	type: 'vigik',
	type_libelle: 'Vigik',
	lot: 'Logement (lot 214)',
	quantite: 1,
	motif: 'Là le soir.',
	raison: 'perte',
	cree_le: '2026-12-28T10:00:00',
	suivi: 'en_preparation',
	suivi_libelle: 'En préparation',
	codes: [],
	remise: '',
	motif_refus: null,
	a_verifier: false,
	saisie_par_conseil: false,
};

/** Un courriel tel que l'aperçu le montre avant l'envoi. */
export const courriel = (sujet: string, destinataires: string[]): ApercuCanal => ({
	canal: 'email',
	actif: true,
	destinataires,
	ecartes: [],
	sujet,
	corps_html: `<p>${sujet}</p>`,
	ampute: false,
	avec_photo: false,
});
