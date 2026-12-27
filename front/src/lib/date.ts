/**
 * Détermine si un item est "Nouveau" (créé il y a moins de 48h et jamais mis à jour)
 * @param cree_le - date de création (ISO string)
 * @param mis_a_jour_le - date de mise à jour (ISO string ou null)
 * @returns true si l'item est considéré comme nouveau
 */
/**
 * Un item est "Nouveau" si :
 * - il a été créé il y a moins de 48h
 * - il n'a pas été mis à jour (mis_a_jour_le absent ou identique à cree_le)
 */
//  « Ce contenu est-il nouveau ? » (48 h) ne se calcule plus ici : le serveur le sert
//  (`nouveau`, `utils/nouveaute.est_nouveau` — #2506, #2508), et `BadgeNouveau` le lit.
/**
 * Utilitaires de formatage de dates — Europe/Paris
 *
 * Toutes les fonctions forcent le fuseau Europe/Paris pour garantir
 * un affichage cohérent que le code tourne côté serveur (SSR, Docker UTC)
 * ou côté client (navigateur).
 */

import { localeCourante } from '#lib/i18n/index.ts';

const TZ = 'Europe/Paris';

/** "2 avr. 2026" */
export function fmtDate(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleDateString(localeCourante(), {
		day: 'numeric',
		month: 'short',
		year: 'numeric',
		timeZone: TZ,
	});
}

/**
 * "2 avr. 26" — `fmtDate`, l'année sur deux chiffres : la date d'une colonne
 * étroite qui doit tenir sur UNE ligne (la gouttière d'une carte, 25/12/2026).
 * La date entière se donne à côté, au survol (`fmtDate`).
 */
export function fmtDateCompacte(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleDateString(localeCourante(), {
		day: 'numeric',
		month: 'short',
		year: '2-digit',
		timeZone: TZ,
	});
}

/** "2 avril 2026" */
export function fmtDateLong(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleDateString(localeCourante(), {
		day: 'numeric',
		month: 'long',
		year: 'numeric',
		timeZone: TZ,
	});
}

/** "10/04/2026" */
export function fmtDateShort(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleDateString(localeCourante(), { dateStyle: 'short', timeZone: TZ });
}

/** "2 avr. 2026, 14:30" */
export function fmtDatetime(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleString(localeCourante(), {
		day: 'numeric',
		month: 'short',
		year: 'numeric',
		hour: '2-digit',
		minute: '2-digit',
		timeZone: TZ,
	});
}

/** "10/04/2026 14:30" */
export function fmtDatetimeShort(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleString(localeCourante(), {
		dateStyle: 'short',
		timeStyle: 'short',
		timeZone: TZ,
	});
}

/** "14:30" */
export function fmtTime(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleTimeString(localeCourante(), {
		hour: '2-digit',
		minute: '2-digit',
		timeZone: TZ,
	});
}

/** "avril 2026" */
export function fmtMonthYear(d: string | Date | null | undefined): string {
	if (!d) return '—';
	const dt = typeof d === 'string' ? new Date(d) : d;
	return dt.toLocaleDateString(localeCourante(), { month: 'long', year: 'numeric', timeZone: TZ });
}

/** Les douze mois, au nom français — l'ordre est celui du calendrier (index + 1). */
export const NOMS_MOIS = [
	'janvier',
	'février',
	'mars',
	'avril',
	'mai',
	'juin',
	'juillet',
	'août',
	'septembre',
	'octobre',
	'novembre',
	'décembre',
] as const;

//  L'exercice comptable en clair (« de juillet à juin ») n'est plus composé ici :
//  le serveur le sert (`Copropriete.exercice_libelle`, `dates_fr.libelle_exercice`)
//  pour le site et l'app iOS (#2505, `lint:regles-partagees`).

/** Le mois court d'un numéro (1 à 12) : "sept.", "oct." — légende d'un graphe par jour. */
export function fmtMoisCourt(mois: number): string {
	return new Date(Date.UTC(2000, mois - 1, 15, 12)).toLocaleDateString(localeCourante(), {
		month: 'short',
		timeZone: TZ,
	});
}

/**
 * La date de `fmtDate` en TROIS morceaux — « 2 », « avr. », « 2026 » — pour une
 * mise en page qui les pose à des places différentes : le médaillon du prochain
 * rendez-vous (`RaccourcisRapides`), où le jour se lit en grand.
 *
 * Les morceaux viennent de `formatToParts`, avec le fuseau et la locale de tout
 * ce module. `null` pour une date absente : le médaillon se tait plutôt que
 * d'afficher « — » trois fois.
 */
