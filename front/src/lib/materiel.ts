/**
 * La clé, le matériel et le consommable de la copropriété à l'écran (#4362, #4415) : leurs
 * natures, leurs états, ce que la liste filtre et range, et la saisie d'une fiche. Rien n'appelle l'API ici
 * (`#lib/materiel-gestes`) ; ce qu'il reste, ce qui est en retard, ce qui est à vérifier
 * arrivent SERVIS.
 */
import type {
	Detention,
	NatureObjet,
	ObjetCommun,
	ObjetCree,
	ObjetModifie,
} from '#lib/api/index.ts';
import { jourIso } from '#lib/date.ts';
import { classeTraduite, type ClasseGouttiere, type MarqueGouttiere } from '#lib/gouttiere.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import { SEPARATEUR } from '#lib/separateurs.ts';
import { contientTousLesMots } from '#lib/texte.ts';

/** Les longueurs du serveur (`models/materiel.py`) et son plafond de photos. */
export const LIBELLE_OBJET_MAX = 120;
export const REPERE_MAX = 20;
export const RANGEMENT_MAX = 200;
export const NOTE_OBJET_MAX = 1000;
export const QUANTITE_MAX = 99;
export const STOCK_MAX = 999;
export const PHOTOS_OBJET_MAX = 10;

/** Sans date dite, on s'attend à le revoir sous sept jours (`RETOUR_PAR_DEFAUT_JOURS`). */
const RETOUR_PAR_DEFAUT_JOURS = 7;

/**
 * Les types, dans l'ordre des bandeaux de la liste, et tout ce que l'écran dit de chacun :
 * `objet` (« modifier la clé »), le bouton des étiquettes, un exemple de nom et de repère.
 */
export const NATURES_OBJET = [
	{
		val: 'cle',
		label: '🔑 Clé',
		pluriel: '🔑 Clés',
		objet: 'la clé',
		etiquettes: 'Étiquettes des clés (PDF)',
		exemple: 'Toit du bâtiment 2, local technique…',
		repere: 'C-04',
	},
	{
		val: 'materiel',
		label: '🧰 Matériel',
		pluriel: '🧰 Matériel',
		objet: 'le matériel',
		etiquettes: 'Étiquettes du matériel (PDF)',
		exemple: 'Tondeuse, échelle…',
		repere: 'M-02',
	},
	{
		val: 'consommable',
		label: '💡 Consommable',
		pluriel: '💡 Consommables',
		objet: 'le consommable',
		etiquettes: 'Étiquettes des consommables (PDF)',
		exemple: 'Ampoule E27, pile AA…',
		repere: 'S-03',
	},
] as const;

export const natureObjet = (nature: NatureObjet) => NATURES_OBJET.find((n) => n.val === nature)!;

/** Un stock : on en prend et on en remet, rien ne se rend (`gestes._exiger_pret`). */
export const estStock = (o: { nature: NatureObjet }): boolean => o.nature === 'consommable';

const MARQUES_NATURE: Record<string, MarqueGouttiere> = {
	cle: ['key-round', 'CLÉ'],
	materiel: ['wrench', 'MATÉR.'],
	consommable: ['lightbulb', 'CONSO.'],
};

/** Ce qui le classe dans la gouttière de sa carte, dans la langue de l'écran. */
export const classeObjet = (nature: NatureObjet, t: Traduire): ClasseGouttiere | null =>
	classeTraduite(NATURES_OBJET, MARQUES_NATURE, nature, t);

/** L'état que le serveur sert (`lecture.etat`) : un seul mot pour la carte. */
export const ETATS_OBJET = [
	{ val: 'disponible', label: 'À sa place', badge: 'badge-green' },
	{ val: 'sorti', label: 'En main', badge: 'badge-blue' },
	{ val: 'en_panne', label: 'En panne', badge: 'badge-orange' },
	{ val: 'introuvable', label: 'Introuvable', badge: 'badge-red' },
	{ val: 'epuise', label: 'Épuisé', badge: 'badge-red' },
] as const;

export const etatObjet = (val: string) =>
	ETATS_OBJET.find((e) => e.val === val) ?? { val, label: val, badge: 'badge-gray' };

/** Ce que la liste isole : ce qui est dehors, ce qui tarde, la tournée, ce qui cloche, ce qui manque. */
export const SUIVIS_OBJET = [
	{ val: 'en_main', label: 'En main' },
	{ val: 'en_retard', label: 'En retard' },
	{ val: 'a_verifier', label: 'À vérifier' },
	{ val: 'a_regler', label: 'En panne ou introuvable' },
	{ val: 'epuise', label: 'Épuisé' },
] as const;

const RETENU: Record<string, (o: ObjetCommun) => boolean> = {
	en_main: (o) => o.sorties.length > 0,
	en_retard: (o) => o.sorties.some((d) => d.en_retard),
	a_verifier: (o) => o.a_verifier,
	a_regler: (o) => o.en_panne || o.perdus > 0,
	epuise: (o) => o.etat === 'epuise',
};

/** À qui l'on confie : les trois genres de détenteur que le serveur connaît. */
export const DETENTEURS_OBJET = [
	{ val: 'compte', label: 'Un compte du site' },
	{ val: 'prestataire', label: 'Un prestataire' },
	{ val: 'exterieur', label: 'Une autre personne' },
] as const;

