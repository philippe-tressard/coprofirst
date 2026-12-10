/**
 * Le vocabulaire des prestataires et des contrats — **une seule fois**.
 *
 * ## Pourquoi ce module (20/08/2026)
 *
 * La table des types d'équipement vivait dans `prestataires/+page.svelte`, et
 * elle recopiait `TypeEquipement` côté serveur. Relevé du jour :
 *
 * | Écran | Ce qu'il montrait |
 * |---|---|
 * | Prestataires → Contrats | un libellé, pour **15** des **17** valeurs |
 * | Reporting → Prestataires | la valeur BRUTE : `chauffage_collectif` |
 * | Reporting → Renouvellements | la valeur BRUTE, **trois fois** |
 *
 * 🔴 Deux valeurs manquaient à la recopie — `assurance` et `syndic` — et elles
 * ne sont pas anodines : ce sont précisément les deux que la fiche de
 * copropriété DÉSIGNE (#553). Un contrat d'assurance s'affichait donc
 * « assurance », en minuscules, à côté de quinze libellés soignés.
 *
 * Et deux écrans sur trois n'affichaient aucun libellé du tout. Ce n'est pas une
 * faute d'inattention : c'est ce que produit une table qui vit dans UN écran —
 * les autres n'y ont pas accès, alors ils s'en passent.
 *
 * ## Ce que le garde-fou vérifie
 *
 * `api/tests/test_types_equipement.py` compare `TYPES_PRESTATAIRE` à
 * `TypePrestataire` : l'énumération du serveur est **l'unique arbitre**. Même
 * forme que `test_statuts_tickets.py` (#415).
 *
 * ⚠️ Les ÉQUIPEMENTS ont quitté ce module le 01/11/2026 (#2442) : ils
 * s'administrent, vivent en base et se lisent par `#lib/equipements`. Le même
 * test refuse qu'une liste d'équipements soit réécrite dans le front.
 */
import { contientTousLesMots, replier } from '#lib/texte.ts';
import { stripHtml } from '#lib/utils.ts';
import { jourIso } from '#lib/date.ts';
import { equipement, equipLabel } from '#lib/equipements.ts';
import type { ContactPrestataire, ContratEntretien, Prestataire } from '#lib/api/index.ts';
import type { Traduire } from '#lib/i18n/index.ts';

//  Les ÉQUIPEMENTS ont quitté ce module (#2442) : ils s'administrent et vivent en
//  base. Leur cache d'écran, leur libellé et leurs options : `#lib/equipements`.

/**
 *  Un contact RENSEIGNÉ : au moins une de ses valeurs est saisie. Les contacts
 *  sont FACULTATIFS depuis le 25/09/2026 (#1327) — `contactJoignable`, qui
 *  exigeait un nom et un moyen de joindre (#1229), est retiré avec la règle.
 *  Un contact vide ne part pas : il n'est qu'une ligne de saisie restée blanche.
 */
export function contactRenseigne(c: Record<string, string | null | undefined>): boolean {
	return Object.values(c).some((v) => v?.trim());
}

/**  Une ligne de contact telle que le formulaire d'une fiche la saisit.
 *   ⚠️ `type` et non `interface` : seul un type littéral est assignable au
 *   `Record<string, …>` de `contactsAEnvoyer` et `contactRenseigne`. */
export type ContactSaisi = {
	telephone: string;
	prenom: string;
	nom: string;
	fonction: string;
	email: string;
};

/**  Une ligne de contact vide. Elle était écrite cinq fois — quatre dans la page
 *   des prestataires, une dans `ChampsPrestataire` : un champ ajouté au contact
 *   aurait dû l'être aux cinq endroits (#779, 01/10/2026). */
export function contactVide(): ContactSaisi {
	return { telephone: '', prenom: '', nom: '', fonction: '', email: '' };
}

/**  Les contacts d'une fiche, prêts à corriger : les siens ; à défaut, un par
 *   numéro de l'ancien champ `telephone` (« 01…,06… ») ; à défaut, une ligne
 *   vide — la saisie en propose toujours au moins une. */