export function partiesDate(
	d: string | null | undefined,
): { jour: string; mois: string; annee: string } | null {
	if (!d) return null;
	const parties = new Intl.DateTimeFormat(localeCourante(), {
		day: 'numeric',
		month: 'short',
		year: 'numeric',
		timeZone: TZ,
	}).formatToParts(new Date(d));
	const lire = (type: Intl.DateTimeFormatPartTypes) =>
		parties.find((p) => p.type === type)?.value ?? '';
	return { jour: lire('day'), mois: lire('month'), annee: lire('year') };
}

/**
 * Le JOUR de Paris d'un instant, en `AAAA-MM-JJ` — la valeur d'un champ
 * `type="date"`. Sans argument, aujourd'hui : la date qu'un formulaire PROPOSE.
 *
 * ⚠️ Jamais `toISOString().slice(0, 10)` : c'est le jour UTC, faux d'un jour
 * entre minuit et deux heures (le pendant serveur est `horloge.aujourd_hui`).
 */
export function jourIso(d: string | Date = new Date()): string {
	return new Intl.DateTimeFormat('en-CA', {
		year: 'numeric',
		month: '2-digit',
		day: '2-digit',
		timeZone: TZ,
	}).format(new Date(d));
}

/**
 * « Aujourd'hui » ou « Hier », au CALENDRIER de Paris ; `null` pour tout autre jour.
 *
 * Jamais une durée (« moins de 24 heures » rangeait la veille à 15 h 37 sous
 * « Aujourd'hui », #4173), ni le fuseau de l'appareil. La veille se compte en jours,
 * à midi : un jour de changement d'heure dure 23 ou 25 heures.
 */
export function jourProche(d: string | Date): 'aujourdhui' | 'hier' | null {
	const date = new Date(d);
	if (Number.isNaN(date.getTime())) return null;
	const jour = jourIso(date);
	const aujourdhui = jourIso();
	if (jour === aujourdhui) return 'aujourdhui';
	const [annee, mois, quantieme] = aujourdhui.split('-').map(Number);
	const veille = jourIso(new Date(Date.UTC(annee, mois - 1, quantieme - 1, 12)));
	return jour === veille ? 'hier' : null;
}

/**
 * L'ANNÉE de Paris d'un instant ; sans argument, l'année en cours. Jamais
 * `getFullYear()`, qui lit le fuseau de l'APPAREIL : le 31 décembre à 23 h 30 UTC
 * est déjà l'année suivante à Paris, et un appareil réglé hors de France range
 * une archive ou une échéance dans la mauvaise année (#3059). `NaN` pour une
 * date invalide, comme `getFullYear()`.
 */
export function anneeDe(d: string | Date = new Date()): number {
	return partieDeParis(d, 0, 4);
}

/**
 * Le MOIS de Paris d'un instant, de 0 (janvier) à 11 — l'indice de `getMonth()`,
 * qu'il remplace pour la même raison que `anneeDe` : la position sur une frise,
 * la clé d'une visite planifiée. `NaN` pour une date invalide.
 */
export function moisDe(d: string | Date = new Date()): number {
	return partieDeParis(d, 5, 7) - 1;
}

/** Un morceau de `jourIso` en nombre — `NaN` plutôt que l'exception d'`Intl` sur une date invalide. */
function partieDeParis(d: string | Date, debut: number, fin: number): number {
	const date = new Date(d);
	if (Number.isNaN(date.getTime())) return NaN;
	return Number(jourIso(date).slice(debut, fin));
}

/**
 * "mar. 17 nov." — le jour d'un rendez-vous dans une colonne étroite (la
 * vignette d'échéance de la gouttière). L'année ne s'ajoute que si elle n'est
 * pas celle en cours : "ven. 15 janv. 2027". `semaine: false` retire le jour de
 * la semaine ("19 nov.") — la seconde date d'une plage.
 */
export function fmtJourCourt(d: string | null | undefined, semaine = true): string {
	if (!d) return '—';
	const date = new Date(d);
	const annee = (x: Date) =>
		x.toLocaleDateString(localeCourante(), { year: 'numeric', timeZone: TZ });
	return date.toLocaleDateString(localeCourante(), {
		...(semaine ? { weekday: 'short' as const } : {}),
		day: 'numeric',
		month: 'short',
		...(annee(date) === annee(new Date()) ? {} : { year: 'numeric' as const }),
		timeZone: TZ,
	});
}

/**
 * "5/12" — le jour et le mois en chiffres, sans zéro de tête : l'étiquette d'une frise
 * étroite (`VueRenouvellementsContrats`). Le jour de Paris, comme tout ce module : la
 * frise recomposait `getDate()` et `getMonth()`, dans le fuseau de l'appareil (#2944).
 */
