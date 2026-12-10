/**
 * La rangée de raccourcis du tableau de bord — **une** table, lue par l'écran.
 *
 * Avant #399, chaque pastille portait sa propre condition de visibilité écrite
 * dans le balisage (`{#if $estModerateur || $isAdmin}`), et son compteur venait d'une
 * source différente des autres. Trois pastilles, trois portées incomparables :
 * Tickets comptait ce que le fil affichait **après filtrage par l'utilisateur**,
 * Sondages et Espace CS comptaient côté serveur. Rien ne se voyait à l'écran :
 * les trois nombres se ressemblaient.
 *
 * ## Ce que la table garantit
 *
 * Un raccourci déclare ensemble **qui le voit** et **d'où vient son nombre**.
 * Les deux ne peuvent plus diverger par inadvertance, parce qu'ils ne sont plus
 * écrits à deux endroits. Ajouter une pastille, c'est ajouter une ligne ici.
 *
 * ## Ce qu'elle ne garantit pas — et qui n'est pas son travail
 *
 * `visible` **ne protège rien**. C'est un reflet du droit, jamais le droit
 * lui-même : le serveur reste seul juge, et il renvoie 0 pour un compteur que
 * l'appelant n'a pas à connaître (`api/app/routers/flux/sante.py`). Une pastille
 * masquée dont le serveur remplirait quand même le compteur serait du travail
 * inutile ; une pastille visible dont le compteur vaut 0 faute de droit serait un
 * mensonge à l'écran. Les deux moitiés se vérifient donc côté API, où elles sont
 * décidées — cf. `api/tests/test_compteurs_tableau_de_bord.py`.
 */
import { aRole } from '#lib/stores/auth.ts';
import type { FluxSante, RendezVous, User } from '#lib/api/index.ts';
import type { TraduirePluriel } from '#lib/i18n/index.ts';

/** Un décompte affiché sur une pastille. `valeur === 0` → rien ne s'affiche. */
export interface CompteurRaccourci {
	valeur: number;
	/** Couleur du badge : le bleu par défaut, le rouge pour ce qui attend une action. */
	ton?: 'urgent' | 'orange';
	/** Complément de libellé accordé au nombre — « 2 relances ». */
	libelle?: (n: number, tn: TraduirePluriel) => string;
	/**
	 *  🔴 L'adresse de CE compteur, quand elle diffère de celle du raccourci.
	 *
	 *  Signalé à l'écran le 21/09/2026 : *« la relance ne pointe pas vers la
	 *  bonne URL »*. La pastille « 1 relance » menait à `/espace-cs`, c'est-à-dire
	 *  à l'onglet Comptes & accès — il fallait ensuite trouver Reporting, puis la
	 *  vue Relance syndic. Un compteur qui annonce un travail doit mener AU
	 *  travail, pas à la porte de l'immeuble.
	 *
	 *  ⚠️ L'adresse existe déjà : c'est celle que l'alerte du tableau de bord
	 *  emploie. Elle est ici la MÊME constante, et `check-client-api` n'a rien à
	 *  voir là-dedans — une route d'écran, pas d'API.
	 */
	href?: string;
}

export interface Raccourci {
	id: string;
	libelle: string;
	href: string;
	/** Nom Lucide — doit exister dans `#lib/icones-svg.json`, sinon `Icon` retombe en silence sur `help-circle`. */
	icone: string;
	/** Variante visuelle ; absente = pastille neutre. */
	variante?: 'cs' | 'admin';
	visible: (user: User | null) => boolean;
	/** D'où vient le nombre affiché. Une seule source par pastille, côté serveur. */
	compteurs: (sante: FluxSante) => CompteurRaccourci[];
	/**
	 *  Une pastille d'AGENDA (#2397) : elle montre la date et le titre du prochain
	 *  rendez-vous, et mène à SON affaire — pas à la liste filtrée. Sans
	 *  rendez-vous, elle se tait : une pastille « Calendrier » nue menait à un
	 *  filtre de la page Affaires, sans rien apprendre de plus que le menu.
	 */
	agenda?: (sante: FluxSante) => RendezVous | null | undefined;
}