export function contactsDepuis(
	p: Partial<Pick<Prestataire, 'contacts' | 'telephone'>> = {},
): ContactSaisi[] {
	const contacts: ContactSaisi[] = p.contacts?.length
		? p.contacts.map((c: ContactPrestataire) => ({
				telephone: c.telephone ?? '',
				prenom: c.prenom ?? '',
				nom: c.nom ?? '',
				fonction: c.fonction ?? '',
				email: c.email ?? '',
			}))
		: String(p.telephone ?? '')
				.split(',')
				.map((t) => t.trim())
				.filter(Boolean)
				.map((telephone) => ({ ...contactVide(), telephone }));
	return contacts.length ? contacts : [contactVide()];
}

/**
 *  Ce qui part à l'enregistrement d'une fiche : tout contact renseigné — il ne
 *  partait qu'avec un TÉLÉPHONE, et un contact joignable par e-mail seul
 *  disparaissait en silence (#1229) —, et le téléphone de la fiche, composé des
 *  seuls numéros saisis.
 */
export function contactsAEnvoyer<C extends Record<string, string | null | undefined>>(
	saisis: C[],
): { contacts: C[]; telephone: string | null } {
	const contacts = saisis.filter(contactRenseigne);
	const numeros = contacts.map((c) => c.telephone?.trim()).filter(Boolean);
	return { contacts, telephone: numeros.join(',') || null };
}

/**  Les catégories de prestataire, telles que l'écran les propose.
 *
 *   ⚠️ Même contrainte que ci-dessus : `val` correspond à `TypePrestataire`.
 *
 *   🔴 Une catégorie dit le MÉTIER de l'entreprise, jamais le cadre d'une
 *   intervention (#1444, 28/09/2026). « Contrat récurrent » et « Dépannage »
 *   en étaient deux, et Otis — qui entretient sous contrat ET dépanne hors
 *   contrat — ne tenait dans aucune. « Sous contrat » se DÉDUIT des contrats de
 *   la fiche (`FILTRES_CONTRAT`, pastille de `CartePrestataire`). */
export const TYPES_PRESTATAIRE: readonly { val: string; label: string; desc: string }[] = [
	//  🔧 et non 📍 (#1045) : 📍 désigne un LIEU physique (CLAUDE.md, règle 4), et
	//  un dépannage n'en est pas un. `lint:pictogrammes` le refuse désormais.
	{
		val: 'maintenance_depannage',
		label: '\u{1F527} Maintenance & dépannage',
		desc: 'Entretien, réparations',
	},
	{ val: 'travaux', label: '\u{1F3D7}\u{FE0F} Travaux', desc: 'Interventions importantes' },
	{ val: 'reglementaire', label: '\u{1F4CB} Réglementaire', desc: 'Contrôles obligatoires' },
	{
		val: 'etudes_expertise',
		label: '\u{1F4D0} Études & expertise',
		desc: 'Diagnostics, maîtrise d’œuvre',
	},
	{ val: 'gestion', label: '\u{1F3E2} Gestion', desc: 'Syndic, gestion locative' },
];

/**  Le libellé d'une catégorie de prestataire — la valeur brute en repli, pour
 *   la même raison qu'`equipLabel` (`#lib/equipements`) : une valeur inconnue signale une divergence
 *   avec le serveur. Le reporting affichait la valeur brute en toute occasion
 *   (`contrat_recurrent`), et la page en avait sa propre copie (#1444). */
export function typePrestataireLabel(val: string | null | undefined): string {
	if (!val) return '—';
	return TYPES_PRESTATAIRE.find((t) => t.val === val)?.label ?? val;
}

/**  Les contrats sous lesquels les prestataires d'une affaire peuvent intervenir
 *   (#1445) : les leurs, en cours, et qui portent sur un ÉQUIPEMENT — une assurance
 *   ou un mandat de syndic ne cadrent pas une intervention. Un seul cadre
 *   l'intervention, celui de L'UN d'eux (#2704, Q4). Même règle au serveur :
 *   `utils/intervenant.contrat_valide`. */