export function fmtJourMoisChiffres(d: string | Date | null | undefined): string {
	if (!d) return '—';
	const date = new Date(d);
	const jour = date.toLocaleDateString(localeCourante(), { day: 'numeric', timeZone: TZ });
	const mois = date.toLocaleDateString(localeCourante(), { month: 'numeric', timeZone: TZ });
	return `${jour}/${mois}`;
}

/** "2 avril" (jour + mois long, sans année) */
export function fmtDayMonth(d: string | null | undefined): string {
	if (!d) return '—';
	return new Date(d).toLocaleDateString(localeCourante(), {
		day: 'numeric',
		month: 'long',
		timeZone: TZ,
	});
}

/**
 * La salutation qui convient à l'heure qu'il est.
 *
 * ⚠️ À employer via `relire(donnees, salutation)` : dans un `$:` qui ne cite
 * aucune variable réactive, elle serait figée au montage et dirait « Bonjour »
 * à 20 h (`#lib/utils.relire`, #549).
 */
export function salutation(): string {
	const h = new Date().getHours();
	if (h < 6) return 'Bonne nuit';
	if (h < 12) return 'Bonjour';
	if (h < 18) return 'Bon après-midi';
	return 'Bonsoir';
}

/**
 * Un instant ISO vers la valeur d un champ `datetime-local`, et retour.
 *
 * Ajoutés le 20/09/2026 avec la section « Quand » (#1092). Le découpage
 * `slice(0, 16)` est trivial — et c est exactement pour ça qu il serait recopié
 * dans chaque écran qui porte une date, puis qu une copie oublierait le cas du
 * champ vide. Dates et montants sont les deux récidivistes de la duplication
 * ici (socle 02 §2) : le format vit dans ce fichier, et nulle part ailleurs.
 */
export function pourChampLocal(iso: string | null | undefined): string {
	if (!iso) return '';
	return String(iso).slice(0, 16);
}

/**
 * L'heure de Paris, maintenant, en valeur d'un champ `datetime-local`
 * (`AAAA-MM-JJTHH:MM`) — ce qu'un formulaire PROPOSE pour « quand » (#2041).
 *
 * ⚠️ Jamais `toISOString().slice(0, 16)` : c'est l'heure UTC, fausse d'une ou
 * deux heures selon la saison.
 */
export function champLocalMaintenant(): string {
	return champParisDepuisInstant(new Date());
}

/**
 * Un INSTANT (l'UTC que l'API sert, suffixé « Z ») en heure de Paris, valeur d'un champ
 * `datetime-local` (`AAAA-MM-JJTHH:MM`) — la clôture d'un sondage (#3474).
 *
 * ⚠️ Pas `pourChampLocal`, qui coupe la chaîne : il vaut pour une heure MURALE stockée
 * telle quelle (le début d'une affaire), et lirait ici l'heure UTC — une à deux heures
 * trop tôt, et la veille passé 22 h ou 23 h.
 */
export function champParisDepuisInstant(instant: string | Date | null | undefined): string {
	if (!instant) return '';
	return new Intl.DateTimeFormat('sv-SE', {
		year: 'numeric',
		month: '2-digit',
		day: '2-digit',
		hour: '2-digit',
		minute: '2-digit',
		timeZone: TZ,
	})
		.format(new Date(instant))
		.replace(' ', 'T');
}

/**
 * L'inverse : l'heure de Paris saisie dans un champ `datetime-local` vers l'instant ISO
 * (UTC, « Z ») que l'API attend, ou `null` si vide. Jamais `new Date(valeur)`, qui lit
 * le fuseau de l'APPAREIL : un appareil réglé hors de France enregistrerait une autre
 * heure que celle tapée (#3474).
 */
export function instantDepuisChampParis(valeur: string | null | undefined): string | null {
	const v = (valeur ?? '').trim();
	if (!v) return null;
	const murale = Date.parse(`${v}Z`);
	if (Number.isNaN(murale)) return null;
	//  L'écart de Paris à l'UTC à cet instant, relu deux fois : une première estimation
	//  peut tomber de l'autre côté d'un changement d'heure.
	let instant = murale;
	for (let i = 0; i < 2; i++) {
		instant = murale - (Date.parse(`${champParisDepuisInstant(new Date(instant))}Z`) - instant);
	}
	return new Date(instant).toISOString();
}

/** L inverse : la valeur du champ vers ce que l API attend, ou `null` si vide. */
export function depuisChampLocal(valeur: string | null | undefined): string | null {
	const v = (valeur ?? '').trim();
	return v ? v : null;
}
