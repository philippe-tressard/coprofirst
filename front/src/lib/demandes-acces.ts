/**
 * Traiter une demande de badge ou de télécommande (#4370) : ses mots, et ce que l'écran
 * calcule de lui-même. Les étapes, leur ordre et le stock viennent du serveur.
 *
 * Les tables restent en français ; l'écran les traduit au rendu.
 */
import {
	demandesAcces,
	fiches,
	type ConditionsDemande,
	type CorpsDemande,
	type Demandeur,
	type DemandeDetail,
	type DemandeLigne,
	type DemandeSuivie,
	type EtapeDemande,
	type LieuRemise,
	type LigneRecherche,
	type LigneStock,
	type MotifEcart,
	type RaisonDemande,
} from '#lib/api/index.ts';
import { classeTraduite, type ClasseGouttiere, type MarqueGouttiere } from '#lib/gouttiere.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import { SEPARATEUR } from '#lib/separateurs.ts';
import { TYPES_ACCES } from '#lib/types-acces.ts';
import { fmtMontant } from '#lib/utils.ts';

/** Le commentaire du demandeur, celui du conseil et le motif d'un refus (`COMMENTAIRE_MAX`). */
export const COMMENTAIRE_DEMANDE_MAX = 1000;

/** Pourquoi on demande un badge. */
export const RAISONS_DEMANDE: readonly { val: RaisonDemande; label: string }[] = [
	{ val: 'perte', label: 'Perte' },
	{ val: 'vol', label: 'Vol' },
	{ val: 'supplementaire', label: 'Supplémentaire' },
];

export const raisonLabel = (raison: RaisonDemande | null): string =>
	RAISONS_DEMANDE.find((r) => r.val === raison)?.label ?? 'non précisé';

const AFFECTER_DANS = 'Affecter dans {site}';

//  🔒 Tables PUBLIÉES aux clients (`tables-clients.json`, `titresEtapesDemandeAcces`, #4493) —
//  littérales ; les retirer ou en changer la forme s'annonce (`npm run lint:tables-clients`).
export const TITRES_ETAPES: Record<EtapeDemande, string> = {
	ancien: 'Désactiver l’ancien badge',
	stock: 'Prendre dans le stock',
	affectation: AFFECTER_DANS,
	site: AFFECTER_DANS,
	remise: 'Remettre au demandeur',
	facturation: 'Envoyer la facturation',
};

/** L'étape « site » quand aucun site n'est réglé, par type demandé. */
export const TITRES_SANS_SITE = {
	vigik: 'Programmer le Vigik',
	telecommande: 'Programmer la télécommande',
};

/** Le titre d'une étape. Deux affectations se suivent, ici puis là où le badge se programme :
 *  chacune nomme son site — `nomIci`, celui de la copropriété, et le réglage. */
export function titreEtape(
	etape: EtapeDemande,
	d: DemandeDetail,
	t: Traduire,
	nomIci: string,
): string {
	if (etape === 'site' && !d.site)
		return t(TITRES_SANS_SITE[d.type === 'vigik' ? 'vigik' : 'telecommande']);
	return t(TITRES_ETAPES[etape], { site: etape === 'site' ? d.site : nomIci });
}

/** Où en est une demande, en un mot et sa teinte. */
export function etatDemande(d: DemandeLigne, t: Traduire): { label: string; badge: string } {
	if (d.statut === 'refusee') return { label: t('Refusée'), badge: 'badge-red' };
	if (d.statut === 'acceptee') return { label: t('Terminée'), badge: 'badge-green' };
	if (d.en_attente_de_stock) return { label: t('En attente de stock'), badge: 'badge-orange' };
	if (d.rang <= 1) return { label: t('Nouvelle'), badge: 'badge-blue' };
	return {
		label: t('Étape {rang} sur {total}', { rang: d.rang, total: d.total }),
		badge: 'badge-blue',
	};
}

/** « 2 × Badge Vigik » : ce qui est demandé. */
export const objetDemande = (d: Pick<DemandeLigne, 'quantite' | 'type_libelle'>): string =>
	d.quantite > 1 ? `${d.quantite} × ${d.type_libelle}` : d.type_libelle;