export interface FiltresObjets {
	nature: string;
	suivi: string;
	recherche: string;
}

/** La liste filtrée. La recherche lit aussi qui l'a : « qu'a donc pris Untel ? ». */
export function filtrerObjets(liste: ObjetCommun[], f: FiltresObjets): ObjetCommun[] {
	return liste.filter(
		(o) =>
			(!f.nature || o.nature === f.nature) &&
			(!f.suivi || !!RETENU[f.suivi]?.(o)) &&
			contientTousLesMots(
				[
					o.repere,
					o.libelle,
					o.rangement,
					o.rangement_lieu,
					o.ouvre_libelle,
					o.note,
					...o.sorties.map((d) => d.nom),
				],
				f.recherche,
			),
	);
}

export interface SectionObjets {
	nature: NatureObjet;
	/** Le titre du bandeau, en français : l'écran le traduit. */
	titre: string;
	objets: ObjetCommun[];
}

/** Un bandeau par type présent dans la liste (#4415). */
export const parNature = (liste: ObjetCommun[]): SectionObjets[] =>
	NATURES_OBJET.map((n) => ({
		nature: n.val,
		titre: n.pluriel,
		objets: liste.filter((o) => o.nature === n.val),
	})).filter((s) => s.objets.length > 0);

/** Les rangements déjà employés, proposés à la saisie : un seul nom par lieu. */
export const rangementsConnus = (liste: ObjetCommun[]): string[] =>
	[...new Set(liste.map((o) => o.rangement))].sort((a, b) => a.localeCompare(b, 'fr'));

/** Où il se range, en entier : « Bât. 2 › Caves — Local EAU ». */
export const ouSeRange = (o: ObjetCommun): string =>
	o.rangement_lieu ? `${o.rangement_lieu}${SEPARATEUR.tiret}${o.rangement}` : o.rangement;

/** L'exemplaire que le lecteur a en main. */
export const lemien = (o: ObjetCommun): Detention | undefined => o.sorties.find((d) => d.moi);

/** Le jour proposé pour un retour. */
export const retourPropose = (): string =>
	jourIso(new Date(Date.now() + RETOUR_PAR_DEFAUT_JOURS * 24 * 3600 * 1000));

// ── La saisie d'une fiche ────────────────────────────────────────────────────

export interface SaisieObjet {
	nature: NatureObjet;
	libelle: string;
	rangement: string;
	/** Vide : le périmètre du rangement n'est pas précisé. */
	rangement_perimetre: string[];
	/** Vide : le prochain de la série, posé par le serveur. */
	repere: string;
	/** Un champ de nombre vidé rend `null`. */
	quantite: number | null;
	perimetre_cible: string[];
	note: string;
	photos: string[];
}

/** Une fiche neuve reprend le type et le rangement de la précédente : on vide un tiroir. */
export const saisieViergeObjet = (precedente?: SaisieObjet): SaisieObjet => ({
	nature: precedente?.nature ?? 'cle',
	libelle: '',
	rangement: precedente?.rangement ?? '',
	rangement_perimetre: [...(precedente?.rangement_perimetre ?? [])],
	repere: '',
	quantite: 1,
	perimetre_cible: [],
	note: '',
	photos: [],
});

export const saisieDeLObjet = (o: ObjetCommun): SaisieObjet => ({
	nature: o.nature,
	libelle: o.libelle,
	rangement: o.rangement,
	rangement_perimetre: [...o.rangement_perimetre],
	repere: o.repere,
	quantite: o.quantite,
	perimetre_cible: [...o.perimetre_cible],
	note: o.note ?? '',
	photos: o.photos_urls,
});

/** Les bornes du serveur (`gestes._exiger_quantite`) : zéro ne se dit que d'un stock. */
export const bornesQuantite = (nature: NatureObjet): { min: number; max: number } =>
	estStock({ nature }) ? { min: 0, max: STOCK_MAX } : { min: 1, max: QUANTITE_MAX };

export const sansQuantite = (s: SaisieObjet): boolean =>
	(s.quantite ?? -1) < bornesQuantite(s.nature).min;

/** Un nom et un rangement suffisent ; une quantité vidée ne part pas. */
export const objetIncomplet = (s: SaisieObjet): boolean =>
	!s.libelle.trim() || !s.rangement.trim() || sansQuantite(s);

const corpsDeLObjet = (s: SaisieObjet): ObjetModifie => ({
	libelle: s.libelle,
	rangement: s.rangement,
	rangement_perimetre: s.rangement_perimetre,
	repere: s.repere.trim() || null,
	quantite: s.quantite ?? 1,
	perimetre_cible: s.nature === 'cle' ? s.perimetre_cible : [],
	note: s.note.trim() || null,
});

/**
 * Ce qu'une correction envoie. La quantité, seulement si on l'a changée : corriger la note
 * d'une ampoule remettrait au stock celles qu'un autre a prises entre-temps.
 */
export function corpsDeCorrection(s: SaisieObjet, lue: number | null): Partial<ObjetModifie> {
	const { quantite, ...reste } = corpsDeLObjet(s);
	return s.quantite === lue ? reste : { ...reste, quantite };
}

export const corpsDeCreation = (s: SaisieObjet): ObjetCree => ({
	...corpsDeLObjet(s),
	nature: s.nature,
	photos: s.photos,
});
