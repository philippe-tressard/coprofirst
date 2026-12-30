/**
 * La clé et le matériel de la copropriété à l'écran (#4362) : leurs natures, leurs états, ce
 * que la liste filtre, et la saisie d'une fiche. Rien n'appelle l'API ici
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
import { classeDe, type ClasseGouttiere, type MarqueGouttiere } from '#lib/gouttiere.ts';
import type { Traduire } from '#lib/i18n/index.ts';
import { contientTousLesMots } from '#lib/texte.ts';

/** Les longueurs du serveur (`models/materiel.py`) et son plafond de photos. */
export const LIBELLE_OBJET_MAX = 120;
export const REPERE_MAX = 20;
export const RANGEMENT_MAX = 200;
export const NOTE_OBJET_MAX = 1000;
export const QUANTITE_MAX = 99;
export const PHOTOS_OBJET_MAX = 10;

/** Sans date dite, on s'attend à le revoir sous sept jours (`RETOUR_PAR_DEFAUT_JOURS`). */
const RETOUR_PAR_DEFAUT_JOURS = 7;

export const NATURES_OBJET = [
	{ val: 'cle', label: '🔑 Clé', pluriel: '🔑 Clés' },
	{ val: 'materiel', label: '🧰 Matériel', pluriel: '🧰 Matériel' },
] as const;

const MARQUES_NATURE: Record<string, MarqueGouttiere> = {
	cle: ['key-round', 'CLÉ'],
	materiel: ['wrench', 'MATÉR.'],
};

/** Ce qui le classe dans la gouttière de sa carte, dans la langue de l'écran. */
export function classeObjet(nature: NatureObjet, t: Traduire): ClasseGouttiere | null {
	const natures = NATURES_OBJET.map((n) => ({ val: n.val, label: t(n.label) }));
	const classe = classeDe(natures, MARQUES_NATURE, nature);
	return classe && { ...classe, abrege: t(classe.abrege) };
}

/** L'état que le serveur sert (`lecture.etat`) : un seul mot pour la carte. */
export const ETATS_OBJET = [
	{ val: 'disponible', label: 'À sa place', badge: 'badge-green' },
	{ val: 'sorti', label: 'En main', badge: 'badge-blue' },
	{ val: 'en_panne', label: 'En panne', badge: 'badge-orange' },
	{ val: 'introuvable', label: 'Introuvable', badge: 'badge-red' },
] as const;

export const etatObjet = (val: string) =>
	ETATS_OBJET.find((e) => e.val === val) ?? { val, label: val, badge: 'badge-gray' };

/** Ce que la liste isole : ce qui est dehors, ce qui tarde, la tournée, ce qui cloche. */
export const SUIVIS_OBJET = [
	{ val: 'en_main', label: 'En main' },
	{ val: 'en_retard', label: 'En retard' },
	{ val: 'a_verifier', label: 'À vérifier' },
	{ val: 'a_regler', label: 'En panne ou introuvable' },
] as const;

const RETENU: Record<string, (o: ObjetCommun) => boolean> = {
	en_main: (o) => o.sorties.length > 0,
	en_retard: (o) => o.sorties.some((d) => d.en_retard),
	a_verifier: (o) => o.a_verifier,
	a_regler: (o) => o.en_panne || o.perdus > 0,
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
				[o.repere, o.libelle, o.rangement, o.ouvre_libelle, o.note, ...o.sorties.map((d) => d.nom)],
				f.recherche,
			),
	);
}

/** Les rangements déjà employés, proposés à la saisie : un seul nom par lieu. */
export const rangementsConnus = (liste: ObjetCommun[]): string[] =>
	[...new Set(liste.map((o) => o.rangement))].sort((a, b) => a.localeCompare(b, 'fr'));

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
	/** Vide : le prochain de la série, posé par le serveur. */
	repere: string;
	/** Un champ de nombre vidé rend `null`. */
	quantite: number | null;
	perimetre_cible: string[];
	note: string;
	photos: string[];
}

/** Une fiche neuve reprend le type et le rangement de la précédente : on vide un tiroir. */
export const saisieViergeObjet = (nature: NatureObjet = 'cle', rangement = ''): SaisieObjet => ({
	nature,
	libelle: '',
	rangement,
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
	repere: o.repere,
	quantite: o.quantite,
	perimetre_cible: [...o.perimetre_cible],
	note: o.note ?? '',
	photos: o.photos_urls,
});

/** Un nom et un rangement suffisent ; une quantité vidée ne part pas. */
export const objetIncomplet = (s: SaisieObjet): boolean =>
	!s.libelle.trim() || !s.rangement.trim() || !s.quantite;

export const corpsDeLObjet = (s: SaisieObjet): ObjetModifie => ({
	libelle: s.libelle,
	rangement: s.rangement,
	repere: s.repere.trim() || null,
	quantite: s.quantite ?? 1,
	perimetre_cible: s.nature === 'cle' ? s.perimetre_cible : [],
	note: s.note.trim() || null,
});

export const corpsDeCreation = (s: SaisieObjet): ObjetCree => ({
	...corpsDeLObjet(s),
	nature: s.nature,
	photos: s.photos,
});