const MARQUES_TYPE: Readonly<Record<string, MarqueGouttiere>> = {
	vigik: ['key-round', 'Vigik'],
	telecommande: ['antenna', 'Téléc.'],
};

export const classeDemande = (type: string, t: Traduire): ClasseGouttiere | null =>
	classeTraduite(TYPES_ACCES, MARQUES_TYPE, type, t);

/** Où le badge est déposé : la boîte du bailleur ne vaut que pour un locataire. */
export function lieuxDeRemise(d: DemandeDetail, t: Traduire): { val: LieuRemise; label: string }[] {
	return [
		{ val: 'bal_demandeur', label: t('Boîte aux lettres de {nom}', { nom: d.demandeur_nom }) },
		...(d.locataire
			? [
					{
						val: 'bal_bailleur' as const,
						label: d.proprietaire_nom
							? t('Boîte aux lettres de {nom}, bailleur', { nom: d.proprietaire_nom })
							: t('Boîte aux lettres du bailleur'),
					},
				]
			: []),
		{ val: 'main_propre', label: t('En main propre') },
	];
}

/** Les codes écrits ou collés : un par ligne, ou séparés par une virgule ou un point-virgule. */
export const decouperCodes = (texte: string): string[] =>
	texte
		.split(/[\n,;\t]+/)
		.map((c) => c.trim().replace(/\s+/g, ' '))
		.filter(Boolean);

/** Ce que l'écran dit d'un code laissé de côté — `precision` : qui, quelle case, quel statut. */
export function phraseEcart(
	ecart: { code: string; motif: MotifEcart; precision: string },
	t: Traduire,
): string {
	const { code, motif, precision } = ecart;
	if (motif === 'double') return t('{code} est écrit deux fois.', { code });
	if (motif === 'en_stock') return t('{code} est déjà en stock.', { code });
	if (motif === 'hors_service')
		return t('{code} est déjà enregistré, et {statut}.', { code, statut: precision });
	if (motif === 'autre_case')
		return t('{code} est déjà écrit dans « {case} ».', { code, case: precision });
	return precision
		? t('{code} est déjà au nom de {nom}.', { code, nom: precision })
		: t('{code} est déjà attribué.', { code });
}

/** La clé d'une ligne de stock : son type et son bâtiment. */
export const cleStock = (l: { type: string; batiment_id: number | null }): string =>
	`${l.type}-${l.batiment_id ?? 'tous'}`;

/** Le nombre d'une ligne de stock, ou pourquoi il n'y en a pas. */
export function etatStock(l: LigneStock, t: Traduire): { label: string; badge: string } | null {
	if (!l.compte) return { label: t('À initialiser'), badge: 'badge-gray' };
	if (l.nombre === 0) return { label: t('Épuisé'), badge: 'badge-red' };
	if (l.bas) return { label: t('À commander'), badge: 'badge-orange' };
	return null;
}

/** Des centimes servis à la valeur d'un champ en euros ; vide : non réglé. */
export const eurosDepuis = (centimes: number | null | undefined): number | null =>
	centimes === null || centimes === undefined ? null : centimes / 100;

/** Le champ en euros vers les centimes ; `null` : vide ou impossible. */
export function centimesDepuis(euros: number | null | undefined): number | null {
	if (euros === null || euros === undefined || Number.isNaN(euros) || euros < 0) return null;
	return Math.round(euros * 100);
}

/** L'adresse qui ouvre une demande, dans l'Espace CS — la même que l'API (`utils/liens`). */
export const adresseDemande = (id: number): string => `/espace-cs/badges#demande-acces-${id}`;

/** La teinte du suivi servi à qui a fait la demande. */
//  🔒 Table PUBLIÉE aux clients (`tables-clients.json`, `teintesSuiviDemandeAcces`, #4493) —
//  littérale ; la retirer ou en changer la forme s'annonce (`npm run lint:tables-clients`).
export const TEINTES_SUIVI: Record<DemandeSuivie['suivi'], string> = {
	recue: 'badge-gray',
	en_preparation: 'badge-blue',
	remise: 'badge-green',
	terminee: 'badge-green',
	refusee: 'badge-red',
};

