/**
 * **Les champs d'un locataire sur un bail** — saisis à la création, corrigés
 * ensuite.
 *
 * ## 🔴 Pourquoi ce module (15/09/2026)
 *
 * `mon-lot/+page.svelte` énumérait ces champs **quatre fois** : la déclaration
 * du bail neuf, sa remise à zéro après enregistrement, la déclaration de
 * l'édition, et son remplissage depuis un bail existant.
 *
 * Ce n'est pas quatre fois la même ligne, c'est **deux structures écrites deux
 * fois chacune** — et ajouter un champ demandait de le poser aux quatre
 * endroits. Un champ manqué à l'un des quatre donne un formulaire qui
 * enregistre à la création et oublie à la correction, **en silence** : une clé
 * absente d'un objet JavaScript ne lève rien.
 *
 * ## Les deux structures, et ce qui les sépare
 *
 * Depuis le 23/12/2026 (#3956), `date_entree` est facultative et se complète après
 * coup : elle figure dans les deux gestes, vide quand personne ne la connaît.
 */

import { parAttribut } from '#lib/table-statuts.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import {
	bailleur as bailApi,
	fiches,
	lots as lotsApi,
	type LigneRecherche,
	type LocataireTrouve,
	type MonLot,
} from '#lib/api/index.ts';
import { fmtDateShort } from '#lib/date.ts';
import { SEPARATEUR } from '#lib/separateurs.ts';
import { toast } from '#lib/components/Toast.svelte';
import { messageErreur } from '#lib/erreurs.ts';
import { lotSitue } from '#lib/nom-lot.ts';

/** Ce qui identifie et joint un locataire — commun aux deux gestes. */
export interface ChampsLocataire {
	locataire_nom: string;
	locataire_prenom: string;
	locataire_email: string;
	locataire_telephone: string;
	/**  Vide : personne ne la connaît (#3956). */
	date_entree: string;
	date_sortie_prevue: string;
	notes: string;
}

/** Ce qu'un bail existant porte de son locataire — vide s'il n'y en a pas. */
type SourceBail =
	| (Partial<Record<keyof ChampsLocataire, string | null>> & { date_entree_connue?: boolean })
	| null
	| undefined;

/**
 * Les champs du locataire, repris d'un bail ou vides.
 *
 * ⚠️ Tous présents, y compris vides : ce sont eux que le formulaire lie, et une
 * clé absente ferait un champ non contrôlé — Svelte lie alors `undefined`, et
 * l'`<input>` passe en non-contrôlé sans que rien ne le dise.
 */
export function champsLocataire(bail?: SourceBail): ChampsLocataire {
	return {
		locataire_nom: bail?.locataire_nom ?? '',
		locataire_prenom: bail?.locataire_prenom ?? '',
		locataire_email: bail?.locataire_email ?? '',
		locataire_telephone: bail?.locataire_telephone ?? '',
		date_entree: bail?.date_entree_connue === false ? '' : (bail?.date_entree ?? ''),
		date_sortie_prevue: bail?.date_sortie_prevue ?? '',
		notes: bail?.notes ?? '',
	};
}

/**  Ce qui dit QUI est le locataire, sans ce qui est propre à un bail (sortie prévue,
 *   notes) : la correction de la personne, reportée sur ses autres baux. */
export function coordonnees(champs: ChampsLocataire) {
	const { locataire_nom, locataire_prenom, locataire_email, locataire_telephone } = champs;
	return { locataire_nom, locataire_prenom, locataire_email, locataire_telephone };
}

/**
 *  Les AUTRES baux en cours de la même personne que `cible` — ceux qu'une correction de la
 *  personne doit suivre. Un compte : tous ses baux. Sans compte, le même nom réunit le
 *  bloc (`locataire_cle`), mais deux homonymes saisis par le conseil ne sont pas une
 *  personne : seuls suivent les baux dont la saisie était IDENTIQUE (nom, prénom,
 *  courriel, téléphone) — la règle du foyer (`utils/locataire_du_bail._foyer`).
 */
export function bauxDeLaPersonne<
	B extends ChampsSaisis & { id: number; locataire_cle: string; statut?: string | null },
