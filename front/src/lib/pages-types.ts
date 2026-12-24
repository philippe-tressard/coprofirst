/**
 * Ce qu'est une page, un onglet, un sous-onglet — la FORME des deux tables, `pages.ts` et
 * `pages-roles.ts`, qui en portent le contenu. Sortie de `pages.ts` le 24/12/2026 (#4026) :
 * la table passait le plafond de modularité avec l'onglet « Ma fiche ». `pages.ts` la
 * réexporte : un écran n'importe que lui.
 */
import type { AccesMenu } from '#lib/acces-menu.ts';

export interface OngletDef {
	id: string;
	label: string;
	descriptif: string;
	/**
	 * L'URL dédiée de cet onglet — celle qu'on copie dans la barre d'adresse et
	 * qu'on envoie à un voisin. Elle est ABSOLUE (elle commence par `/`) et non
	 * relative à la page : les trois rubriques de la Communauté vivent à la racine
	 * (`/annonces`), les vues d'un même objet sous leur page (`/calendrier/kanban`).
	 *
	 * La règle, arbitrée le 05/09/2026 : **plate quand l'onglet est un CONTENU,
	 * imbriquée quand il est une VUE**. `/kanban` ou `/archives` seuls ne disent
	 * pas de quoi ils parlent ; `/annonces` si.
	 *
	 * ⚠️ La route de l'onglet par défaut est celle de la page (`href`) : sans quoi
	 * l'entrée de menu et le premier onglet seraient deux adresses pour le même
	 * écran, et `test_liens_front.py` refuse.
	 *
	 * ⚠️ Une seule page garde la forme `?onglet=` : l'administration (« sauf
	 * admin », demandé le 05/09/2026). Sa route est donc `/admin?onglet=<id>`,
	 * et `/admin` pour l'onglet par défaut — l'adresse réelle, que la page lit.
	 */
	route: string;
	/**
	 * Le GROUPE de l'onglet, quand la rangée se partage en groupes nommés —
	 * l'administration seule, rangée par niveau en six groupes (#2062).
	 * `BarreOnglets` rend alors deux rangées : les groupes, puis les onglets du
	 * groupe actif. Les onglets d'un même groupe se suivent dans la table.
	 */
	groupe?: string;
	/** Les sous-onglets, quand l'onglet en porte une rangée (un seul cas : les
	    baux de la gestion locative). Ils ont une URL, pas d'entrée dans la
	    configuration éditable — l'administration n'ordonne et ne renomme que les
	    onglets de premier niveau. */
	sous?: SousOngletDef[];
	/**
	 * À qui cet onglet est RÉSERVÉ, quand sa route d'API refuse les autres.
	 *
	 * 🔴 Déclaré ici, avec l'onglet, et pas dans la page (#1039). L'onglet
	 * « Carnet d'entretien » s'affichait à un locataire alors que
	 * `api/app/routers/carnet.py` lui répond 403 : la page rendait sa rangée sans
	 * rien masquer, et rien ne pouvait le signaler — il n'y avait aucun endroit
	 * où la réservation était *écrite*. Elle l'est maintenant là où l'onglet est
	 * défini, donc celui qui en ajoute un la voit.
	 *
	 * `BarreOnglets` s'en charge ensuite, des deux côtés : il retire l'entrée ET
	 * ramène sur l'onglet par défaut si l'adresse est ouverte directement.
	 *
	 * ⚠️ Pour un masquage qui dépend des DONNÉES et non du rôle — « Gestion
	 * locative » n'apparaît que si le lot a des baux — c'est la prop `masques`
	 * de la page, qui seule peut le savoir.
	 *
	 * ⚠️ Masquer ne protège rien : le serveur tranche. Cela évite de tendre une
	 * entrée qui mène à une erreur.
	 *
	 * 🔒 `npm run lint:onglets-reserves` confronte chaque valeur ici à la
	 * dépendance d'auth du routeur qui la justifie.
	 */
	//  `nonGestionnaire` : ni syndic ni mandataire — la Communauté hors de l'Avis
	//  (#2075), que `utils/communaute.exiger_acces` refuse à leur profil.
	reserve?: 'proprioOuCS' | 'nonLocataire' | 'operateur' | 'nonGestionnaire';
	/**
	 * Sur une page `reserveeAdmin`, l'onglet que l'**opérateur** de la plateforme
	 * ouvre aussi quand il n'est pas administrateur — sa supervision, et rien
	 * d'autre (#2029). La règle se lit dans `#lib/onglets-ouverts`.
	 */
	ouvertOperateur?: true;
}

/** Un sous-onglet : une URL et rien d'autre. Son libellé vit dans l'écran, qui
    est le seul à savoir ce qu'il compte (« Baux actifs (3) »). */
export interface SousOngletDef {
	id: string;
	route: string;
}

export interface PageDef {
	/** Identifiant de configuration : clé `page_config_<id>` et entrée de `pages_order`. */
	id: string;
	/** Route du menu, ou `null` pour une page sans entrée de navigation. */
	href: string | null;
	/** Le public qui voit l'entrée du menu, exigé avec `href` (`#lib/acces-menu`, #2969). */
	acces?: AccesMenu;
	/** Nom de la page dans l'écran « Descriptif pages ». */
	nom: string;
	/** Titre affiché en tête de la page. */
	titre: string;
	/** Libellé dans le menu de navigation. */
	navLabel: string;
	icone: string;
	descriptif: string;
	onglets?: OngletDef[];
	/**
	 * Page de l'administration : un compte qui n'est pas administrateur n'y voit
	 * que les onglets `ouvertOperateur` — l'opérateur seul l'ouvre ainsi (#2029).
	 */
	reserveeAdmin?: true;
}