export function contratsDesPrestataires<
	C extends { prestataire_id?: number | null; type_equipement?: string | null },
>(contrats: C[], prestataireIds: number[]): C[] {
	return contrats.filter(
		(c) =>
			c.prestataire_id != null &&
			prestataireIds.includes(c.prestataire_id) &&
			equipement(c.type_equipement)?.pour_affaires !== false,
	);
}

/**  La liste, l'élément `i` échangé avec son voisin avant (-1) ou après (+1) ;
 *   inchangée en bout de liste. L'ordre des prestataires d'une affaire (#2704). */
export function deplacerDansLaListe<T>(liste: readonly T[], i: number, sens: -1 | 1): T[] {
	const j = i + sens;
	if (i < 0 || j < 0 || j >= liste.length) return [...liste];
	const suite = [...liste];
	[suite[i], suite[j]] = [suite[j], suite[i]];
	return suite;
}

/**  Les identifiants des prestataires d'une affaire, dans l'ordre (#2704) — la liste
 *   servie, sinon le seul `prestataire_id` d'une réponse antérieure. */
export function idsDesPrestataires(t: {
	prestataires?: { id: number }[];
	prestataire_id?: number | null;
}): number[] {
	if (t.prestataires) return t.prestataires.map((p) => p.id);
	return t.prestataire_id ? [t.prestataire_id] : [];
}

/**  La carte du kanban (#2704, Q6) : le PREMIER, puis « +N » — elle n'a pas la place
 *   d'une liste ; `tous` la nomme entière (infobulle, lecteur d'écran). */
export function prestatairesDeLaCarte(t: {
	prestataires?: { nom: string }[];
	prestataire_nom?: string | null;
}): { premier: string; suite: number; tous: string } {
	const noms = t.prestataires?.map((p) => p.nom) ?? (t.prestataire_nom ? [t.prestataire_nom] : []);
	return { premier: noms[0] ?? '', suite: Math.max(noms.length - 1, 0), tous: noms.join(', ') };
}

/**  « Otis, Schindler » — les noms, dans l'ordre ; le premier seul d'une réponse
 *   antérieure. Vide sans prestataire. */
export function nomsDesPrestataires(t: {
	prestataires?: { nom: string }[];
	prestataire_nom?: string | null;
}): string {
	if (t.prestataires) return t.prestataires.map((p) => p.nom).join(', ');
	return t.prestataire_nom ?? '';
}

/**  Un contrat tel que les formulaires d'affaire le chargent — pour proposer
 *   l'intervenant (#1097) et le cadre de son intervention (#1445). */
export interface ContratEnCours {
	id: number;
	prestataire_id: number;
	libelle: string;
	actif?: boolean;
	type_equipement?: string | null;
	/** L'équipement couvert, SERVI par l'API (`ContratRead.equipement_effectif`, #2507). */
	equipement_effectif: string;
	frequence_type?: string | null;
	frequence_valeur?: number | null;
	/** « ↺ Mensuel » — SERVI (`ContratRead.frequence_libelle`, #2507). */
	frequence_libelle?: string;
}

/**  Le contrat dont un formulaire d'affaire lit le rythme (#1445) : celui de
 *   la liste chargée, à défaut celui que le serveur a joint à l'affaire —
 *   un contrat archivé depuis n'est plus dans la liste. `null` hors contrat. */
export function contratDeLaSaisie<C>(
	contrats: (C & { id: number })[],
	contratId: number | null,
	joint: C | null | undefined,
): C | null {
	if (contratId === null) return null;
	return contrats.find((c) => c.id === contratId) ?? joint ?? null;
}

/**  Le filtre « sous contrat » de l'annuaire. Il ne se SAISIT pas : il se lit
 *   sur les contrats actifs de la fiche (#1444) — le cadre d'une intervention
 *   n'est pas une catégorie de l'entreprise. */