>(baux: B[], cible: B): B[] {
	const saisie = (b: ChampsSaisis) =>
		[b.locataire_nom, b.locataire_prenom, b.locataire_email, b.locataire_telephone]
			.map((v) => (v ?? '').trim().toLowerCase())
			.join('|');
	return baux.filter(
		(b) =>
			b.id !== cible.id &&
			b.locataire_cle === cible.locataire_cle &&
			bailEnCours(b) &&
			(cible.locataire_cle.startsWith('compte:') || saisie(b) === saisie(cible)),
	);
}

type ChampsSaisis = Partial<
	Record<
		'locataire_nom' | 'locataire_prenom' | 'locataire_email' | 'locataire_telephone',
		string | null
	>
>;

/**  La date d'entrée à afficher — « non renseignée » quand personne ne la connaît : l'API
 *   sert alors le jour de la saisie, que les apps publiées attendent (#3956). */
export function entreeDuBail(
	bail: { date_entree: string; date_entree_connue: boolean },
	t: Traduire,
	format: (jour: string) => string,
): string {
	return bail.date_entree_connue === false ? t('non renseignée') : format(bail.date_entree);
}

/*  ══════════════════════════════════════════════════════════════════════════
    L'ÉTAT d'un bail — trois états, trois attributs, une seule déclaration

    🔴 Il était écrit en TROIS FORMES DIFFÉRENTES (15/09/2026) :

      * la **teinte**, en ternaire imbriqué, deux fois dans `OngletGestionLocative` ;
      * le **libellé**, dans une table déclarée au milieu d'un écran (`mon-lot`),
        puis passée en prop au composant qui l'affiche ;
      * la **question** « ce bail court-il encore ? », écrite `statut === 'actif'
        || statut === 'en_cours_sortie'` à **trois** endroits.

    Trois attributs de la même notion, trois endroits, et aucun qui se voie
    depuis les autres. Ajouter un quatrième état — une reconduction, une
    résiliation contestée — demandait de le poser partout, et l'oublier dans le
    ternaire donnait un badge gris : lisible, donc invisible.

    La contrepartie serveur est `StatutBail` (`api/app/models/core.py`).
    ══════════════════════════════════════════════════════════════════════════ */

//  🔒 Table PUBLIÉE aux clients (`tables-clients.json`, #2634) — littérale ; la retirer
//  ou en changer la forme s'annonce (`npm run lint:tables-clients`).
export const ETATS_BAIL = {
	actif: { libelle: 'Actif', badge: 'badge-green' },
	en_cours_sortie: { libelle: 'En cours de sortie', badge: 'badge-yellow' },
	termine: { libelle: 'Terminé', badge: 'badge-gray' },
};

const ETAT = parAttribut(ETATS_BAIL);

/** « en_cours_sortie » → « En cours de sortie ». Valeur brute à défaut : un
 *  libellé manquant doit se voir, pas s'effacer. */
export const LIBELLE_STATUT_BAIL: Record<string, string> = ETAT.libelle;

/** La teinte du même état. */
export const BADGE_STATUT_BAIL: Record<string, string> = ETAT.badge;

/**
 * Ce bail court-il encore ? — la seule écriture de cette question.
 *
 * ⚠️ `en_cours_sortie` compte comme **en cours**, et ce n'est pas une
 * approximation : le préavis n'a pas encore pris fin, le locataire est là, ses
 * accès fonctionnent. Le jour où un écran voudra les distinguer, il le dira en
 * appelant l'état par son nom — pas en réécrivant la condition.
 */
export function bailEnCours(bail: { statut?: string | null } | null | undefined): boolean {
	return bail?.statut === 'actif' || bail?.statut === 'en_cours_sortie';
}

/**
 *  Le bail de qui EST sur ce lot, parmi les baux en cours (#4132).
 *
 *  Un lot en a deux quand l'arrivant est enregistré avant le départ de l'ancien : celui dont
 *  la sortie est enregistrée court encore, l'autre attend.
 */
export function bailEnPlace<B extends { lot_id: number; date_sortie_reelle?: string | null }>(
	enCours: B[],
	lotId: number,
): B | undefined {
	const duLot = enCours.filter((b) => b.lot_id === lotId);
	return duLot.find((b) => b.date_sortie_reelle) ?? duLot[0];
}

/**
 *  Ce que la suppression d'un arrivant attendu a fait à la sortie de l'occupant (#4132), à dire
 *  à l'écran — `null` s'il n'y avait personne à remplacer. Le serveur en juge : la sortie que
 *  l'arrivée avait écrite s'annule, celle d'avant reste.
 */