/** Une demande en cours de saisie. */
export interface SaisieDemande {
	type: string;
	lotId: number | null;
	quantite: number | null;
	raison: RaisonDemande | '';
	commentaire: string;
}

export const saisieVide = (): SaisieDemande => ({
	type: 'vigik',
	lotId: null,
	quantite: 1,
	raison: '',
	commentaire: '',
});

/** Ce qui part ; `null` tant qu'un champ obligatoire manque. */
export function corpsDemande(s: SaisieDemande): CorpsDemande | null {
	if (!s.lotId || !s.quantite || !s.raison) return null;
	return { lot_id: s.lotId, type: s.type, quantite: s.quantite, raison: s.raison };
}

export interface AnnonceFacturation {
	titre: string;
	suite: string;
}

/** Le prix réglé fois la quantité ; `null` tant qu'aucun prix n'est réglé. */
function montantAnnonce(
	conditions: ConditionsDemande,
	type: string,
	quantite: number,
): string | null {
	const centimes = conditions.prix.find((p) => p.type === type)?.prix_centimes ?? null;
	return centimes === null ? null : fmtMontant((centimes * quantite) / 100);
}

/** Ce que le syndic facturera, et à qui, avant d'envoyer la demande. Sans prix réglé, il n'y a
 *  rien à annoncer au propriétaire ; au locataire, si : son bailleur paiera. */
export function phraseFacturation(
	conditions: ConditionsDemande,
	type: string,
	quantite: number,
	t: Traduire,
): AnnonceFacturation | null {
	const montant = montantAnnonce(conditions, type, quantite);
	if (conditions.facture_au_bailleur)
		return {
			titre: montant
				? t('Votre bailleur sera facturé {montant}.', { montant })
				: t('Votre bailleur sera facturé.'),
			suite: t(
				'Le syndic lui enverra la facture, et il est prévenu de votre demande, sans votre commentaire.',
			),
		};
	return montant
		? { titre: t('Le syndic vous facturera {montant}.', { montant }), suite: '' }
		: null;
}

/** La même annonce, lue par le conseil qui saisit la demande d'un résident. */
export function phraseFacturationConseil(
	conditions: ConditionsDemande,
	type: string,
	quantite: number,
	t: Traduire,
): AnnonceFacturation | null {
	const montant = montantAnnonce(conditions, type, quantite);
	if (conditions.facture_au_bailleur)
		return {
			titre: montant
				? t('Son bailleur sera facturé {montant}.', { montant })
				: t('Son bailleur sera facturé.'),
			suite: t('S’il a un compte, il est prévenu de la demande.'),
		};
	return montant
		? { titre: t('Le demandeur sera facturé {montant}.', { montant }), suite: '' }
		: null;
}

/** Ceux pour qui le conseil peut saisir une demande : les comptes ouverts, et ceux qu'un bail ou le
 *  fichier des lots nomme sans compte, sauf un locataire pas encore entré — leurs lots les
 *  distinguent d'un homonyme. */
export const demandeursPossibles = async (): Promise<LigneRecherche[]> =>
	(await fiches.rechercher({ objet: 'personnes' })).lignes
		.filter((l) => (l.sans_compte ? !l.attend_son_entree : l.compte_ouvert))
		.map((l) =>
			l.sans_compte ? { ...l, sous_titre: [l.sous_titre, ...l.liens].join(SEPARATEUR.point) } : l,
		);

export const lireDemandeur = (qui: LigneRecherche): Promise<Demandeur> =>
	qui.fiche_sans_compte
		? demandesAcces.demandeurSansCompte(qui.fiche_sans_compte)
		: demandesAcces.demandeur(qui.id);

/** Ce que le demandeur apprend du site : `siCompte`, ou rien — au conseil de le prévenir. */
export const ceQuIlApprend = (
	demandeur: { sans_compte: boolean },
	siCompte: string,
	t: Traduire,
): string =>
	demandeur.sans_compte
		? t('Le demandeur n’a pas de compte : le site ne lui envoie rien, prévenez-le vous-même.')
		: siCompte;