export const FILTRES_CONTRAT: readonly { val: string; label: string }[] = [
	{ val: 'sous_contrat', label: '\u{1F4C4} Sous contrat' },
	{ val: 'sans_contrat', label: 'Sans contrat' },
];

/**  Les filtres de l'annuaire — une chaîne vide : pas de filtre.
 *
 *   🔴 Le filtre par ÉQUIPEMENT a cédé la place à la recherche libre le
 *   28/09/2026 (demandé à l'écran) : douze pastilles sur une rangée qui défilait,
 *   pour une information que la recherche trouve aussi — « ascenseur » retrouve
 *   le prestataire dont c'est l'équipement (`texteCherchable`). */
export interface FiltresPrestataires {
	type: string;
	contrat: string;
	recherche: string;
}

export function filtresVides(): FiltresPrestataires {
	return { type: '', contrat: '', recherche: '' };
}

/**  Un filtre au moins est-il posé ? — « Aucun prestataire pour ces critères ». */
export function filtresActifs(f: FiltresPrestataires): boolean {
	return !!(f.type || f.contrat || f.recherche.trim());
}

/**  Ce qu'on cherche d'un prestataire : tout ce que sa carte montre — nom,
 *   catégorie, équipement, coordonnées, contacts, description —, déplié par
 *   `replier` (sans accents ni casse).
 *
 *   ⚠️ La règle vit ICI et non au serveur, à la différence des affaires :
 *   l'annuaire est chargé en entier et n'a ni suites ni messages à lire. Elle
 *   ne cherche donc que dans ce que l'écran a déjà reçu. */
export interface PrestataireCherchable {
	nom?: string | null;
	specialite?: string | null;
	type_prestataire?: string | null;
	telephone?: string | null;
	email?: string | null;
	adresse?: string | null;
	description?: string | null;
	contacts?:
		| {
				prenom?: string | null;
				nom?: string | null;
				fonction?: string | null;
				telephone?: string | null;
				email?: string | null;
		  }[]
		| null;
}

export function texteCherchable(p: PrestataireCherchable): string {
	const morceaux = [
		p.nom,
		p.specialite ? equipLabel(p.specialite) : '',
		p.type_prestataire ? typePrestataireLabel(p.type_prestataire) : '',
		p.telephone,
		p.email,
		p.adresse,
		p.description ? stripHtml(p.description) : '',
		...(p.contacts ?? []).flatMap((c) => [c.prenom, c.nom, c.fonction, c.telephone, c.email]),
	];
	return replier(morceaux.filter(Boolean).join(' '));
}

/**  Tous les mots, n'importe où — `contientTousLesMots` (`#lib/texte`), appliqué
 *   à une fiche. Une recherche vide laisse tout passer. */
export function correspondRecherche(p: PrestataireCherchable, recherche: string): boolean {
	return contientTousLesMots(texteCherchable(p), recherche);
}

/**  Les prestataires qui passent les filtres. « Sous contrat » se lit sur les
 *   CONTRATS (actifs : l'API n'en sert pas d'autres), jamais sur la fiche. */
export function filtrerPrestataires<
	P extends PrestataireCherchable & { id: number; type_prestataire?: string | null },
>(prestataires: P[], contrats: { prestataire_id: number }[], f: FiltresPrestataires): P[] {
	const sousContrat = new Set(contrats.map((c) => c.prestataire_id));
	return prestataires.filter(
		(p) =>
			(!f.type || p.type_prestataire === f.type) &&
			(!f.contrat || (f.contrat === 'sous_contrat') === sousContrat.has(p.id)) &&
			correspondRecherche(p, f.recherche),
	);
}

/**  Les unités de fréquence — celles du contrat, qui fixe le rythme d'un
 *   prestataire (#1092, 23/09/2026). `nombre` : le libellé du nombre à saisir,
 *   absent quand il n'y en a pas (« mensuelle »). Lues par `ChampFrequence`,
 *   et côté serveur par `utils/intervenant.FREQUENCES` — mêmes valeurs. */