export function suiteDeLaSuppression<
	B extends {
		id: number;
		lot_id: number;
		date_sortie_reelle?: string | null;
		statut?: string | null;
		locataire_nom_affiche?: string | null;
	},
>(supprime: B, avant: B[], apres: B[], t: Traduire): string | null {
	const occupant = avant.find(
		(b) => b.id !== supprime.id && b.lot_id === supprime.lot_id && bailEnCours(b),
	);
	if (!bailEnCours(supprime) || !occupant?.date_sortie_reelle) return null;
	const nom = nomLocataire(occupant, t);
	const sortie = apres.find((b) => b.id === occupant.id)?.date_sortie_reelle;
	return sortie
		? t('La sortie de {nom} reste enregistrée, jusqu’au {date} inclus', {
				nom,
				date: fmtDateShort(sortie),
			})
		: t('La sortie de {nom}, écrite par cette arrivée, est annulée', { nom });
}

/**
 *  Le nom du locataire d'un bail — ou « Locataire non renseigné ».
 *
 *  Écrit une fois le 30/09/2026 (#779) : `mon-lot` le portait en fonction
 *  locale, `OngletAcces` en expression recopiée dans son balisage.
 *
 *  La traduction `t` est reçue de l'écran (`$t`, #3300) : le repli se lit au rendu.
 */
/**  Les baux en cours et les terminés — les deux sous-onglets d'un écran de baux,
 *   Mes lots comme l'Espace CS (#3918). */
export function bauxParEtat<B extends { statut?: string | null }>(
	baux: B[],
): { actifs: B[]; termines: B[] } {
	return { actifs: baux.filter(bailEnCours), termines: baux.filter((b) => b.statut === 'termine') };
}

export function nomLocataire(bail: { locataire_nom_affiche?: string | null }, t: Traduire): string {
	//  « Prénom NOM » rendu par le serveur (`BailOut.locataire_nom_affiche`, #2633).
	return bail.locataire_nom_affiche || t('Locataire non renseigné');
}

/**
 *  Les baux réunis par PERSONNE, dans l'ordre reçu : un bloc par locataire, ses lots
 *  dedans. La clé est servie (`locataire_cle`) — un compte, ou le même nom complet :
 *  l'arrivant saisi sur son appartement, sa cave et son parking est UN bloc. Le site
 *  réunissait à la main par `locataire_id ?? ext_<bail>`, dans deux écrans, ce qui
 *  faisait d'un locataire sans compte autant de blocs que de lots.
 */
export function parPersonne<B extends { locataire_cle: string }>(baux: B[]): GroupeDeBaux<B>[] {
	return parCle(baux, (b) => b.locataire_cle);
}

/**  Des baux réunis en une carte : le premier porte la personne. */
export interface GroupeDeBaux<B> {
	cle: string;
	bail: B;
	baux: B[];
}

/**  Les baux de même clé, dans l'ordre servi — par locataire pour qui loue, par bailleur
 *   pour le locataire (#3974). */
export function parCle<B>(baux: B[], cle: (bail: B) => string): GroupeDeBaux<B>[] {
	const groupes = new Map<string, GroupeDeBaux<B>>();
	for (const b of baux) {
		const groupe = groupes.get(cle(b));
		if (groupe) groupe.baux.push(b);
		else groupes.set(cle(b), { cle: cle(b), bail: b, baux: [b] });
	}
	return [...groupes.values()];
}

/**  La personne vient d'être accueillie (#3935) : TOUS ses baux le disent, comme en base. */
export function accueillie<B extends { locataire_cle: string }>(baux: B[], cle: string): B[] {
	return baux.map((b) => (b.locataire_cle === cle ? { ...b, bienvenue_publiee: true } : b));
}

/*  ══════════════════════════════════════════════════════════════════════════
    L'INVENTAIRE d'un bail — ce qui est remis au locataire (#2756)

    Ces deux tables vivaient DANS `InventaireBail.svelte` : les apps natives, qui ne
    lisent que ce que la release publie, les recopiaient à la main (iOS
    `ProvisoireAcces.swift`, Android `LibellesMonLot.kt`). Publiées, elles se
    génèrent ; le composant les lit ici.
    ══════════════════════════════════════════════════════════════════════════ */

