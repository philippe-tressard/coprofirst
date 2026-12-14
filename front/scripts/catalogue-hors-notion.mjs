/**
 * **Les emplois hors notion** du catalogue anglais : une clé où un mot du glossaire
 * (`api/app/contrat/glossaire.json`) ne désigne pas sa notion, déclarée avec sa raison
 * (`lib-catalogue.fautesDuCatalogue`, règle 4). Une entrée qui cesse de servir est refusée.
 *
 * Rangées hors de `check-catalogue.mjs` le 12/12/2026 (#3368) : les notions que #3358 et
 * #3362 ont tranchées entrent au glossaire, et un mot français y porte souvent une autre
 * notion — « objet » (l'objet d'un courriel ou d'une annonce), « ordre » (une suite, une
 * consigne), « signaler » (un accès perdu). Les apps tiennent la même liste pour leurs
 * textes (coprofirst-android, `HORS_NOTION` de `scripts/test_traductions.py`).
 */

/** Glossaire v2 (#3344) : une clé où un mot du glossaire ne désigne pas sa notion. */
export const GLOSSAIRE_HORS_NOTION = {
	'Le présent a donné son accord sans pouvoir valider lui-même. Dites comment, s’il y a lieu : c’est journalisé et cité au compte rendu.':
		'le verbe « pouvoir », pas un pouvoir d’AG (11/12/2026)',
	"Gestion des accès délégués pour les proches aidants : un proche peut consulter à votre place ce qui vous est adressé, sans pouvoir agir en votre nom ni que cela constitue une procuration d'assemblée générale.":
		'le verbe « pouvoir », pas un pouvoir d’AG (11/12/2026)',
	'CS/SYN.':
		'abrégé de gouttière (une réunion, « MTG ») : CS n’a pas de forme courte au glossaire (11/12/2026)',
	//  Les notions de #3358 et #3362, au glossaire depuis #3368 (12/12/2026).
	'Objet :': 'l’objet d’un courriel (« subject »), pas un objet remis (#3368)',
	"Fusionnez seulement les affaires qui portent le {besoin} sur le {perimetre}. Leurs suites rejoindront {numero} dans l'ordre chronologique, elles seront closes en même temps ({etat}), et la synthèse de clôture les couvrira toutes. Une fusion ne se défait pas.":
		'une suite ou une consigne (« order »), pas l’ordre d’affichage (#3368)',
	"L'objet": 'l’objet d’une annonce (« item »), pas un objet remis (#3368)',
	"Décrivez l'objet, son état, conditions de remise…":
		'l’objet d’une annonce (« item »), pas un objet remis (#3368)',
	"L'assistant lit tous les fichiers Markdown joints, mis bout à bout dans l'ordre d'ajout. Un fichier part dès qu'on le choisit, et se retire d'une croix.":
		'une suite ou une consigne (« order »), pas l’ordre d’affichage (#3368)',
	'À titre d’information : ces parts sont lues dans le règlement de copropriété. Ce que vous payez, seuls les appels de fonds et les comptes tenus par le syndic le disent.':
		'la locution « à titre », pas un titre (#3368)',
	'Signaler perdu': 'un accès déclaré perdu (« report lost »), pas la modération (#3368)',
	'Signaler cet accès comme perdu ?':
		'un accès déclaré perdu (« report lost »), pas la modération (#3368)',
	'Signalement enregistré': 'un accès déclaré perdu (« report lost »), pas la modération (#3368)',
	"Un courriel d'affaire (au syndic, au conseil) part de cette adresse, et la réponse y revient : elle se rattache à l'affaire par son numéro « Affaire #TK-… » dans l'objet. La boîte qui la reçoit doit être celle de la {reception} ci-dessous (un alias qui y aboutit convient). {vide} : l'adresse des messages qui appellent une réponse.":
		'l’objet d’un courriel (« subject »), pas un objet remis (#3368)',
	'Vos badges Vigik : ceux que vous détenez (tableau ci-dessous), vos demandes (bouton « + Nouvel accès », en haut à droite, pour obtenir un badge supplémentaire) et vos déclarations (bouton « + Déclarer un accès », pour signaler un badge que vous détenez déjà). <a href="/faq#badge-prix" style="font-size:.85rem">Quel prix pour un badge ou une télécommande ?</a>':
		'déclarer un accès détenu, pas la modération (#3368)',
	'Vos télécommandes de parking : celles que vous détenez (tableau ci-dessous), vos demandes (bouton « + Nouvel accès », en haut à droite, pour obtenir une télécommande supplémentaire) et vos déclarations (bouton « + Déclarer un accès », pour signaler une télécommande que vous détenez déjà). <a href="/faq#badge-prix" style="font-size:.85rem">Quel prix pour un badge ou une télécommande ?</a>':
		'déclarer un accès détenu, pas la modération (#3368)',
	'Achetez, vendez ou donnez des objets entre résidents.':
		'l’objet d’une annonce (« item »), pas un objet remis (#3368)',
	"La référence gravée sur l'objet, telle qu'elle s'y lit.":
		'un accès (badge, télécommande) de l’inventaire, pas un objet remis au locataire (#3368)',
	"Qui a l'objet en main, s'il est connu. Il en est prévenu dans l'application.":
		'un accès (badge, télécommande) de l’inventaire, pas un objet remis au locataire (#3368)',
	"elle ne se déduit jamais de l'ordre.":
		'une suite ou une consigne (« order »), pas l’ordre d’affichage (#3368)',
	'plus ancienne que celle qui tourne, c’est un ordre d’y revenir, sûr une version à la fois, les migrations n’étant compatibles qu’avec la précédente.':
		'une suite ou une consigne (« order »), pas l’ordre d’affichage (#3368)',
	'Rien à signaler.': 'la locution « rien à signaler » (#3368)',
	'Ce texte est identique au prompt d’origine, mais il en est une {copie} : il ne suivra pas ses évolutions. « Rétablir le prompt d’origine » vide le champ, et c’est alors la version livrée par l’application qui sert':
		'les changements d’un texte (« changes »), pas la catégorie du fil (#3368)',
	'(sans objet)': 'l’objet vide d’un courriel (« no subject ») (#3368)',
	"Les {limite} derniers messages reçus à l'adresse des affaires, du plus récent au plus ancien. Un message refusé n'est pas perdu : corrigez ce que le motif indique (le plus souvent le numéro d'affaire dans l'objet), puis transférez-le de nouveau. Un message {aClasser} vient d'un correspondant connu sans désigner d'affaire : ouvrez-le pour le rattacher à une affaire, en créer une ou l'écarter.":
		'l’objet d’un courriel (« subject »), pas un objet remis (#3368)',
};

/** Glossaire v2 (#3344) : une traduction où une forme retirée désigne une autre notion. */
export const RETIREES_HORS_NOTION = {};