export const FREQUENCES: readonly { val: string; label: string; nombre?: string }[] = [
	{ val: 'semaines', label: 'Toutes les X semaines', nombre: 'Toutes les … sem.' },
	{ val: 'mois', label: 'Mensuelle' },
	{ val: 'fois_par_an', label: 'X fois par an', nombre: '… fois/an' },
	{ val: 'ans', label: 'Tous les X ans', nombre: 'Tous les … ans' },
];

/**  Les intervenants d'une affaire, tels que la fiche les affiche : « Otis, Schindler · ↺ Mensuel ».
 *   Vide sans intervenant — la ligne ne s'affiche pas (#1092, lot 5).
 *
 *   Sous contrat (#1445), le rythme est celui du contrat, et le cadre se dit :
 *   « Otis · ↺ Mensuel · sous contrat n° C-42 » — le numéro pour le conseil
 *   seul, que le serveur ne sert qu'à lui.
 *
 *   Le rythme en clair est SERVI (`frequence_libelle`, #2633) : celui du contrat
 *   fait foi, celui de l'affaire sinon. `traduire` : le `$t` de l'écran (#3300). */
export function intervenantAffiche(
	t: {
		prestataires?: { nom: string }[];
		prestataire_nom?: string | null;
		frequence_libelle?: string;
		contrat?: {
			numero_contrat?: string | null;
			libelle?: string | null;
			frequence_libelle?: string;
		} | null;
	},
	traduire: Traduire,
): string {
	const noms = nomsDesPrestataires(t);
	if (!noms) return '';
	const rythme = (t.contrat ?? t).frequence_libelle ?? '';
	const cadre = t.contrat ? cadreSousContrat(t.contrat, traduire) : '';
	return [noms, rythme, cadre].filter(Boolean).join(' · ');
}

/**  « sous contrat n° C-42 », « sous contrat « Ascenseur » », ou « sous contrat »
 *   quand le lecteur n'a ni l'un ni l'autre. Même forme qu'au carnet
 *   (`carnet_entretien.cadre_intervention`). */
export function cadreSousContrat(
	c: { numero_contrat?: string | null; libelle?: string | null },
	t: Traduire,
): string {
	if (c.numero_contrat) return t('sous contrat n° {numero}', { numero: c.numero_contrat });
	return c.libelle ? t('sous contrat « {libelle} »', { libelle: c.libelle }) : t('sous contrat');
}

//  🔴 `frequenceLabel` est PARTIE le 11/11/2026 (#2633) : la fréquence en clair est
//  SERVIE (`frequence_libelle` du contrat, de l'affaire et du contrat de l'affaire —
//  `api/app/utils/frequence_contrat.py`), que l'app iOS lit aussi.
//  🔒 `npm run lint:regles-partagees` refuse son retour.

/**
 * **La forme du formulaire d'un contrat** — vierge, ou repris d'un existant.
 *
 * ## 🔴 Pourquoi ici (15/09/2026)
 *
 * Les **treize mêmes clés** étaient énumérées **trois fois** dans
 * `prestataires/+page.svelte` : la déclaration, `resetContratForm()` et
 * `startEditContrat()`. Ce n'est pas trois fois la même ligne, c'est trois fois
 * la même **structure** — et ajouter un champ demandait de le poser aux trois
 * endroits.
 *
 * ⚠️ Un champ posé sur deux des trois donne un formulaire qui enregistre à la
 * création et oublie à l'édition — ou l'inverse, selon l'endroit manqué. Et
 * **en silence** : une clé absente d'un objet JavaScript ne lève rien.
 *
 * C'est le même défaut que le calendrier portait le matin même, avec deux
 * écritures au lieu de trois (`#lib/evenement-formulaire`).
 */