//  🔒 Table PUBLIÉE aux clients (`typesObjetBail`) — littérale. Une liste de 4, donc
//  des pastilles (`ChoixPastilles`, seuil des listes courtes), dans cet ordre.
export const TYPES_OBJET_BAIL = [
	{ val: 'cle', label: '🔑 Clé' },
	{ val: 'telecommande', label: '📡 Télécommande' },
	{ val: 'vigik', label: '🏷\u{FE0F} Vigik' },
	{ val: 'autre', label: '📦 Autre' },
] as const;

/** « cle » → « 🔑 Clé ». */
export const LIBELLE_TYPE_OBJET: Record<string, string> = Object.fromEntries(
	TYPES_OBJET_BAIL.map((t) => [t.val, t.label]),
);

//  🔒 Table PUBLIÉE aux clients (`statutsObjetBail`) — littérale.
export const STATUTS_OBJET_BAIL = {
	en_possession: { libelle: 'En possession', badge: 'badge-green' },
	rendu: { libelle: 'Rendu', badge: 'badge-blue' },
	perdu: { libelle: 'Perdu', badge: 'badge-red' },
	non_remis: { libelle: 'Non remis', badge: 'badge-gray' },
};

const STATUT_OBJET = parAttribut(STATUTS_OBJET_BAIL);

/** Le libellé et la teinte de l'état d'un objet remis. */
export const LIBELLE_STATUT_OBJET: Record<string, string> = STATUT_OBJET.libelle;
export const BADGE_STATUT_OBJET: Record<string, string> = STATUT_OBJET.badge;

/** Un lot proposé à la sélection. `occupe` grise la ligne ; `noms`, pour le conseil seul :
 *  qui y est lié, son copropriétaire en tête — ce sur quoi la recherche du formulaire lit. */
export interface LotACocher {
	id: number;
	libelle: string;
	occupe: boolean;
	noms?: string[];
}

/** Les lots où le conseil enregistre un arrivant (#3778), et qui est lié à chacun (#3883). */
export interface LotsDuConseil {
	lots: MonLot[];
	nommes: LigneRecherche[];
}

/**
 *  Les lots du conseil, et ce que la recherche des Fiches dit de chacun : qui y est lié, et
 *  le rang de son copropriétaire. Les deux routes sont ouvertes aux mêmes rôles que
 *  l'enregistrement (`require_cs_or_admin`). Chaque échec se DIT, par son message.
 *
 *  ⚠️ Les noms sont un confort, les lots un besoin : la recherche en échec ne retire pas la
 *  liste des lots.
 */
export async function lotsDuConseil(t: Traduire): Promise<LotsDuConseil> {
	const [lots, recherche] = await Promise.allSettled([
		lotsApi.tous(),
		fiches.rechercher({ objet: 'lots' }),
	]);
	if (lots.status === 'rejected') {
		toast('error', messageErreur(lots.reason, t('Impossible de relire les lots')));
		return { lots: [], nommes: [] };
	}
	if (recherche.status === 'rejected')
		toast(
			'error',
			messageErreur(recherche.reason, t('La recherche par personne est indisponible')),
		);
	return {
		lots: lots.value,
		nommes: recherche.status === 'fulfilled' ? recherche.value.lignes : [],
	};
}

/**
 *  Les lots tels que `FormulaireBail` les attend : un libellé et un état.
 *
 *  Venu d'`OngletGestionLocative` (#3778), qui frôlait le plafond de modularité.
 *  Le libellé lit le nom que l'API sert (`nom_du_lot`, #3975).
 *
 *  `conseil` : le conseil enregistre un locataire ARRIVANT, qui remplace celui en
 *  place — un lot loué n'est donc pas verrouillé, il dit qui sera remplacé.
 *
 *  `nommes` (le conseil, #3883) : chaque lot reçoit ses `noms`, et la liste se CLASSE par
 *  copropriétaire — sur le rang servi, jamais sur le nom affiché (« Prénom NOM » ne se trie
 *  pas par nom de famille). Sans copropriétaire connu, en fin de liste, dans l'ordre des
 *  Fiches : par numéro de lot.
 */