/** Tout utilisateur connecté voit ce raccourci. */
const TOUS = (user: User | null) => user !== null;

/**
 *  L'adresse de la relance syndic — **une seule écriture**.
 *
 *  Deux endroits y menaient : le compteur « N relances » de la pastille Espace
 *  CS et un bandeau d'alerte du tableau de bord. Le bandeau est parti le
 *  31/10/2026 (#2397) — il redisait la pastille, en prenant la place d'une
 *  carte. Un onglet EST une adresse (`project_onglet_est_une_adresse`) : la
 *  constante reste la donnée, pas une chaîne qu'on retape.
 */
const HREF_RELANCE_SYNDIC = '/espace-cs/reporting?vue=relance';

export const RACCOURCIS: Raccourci[] = [
	{
		id: 'tickets',
		libelle: 'Affaires',
		href: '/tickets',
		icone: 'ticket',
		visible: TOUS,
		//  `tickets_ouverts`, et non plus un décompte reconstruit dans la page sur
		//  le fil déjà filtré : le nombre changeait quand l'utilisateur filtrait
		//  son fil, seul de la rangée à bouger. Le compteur serveur applique
		//  désormais `ticket_visible` — un résident y lit ses affaires, pas celles
		//  de la résidence.
		compteurs: (s) => [
			{ valeur: s.tickets_ouverts },
			//  Calculé par le serveur depuis toujours, affiché nulle part avant #2397.
			{
				valeur: s.tickets_urgents,
				ton: 'urgent',
				libelle: (n, tn) => tn('{n} urgente', '{n} urgentes', n),
			},
		],
	},
	{
		id: 'calendrier',
		libelle: 'Calendrier',
		//  Le Calendrier est le filtre « Calendrier » d'Affaires (#1092, 23/09/2026) ;
		//  la pastille montre le PROCHAIN rendez-vous et mène à lui (#2397).
		href: '/tickets?nature=calendrier',
		icone: 'calendar',
		visible: TOUS,
		compteurs: () => [],
		agenda: (s) => s.rendez_vous,
	},
	{
		id: 'sondages',
		libelle: 'Sondages',
		href: '/sondages',
		icone: 'bar-chart-3',
		visible: TOUS,
		compteurs: (s) => [{ valeur: s.sondages_actifs }],
	},
	//  🔴 La pastille « Actualités » est partie le 31/10/2026 (#2397) : elle menait
	//  au filtre « Actualité » de la page Affaires, sans compteur — un module qui
	//  n'existe plus depuis #1092, annoncé comme s'il existait.
	{
		id: 'espace-cs',
		libelle: 'Espace CS',
		href: '/espace-cs',
		icone: 'shield-check',
		variante: 'cs',
		//  Le modérateur que le SERVEUR désigne (`est_moderateur`, #2633) — la même
		//  réponse que le garde de la page et que l'app iOS.
		visible: (u) => u?.est_moderateur ?? false,
		compteurs: (s) => [
			{ valeur: s.validations_cs, ton: 'urgent' },
			{
				valeur: s.tickets_relance_syndic,
				ton: 'orange',
				libelle: (n, tn) => tn('{n} relance', '{n} relances', n),
				href: HREF_RELANCE_SYNDIC,
			},
		],
	},
	{
		id: 'admin',
		libelle: 'Admin',
		href: '/admin',
		//  L'icône de la page Admin dans la navigation — la rangée ne s'invente
		//  pas un second symbole pour la même destination.
		icone: 'sliders-horizontal',
		variante: 'admin',
		//  `/admin` est fermé au CS non-admin par son layout : la pastille dit
		//  exactement ce que le garde de la page décide.
		visible: (u) => aRole(u, 'admin'),
		compteurs: (s) => [{ valeur: s.validations_admin, ton: 'urgent' }],
	},
];

/** Les raccourcis que cet utilisateur a le droit de voir, dans l'ordre de la table. */
export function raccourcisVisibles(user: User | null): Raccourci[] {
	return RACCOURCIS.filter((r) => r.visible(user));
}