export interface FormulaireContratData {
	copropriete_id: number;
	/**  Le PÉRIMÈTRE remplace `batiment_id`, qui n'était rempli par aucun champ
	 *   (10/09/2026). Le serveur en dérive le bâtiment. */
	perimetre_cible: string[];
	prestataire_id: string;
	type_equipement: string;
	libelle: string;
	numero_contrat: string;
	date_debut: string;
	duree_initiale_valeur: string | number;
	duree_initiale_unite: string;
	frequence_type: string;
	frequence_valeur: string | number;
	prochaine_visite: string;
	/**  Résilié le — vide tant que le contrat court. `remplace_par_id` n'a de sens
	 *   qu'avec elle (`utils/remplacement_contrat`). */
	resilie_le: string;
	remplace_par_id: string;
	notes: string;
}

/**
 * Un formulaire de contrat VIERGE.
 *
 * :param perimetreDefaut: la liste par défaut, passée par l'appelant — elle vient
 *   de l'arborescence administrée (`#lib/perimetres`), que ce module n'a pas à
 *   connaître.
 */
export function contratVierge(perimetreDefaut: string[]): FormulaireContratData {
	return {
		copropriete_id: 1,
		perimetre_cible: perimetreDefaut,
		prestataire_id: '',
		type_equipement: 'autre',
		libelle: '',
		numero_contrat: '',
		//  La date du jour : un contrat se saisit le jour où on le reçoit, et
		//  corriger une date pré-remplie coûte moins que la saisir.
		date_debut: jourIso(),
		duree_initiale_valeur: '',
		duree_initiale_unite: 'mois',
		frequence_type: '',
		frequence_valeur: '',
		prochaine_visite: '',
		resilie_le: '',
		remplace_par_id: '',
		notes: '',
	};
}

/**
 * Le formulaire d'un contrat EXISTANT, pour le corriger.
 *
 * :param typeEquipement: résolu par l'appelant, qui seul a la liste des
 *   prestataires sous la main — le type se déduit du prestataire quand le
 *   contrat ne le porte pas.
 */
export function contratDepuis(
	c: ContratEntretien,
	perimetreDefaut: string[],
	typeEquipement: string,
): FormulaireContratData {
	return {
		copropriete_id: c.copropriete_id,
		//  ⚠️ Une liste VIDE retombe sur le défaut : un contrat sans périmètre
		//  enregistré ne doit pas ouvrir le formulaire sur une rangée muette.
		perimetre_cible: c.perimetre_cible?.length ? c.perimetre_cible : perimetreDefaut,
		prestataire_id: String(c.prestataire_id ?? ''),
		type_equipement: typeEquipement,
		libelle: c.libelle,
		numero_contrat: c.numero_contrat ?? '',
		date_debut: c.date_debut,
		duree_initiale_valeur: c.duree_initiale_valeur ?? '',
		duree_initiale_unite: c.duree_initiale_unite ?? 'mois',
		frequence_type: c.frequence_type ?? '',
		frequence_valeur: c.frequence_valeur ?? '',
		prochaine_visite: c.prochaine_visite ?? '',
		resilie_le: c.resilie_le ?? '',
		remplace_par_id: c.remplace_par_id ? String(c.remplace_par_id) : '',
		notes: c.notes ?? '',
	};
}

/**
 * La FICHE d'un prestataire, vierge ou d'après un prestataire existant.
 *
 * Écrite à la façon de `contratVierge` / `contratDepuis` : l'objet vide était
 * recopié deux fois dans la page, et la correction énumérait ses champs à part —
 * l'adresse et la description (#1327) auraient dû s'ajouter aux trois endroits.
 */
export function prestataireDepuis(p: Partial<Prestataire> = {}) {
	return {
		nom: p.nom ?? '',
		specialite: p.specialite ?? '',
		type_prestataire: p.type_prestataire ?? 'maintenance_depannage',
		email: p.email ?? '',
		adresse: p.adresse ?? '',
		description: p.description ?? '',
		//  Jamais relue du serveur : la marque ne s'écrit que si l'assistant
		//  sert pendant CETTE saisie (`marquer`, sens unique).
		assiste_ia: false,
	};
}

/** L'état du formulaire d'un prestataire, tel que `prestataireDepuis` le rend. */
export type FormulairePrestataire = ReturnType<typeof prestataireDepuis>;