export function lotsACocher(
	lots: MonLot[],
	bauxActifs: {
		lot_id: number;
		locataire_nom_affiche?: string | null;
		date_sortie_reelle?: string | null;
	}[],
	conseil: boolean,
	t: Traduire,
	nommes: LigneRecherche[] = [],
): LotACocher[] {
	const coches: LotACocher[] = lots.map((l) => {
		const bail = bailEnPlace(bauxActifs, l.id);
		//  Une sortie enregistrée laisse préparer le bail suivant ; le serveur juge la date.
		const occupe = bauxActifs.some((b) => b.lot_id === l.id && !b.date_sortie_reelle);
		const remplace =
			conseil && bail
				? `${SEPARATEUR.tiret}${t('remplace {nom}', { nom: nomLocataire(bail, t) })}`
				: '';
		return { id: l.id, libelle: `${lotLabel(l)}${remplace}`, occupe: !conseil && occupe };
	});
	if (!nommes.length) return coches;
	const APRES = Number.MAX_SAFE_INTEGER;
	const lu = new Map(nommes.map((ligne, rang) => [ligne.id, { ligne, rang }]));
	const cle = (id: number) => {
		const trouve = lu.get(id);
		return [trouve?.ligne.rang_coproprietaire ?? APRES, trouve?.rang ?? APRES];
	};
	return coches
		.map((c) => {
			const ligne = lu.get(c.id)?.ligne;
			const copro = ligne?.coproprietaire;
			const autres = (ligne?.liens ?? []).filter((nom) => nom !== copro);
			return { ...c, noms: copro ? [copro, ...autres] : autres };
		})
		.sort((a, b) => {
			const [ra, ia] = cle(a.id);
			const [rb, ib] = cle(b.id);
			return ra - rb || ia - ib;
		});
}

function lotLabel(lot: MonLot): string {
	//  ⚠️ SEPTIÈME écriture du libellé d'étage, et quatrième rendu (« Ét. 2 »).
	//  Trouvée par `lint:etage-libelle`, pas par une relecture : elle est dans une
	//  fonction, pas dans un gabarit, et le relevé à la main l'avait sautée.
	const etiquette = lot.etage_libelle_complet;
	const etage = etiquette ? ` · ${etiquette}` : '';
	const taille = lot.type_appartement ? ` · ${lot.type_appartement}` : '';
	const surface = lot.superficie ? ` · ${lot.superficie} m²` : '';
	return `${lotSitue(lot.batiment_situation, lot.nom_du_lot)}${taille}${etage}${surface}`;
}

/**
 *  Les gestes d'un bail selon QUI les fait (#3778) — écrits une fois pour l'onglet
 *  et la page. Le conseil passe par `/bailleur/arrivants` : il y crée le locataire
 *  arrivant (le bailleur et le remplacement se décident au serveur) et y corrige ou
 *  termine tout bail, ceux sans bailleur compris, que les routes du bailleur
 *  refusent (409) parce que les apps publiées les lisent.
 */
export function gestesBail(conseil: boolean) {
	return conseil
		? {
				creer: bailApi.enregistrerArrivant,
				corriger: bailApi.corrigerArrivant,
				terminer: bailApi.terminerArrivant,
				annulerSortie: bailApi.annulerSortieArrivant,
				historique: bailApi.historiqueArrivant,
				supprimes: bailApi.bauxSupprimesDuConseil,
				commenter: bailApi.commenterArrivant,
				rendus: bailApi.lotsRendusDuConseil,
				decisions: bailApi.lotsSansBailDuConseil,
			}
		: {
				creer: bailApi.creerBailMulti,
				corriger: bailApi.updateBail,
				terminer: bailApi.terminerBail,
				annulerSortie: bailApi.annulerSortieBail,
				historique: bailApi.historiqueBail,
				supprimes: bailApi.bauxSupprimes,
				commenter: bailApi.commenterBail,
				rendus: bailApi.lotsRendus,
				decisions: bailApi.lotsSansBail,
			};
}

/**
 *  Ce qui manque pour enregistrer un bail neuf, dit à l'écran — `null` s'il ne manque
 *  rien. Le conseil enregistre une PERSONNE (#3778) : son nom, ou son compte.
 */
export function refusBailNeuf(
	conseil: boolean,
	lotIds: Set<number>,
	bail: { locataire_nom?: string | null },
	locataireId: number | null,
	t: Traduire,
): string | null {
	if (lotIds.size === 0) return t('Sélectionnez au moins un lot');
	if (conseil && !locataireId && !bail.locataire_nom?.trim())
		return t('Renseignez le nom du locataire');
	return null;
}

/**  Un locataire qui a déclaré son arrivée (#4130) : le nouveau bail s'ouvre avec lui, sa date et
 *   le lot que son numéro désigne. */
export interface ArrivantDeclare {
	compte: LocataireTrouve;
	dateEntree: string;
	lotId: number | null;
}
