# Registre des arbitrages d'interface — 5Hostachy

Ce qui a été **tranché**, quand, sur quel ticket, **pourquoi**, et ce qui a été
**écarté**. La règle se développe dans `SKILL.md` (le « § » de chaque entrée) ; ce
registre ne dit que la décision, sa provenance et ce qu'elle interdit de refaire.
📖 `standards/12-documentation.md` §4 (le pourquoi, daté) et §5 (journal de décisions).

**Quand l'ouvrir : avant toute modification d'écran, de composant ou de libellé**
(étape 1 de la règle d'uniformisation de `SKILL.md`). La liste, puis la notion :

```bash
grep -n "^### n° [0-9]" .claude/skills/ux-patterns/ARBITRAGES*.md
grep -n -i "<notion>" .claude/skills/ux-patterns/ARBITRAGES*.md
```

**Le registre est scindé par tranche de numéros** (18/12/2026, à son plafond de 700
lignes, #2910) : les n° 1 à 49 vivent dans [`ARBITRAGES-001-049.md`](ARBITRAGES-001-049.md),
les n° 50 à 79 dans [`ARBITRAGES-050-079.md`](ARBITRAGES-050-079.md), les suivants ici. D'où
l'astérisque des deux commandes. Une tranche se ferme quand ce fichier approche 480 lignes
(un fichier saturé, #3459) ; `lint:arbitrages` les lit toutes (`TRANCHES`).

## Quand une demande défait une entrée

1. **Le dire avant d'agir** : le numéro, la date, le pourquoi. Une demande peut défaire
   un arbitrage — encore faut-il que ce soit su.
2. Si l'utilisateur maintient : **nouvelle entrée** (numéro suivant), l'ancienne passe
   `remplacé par n° X`. **Jamais d'effacement** : elle dit ce qu'on a déjà essayé.
3. Un arbitrage se rend **par l'utilisateur** ; une règle que j'ai dérivée seule se note
   « non dit » ou « règle dérivée », et se rediscute plus librement (`standards/01` §1).

## Le format

```
### n° N · <statut> — <la décision, en titre court>
<date> · <ticket> · <par> · <§ de SKILL.md>
- **Décidé** : ce qui vaut aujourd'hui.
- **Pourquoi** : le constat ou la citation qui l'a fait naître.
- **Écarté** : ce qui a été essayé ou proposé, et refusé (si quelque chose l'a été).
- **Tenu par** : le contrôle qui le fait respecter — ou « aucun garde-fou nommé ».
- **Historique** : les révisions datées (s'il y en a).
```

| Statut | Sens |
|---|---|
| `en vigueur` · `révisé` | s'applique ; pour `révisé`, l'Historique dit ce qui a changé |
| `remplacé par n° X` | **historique** : ne plus l'appliquer, lire le n° X |
| `à arbitrer` | deux entrées, ou la skill et le code, divergent : question pour l'utilisateur |
| `ouvert` | question posée, **non tranchée** — ce n'est PAS une décision |

**Ticket** : `#N` (issue ou PR), `sans ticket` + version, ou `non retrouvé` — jamais un
numéro supposé. **Aucun nom de personne** (dépôt public) : « l'utilisateur ».
**Les n° 1 à 21** sont ceux de l'ancien tableau « Ce qui est tranché » de `SKILL.md`,
cités ailleurs (« arbitrage n° 21 », `CLAUDE.md`). Un numéro ne se réutilise jamais.

🔒 **Garde-fou : `npm run lint:arbitrages`** (`front/scripts/check-arbitrages.mjs`, en CI). Il refuse un titre hors forme,
un statut inconnu, un numéro sauté ou répété, une entrée sans provenance, « Décidé », « Pourquoi » ou « Tenu par »
(sauf `ouvert` et `remplacé`), un `remplacé par n° X` vers une entrée absente, tout « arbitrage n° N » cité dans le dépôt
vers un numéro absent, et un `lint:*` ou un fichier de test de « Tenu par » qui n'existe pas. `--selftest` prouve chaque refus.

---

### n° 80 · en vigueur — La saisie d'une affaire : Essentielle ou Complète, et « Plus de détails »
08/11/2026 · #2595 · l'utilisateur · §0
- **Décidé** : deux saisies du même formulaire, réglées au Profil sur le COMPTE (`NULL` = Essentielle, pour tous les rôles, calculé par l'API — « Selon mon rôle » retiré le 08/11/2026 sur demande de l'utilisateur : deux pastilles, Essentielle et Complète). En Essentielle, les sections non essentielles pour la catégorie (`SECTIONS_ESSENTIELLES_PAR_CATEGORIE`) se rangent, à leur rang, dans UN groupe plié en fin de formulaire, « Plus de détails (n sections) » ; celles que la nature ou le rôle éteint n'y paraissent pas. Le groupe s'ouvre d'office en correction si une section rangée porte une valeur. Une phrase discrète en tête du formulaire dit la saisie et renvoie au Profil.
- **Pourquoi** : « rendre plus facile la saisie d'une nouvelle affaire » — les champs essentiels d'abord, par type d'affaire. Les sections grisées du n° 51 resteraient 8 à 10 à l'écran : rien ne serait simplifié.
- **Écarté** : les sections grisées à leur rang (n° 51 reste en vigueur pour la saisie Complète et pour les sections sans objet selon la nature) ; un défaut écrit à l'inscription ; « Selon mon rôle » (Complète d'office pour le conseil, retiré le 08/11/2026) ; un mode par appareil (cookie, comme le thème) ; « Simplifiée / Standard » (« simplifiée » sous-entend que l'autre est compliquée).
- **Tenu par** : `api/tests/test_saisie_affaire.py`, `test_saisie_affaire_concordance.py` (table du front ⇄ de l'API), `e2e/saisie-affaire.spec.ts`.

### n° 81 · en vigueur — Au fil, une affaire datée porte sa vignette d'ÉCHÉANCE dans la gouttière
10/11/2026 · — · l'utilisateur, sur maquette (C « Échéance », parmi cinq) · §3
- **Décidé** : la gouttière d'une carte du fil dont l'affaire a une date se lit de haut en bas — l'heure de la nouvelle, le classement (« CAL. »), puis la vignette : le DÉLAI d'abord (« J-8 », « Jour J », « En cours », « Passé »), la ou les dates dessous (« mar. 17 nov. », puis « → 19 nov. » si la fin tombe un autre jour). Une affaire CLOSE n'a plus de délai, la date seule. Au téléphone, la vignette se couche sur la ligne de la gouttière. Le délai est SERVI (`meta.affaire.echeance`, `utils/echeance_affaire`, jours civils de Paris) ; l'écran ne compte pas les jours.
- **Pourquoi** : « fais apparaître la ou les dates en vignette » — la carte disait quand on en avait parlé, pas quand ça se passe ; le délai répond d'abord à « est-ce bientôt ? ».
- **Écarté** : A, la feuille d'éphéméride (un étage de plus, une plage l'élargit) ; B, la pastille teintée (peu de relief) ; D, la frise (la plus haute) ; E, l'icône qui porte le jour (dérogeait à l'ordre demandé, « +1 » pour une plage) ; un délai compté dans l'écran (l'app iOS ne l'aurait pas, #2501).
- **Tenu par** : `api/tests/test_echeance_affaire.py`, `front/e2e/echeance-gouttiere-fil.spec.ts`.

### n° 82 · en vigueur — Le périmètre s'arrête au niveau 3, et le sélecteur y descend
10/11/2026 · #2626 · l'utilisateur, capture d'Admin › Périmètres à l'appui · §2
- **Décidé** : l'arborescence compte trois niveaux au plus — « Bâtiment 1 » (1), « Logement » (2), « Terrasses Balcons » (3) ; un regroupement racine (« Bâtiments ») ne compte pas. Le serveur refuse tout geste qui poserait un niveau 4 (création, parent ou `selectionnable` modifiés, flèche →, copie) et sert `niveau`, `niveaux_libres`, `hauteur` : l'écran retire « + » au niveau 3, grise la flèche, écarte les cibles de copie trop basses. Un nœud plus profond écrit avant la règle reste, sans bloquer le reste. Dans le formulaire, un niveau 2 qui a des espaces s'ouvre sur une seconde rangée « Préciser dans … », avec la même règle de clic, le même chevron et le même résumé qu'un bâtiment ; le libellé porte tout le chemin (« Bât. 1 › Logement › Terrasses Balcons »).
- **Pourquoi** : « interdire de niveau 4 ou plus » ; « autoriser un niveau 3 similaire au niveau précédent ». Qualifié par son seul parent, un espace de niveau 3 se lisait « Logement › Terrasses Balcons » dans tous les bâtiments — le défaut des toits du 18/08/2026, un niveau plus bas.
- **Écarté** : compter le regroupement (« Bâtiment 1 » serait au niveau 2) ; supprimer ou masquer les nœuds déjà trop profonds (aucun en production le 10/11/2026) ; une règle de clic propre au niveau 3.
- **Tenu par** : `api/tests/test_perimetres_niveaux.py`, `test_perimetre_label_batiment.py` et `npm run lint:libelle-perimetre` (même chaîne de niveau 3), `front/e2e/perimetre-niveau-3.spec.ts`.

### n° 83 · révisé — « Répondre » vit sous le fil des messages, « Ajouter une suite » s'écrit sur la carte
15/11/2026 · #2733 · l'utilisateur, sur maquette (A « Libellés écrits », parmi cinq, 14/11/2026, #2723) · §3
- **Décidé** : la carte d'une affaire porte « + Ajouter une suite » écrit (« Suite » sous 480 px), et plus aucune icône Répondre. Répondre (ou ↩️ Rouvrir la discussion) n'est offert que par le bouton sous le fil des messages de la page de l'affaire (`FilMessagesTicket`, règle `gesteReponse`). La liste n'ouvre plus le formulaire à distance (`?repondre=1` retiré).
- **Pourquoi** : « l'icône répondre et l'icône ajouter une suite sont trop confusantes ; j'ai par erreur fait répondre au lieu d'une suite » — deux icônes muettes côte à côte, même taille, même couleur.
- **Écarté** : B, Répondre en champ dans le fil (la tête garde « Suite » seul, à peu près ce qui est retenu, sans le champ toujours ouvert) ; C, un menu « + Ajouter » (un clic de plus pour les deux gestes courants) ; D, deux familles visuelles (deux codes à apprendre) ; E, le choix au moment d'écrire (un clic de plus, un défaut qui peut tromper). Remplace l'icône 💬 de la carte posée le 23/10/2026.
- **Tenu par** : `front/e2e/repondre-sous-le-fil.spec.ts`, `front/e2e/message-corriger-supprimer.spec.ts`.
- **Historique** : 16/12/2026 — « Répondre » revient sur la carte, écrit en toutes lettres sous chaque réponse de la Suite, et rouvre `?repondre=1` vers le formulaire sous le fil (n° 90) ; l'en-tête de carte reste sans icône Répondre.

### n° 84 · en vigueur — Le pliage, sans exception sur l'affaire
22/09/2026 · #1143 · l'utilisateur, à l'écran · §0 « Le pliage »
- **Décidé** : la règle du n° 46 reste (obligatoire → déplié, facultatif → plié, un écart exige `exceptionPliage`, une valeur autre que le défaut rouvre), mais l'affaire n'a plus aucune exception : Pièces jointes est PLIÉE comme toute section facultative (21/09), Au nom de DÉPLIÉE comme toute section obligatoire (22/09). Les exceptions d'autres entités se lisent dans leur déclaration (`exceptionPliage`, avec sa raison), jamais recopiées ici ni dans `SKILL.md`.
- **Pourquoi** : « pour éviter toute exception » ; une section marquée d'un astérisque qui arrive fermée demande de l'ouvrir pour voir qu'il n'y a rien à y faire, et un formulaire aux sections toutes ouvertes n'est pas lisible au pouce.
- **Écarté** : les deux exceptions du n° 46 (Au nom de pliée, Pièces jointes dépliée).
- **Tenu par** : `npm run lint:etats` (une exception qui manque ou qui ne sert plus échoue).
- **Historique** : entrée écrite le 23/11/2026 (#2966) — le changement du 21–22/09 n'en avait pas, et le n° 46 se lisait toujours comme en vigueur.

### n° 85 · en vigueur — Sur un fond sombre, le logo de sa variante sombre
09/11/2026 (v3.77.0) · #2612 · non retrouvé · non écrit dans `SKILL.md`
- **Décidé** : l'administration peut téléverser une seconde image, `site_logo_sombre` (`GET /config/logo?variante=sombre`), qui sert partout où le logo se pose sur un fond sombre — l'écran au thème sombre, l'en-tête des courriels, de la fiche arrivant et des affiches de hall, la page de garde et le menu du manuel ; l'onglet, l'icône de l'application et les rapports sur fond blanc gardent le logo. Sans aucun logo, le fond sombre reçoit le dessin neutre « Ivoire » ; un logo téléversé sans sa variante reste lui-même — on ne devine pas le dessin d'une résidence. « Sans exception » : toute surface sombre nouvelle suit la même règle.
- **Pourquoi** : un logo composé sur fond blanc porte ce fond avec lui ; au thème sombre, on voyait un cadre blanc.
- **Écarté** : non dit.
- **Tenu par** : aucun garde-fou nommé.
- **Historique** : entrée écrite le 23/11/2026 (#2980), d'après `api/app/utils/logo.py` et `routers/config_logo.py`.

### n° 86 · en vigueur — Télémétrie : « sans le gestionnaire », une case, et seulement si elle écarte quelque chose
03/10/2026 · #1652 · non retrouvé · non écrit dans `SKILL.md`
- **Décidé** : sur la rangée des vues de la télémétrie, une case à cocher « Sans le gestionnaire du site » écarte ses visites ; le serveur ne la propose que si elle écarte quelque chose (`filtre_gestionnaire.propose`, lu par `filtrePropose` dans `OngletTelemetrie.svelte`), sinon une ligne le dit (`gestionnaire_designe`) ; sur mobile, elle passe sous la rangée. « Indicateurs » et « Fréquentation » ne font qu'une section, dépliée à l'arrivée. Livré de v2.98.0 à v2.99.4.
- **Pourquoi** : non retrouvé.
- **Écarté** : deux pastilles « avec / sans » sur la rangée (v2.98.0), remplacées par la case.
- **Tenu par** : aucun garde-fou nommé.
- **Historique** : entrée écrite le 23/11/2026 (#2980), d'après le composant.

### n° 87 · en vigueur — Écrans non visités : vues Mois et Année seulement
04/10/2026 · #1630 · non retrouvé · non écrit dans `SKILL.md`
- **Décidé** : la liste des écrans non visités ne s'affiche que sur les vues Mois et Année de la fréquentation (`FrequentationTelemetrie.svelte`, `EcransNonVisites.svelte`).
- **Pourquoi** : sur une journée, presque tout écran est « non visité » (commentaire de `FrequentationTelemetrie.svelte`). Livré en v2.102.0.
- **Écarté** : non retrouvé.
- **Tenu par** : aucun garde-fou nommé.
- **Historique** : entrée écrite le 23/11/2026 (#2980), d'après les composants.

### n° 88 · révisé — Fiche d'accueil : cartes à bandeau, un nom par ligne
27/11/2026 · #3144 · l'utilisateur, sur maquette (E4 « Bandeau de bâtiment », parmi cinq), puis sur la fiche d'une installation réelle · non écrit dans `SKILL.md` (document imprimé, pas un écran)
- **Décidé** : le conseil et le syndic s'impriment en cartes blanches à bandeau, d'**une seule couleur** (la principale de la palette) — le bâtiment pour le conseil, la **fonction** du contact pour le syndic. Un membre du conseil s'écrit en trois lignes : nom, étage en toutes lettres (« 2ème étage »), puis son rôle en **vignette** (« Gestionnaire du site », « Président ») ; le contact principal du syndic porte la vignette « Interlocuteur principal ». **Chacun, conseil ou syndic, a sa photo devant son nom quand il en a une**, comme à l'Annuaire ; sans photo, rien — pas de pastille d'initiales. Le cabinet et son adresse montent dans le titre de section. **Un nom s'écrit en entier, sur une ligne** : **une** taille pour tous les noms du document, conseil **et** syndic, la plus grande où chacun tient dans sa carte, photo comprise (14,5 px au plus, 12,5 px au moins) ; jamais d'initiale à la place du prénom ; un nom qui ne tient pas même au plancher passe à la ligne plutôt que d'être coupé. La place que la page laisse libre se partage en **air avant le conseil, le syndic et les consignes** (marge `auto`), jamais un écart fixe qui ferait déborder la feuille. Les vignettes sont en 9 px, seule exception au plancher de 10,5 px de #2776.
- **Pourquoi** : les noms du conseil « ne ressortaient pas, écrasés avec le reste » ; une maquette sur la fiche réelle a montré qu'en 14,5 px les noms longs passaient à la ligne, et qu'un nom coupé sur deux lignes se lit mal sur papier.
- **Écarté** : le prénom réduit à son initiale quand la photo serre le nom, et une taille par rangée (#3144 → #3151 : « tout doit être identique en termes de police ») ; une teinte par bâtiment (les couleurs du rang dans l'arbre — trop de couleurs sur une feuille) ; noms à 14,5 px quitte à passer à la ligne ; le mot « Étage » devant le numéro seul (« Étage 2ème ») ; le rôle en texte gris italique ; l'étoile ★ devant le contact principal ; un bandeau « Syndic » sur chaque carte ; une carte « Astreinte » (aucune donnée ne la nourrit).
- **Tenu par** : `test_fiche_arrivant_noms.py` (une taille pour le conseil et le syndic, aucun prénom abrégé, passage à la ligne, trois lignes, bandeau et vignette du syndic, la photo de chacun et la place qu'elle prend au nom) ; `test_fiche_arrivant_lisible.py` (`SOUS_LE_PLANCHER`, le plancher des noms, l'air avant les sections).
- **Historique** : entrée écrite avec le lot. 28/11/2026 (#3151) — plus d'initiale, une seule taille de nom pour le conseil et le syndic, photo comprise ; la place libre aère les sections, validé sur capture par l'utilisateur. 12/12/2026 (#3379) — la photo n'était montrée que pour le gestionnaire du site : elle l'est pour tout membre du conseil et tout contact du syndic qui en a une (l'utilisateur : « la photo du CS et du syndic si dispo »).

### n° 89 · en vigueur — Affaire et actualité : un menu « Partager » à la place du 🔗, qui porte l'agenda
28/11/2026 · #3164 · l'utilisateur, sur maquette (H « Partager », parmi dix — https://claude.ai/artifact/RQNbLzLLpGYT6qaFGbUsjd) · §3 « La carte d'AFFAIRE »
- **Décidé** : sur la carte d'une affaire — **toutes**, datées ou non — et sur celle d'une actualité (une affaire, montrée dans la même liste : étendu par Claude pour que la rangée reste la même, à confirmer à l'écran), l'icône « Partager » (`MenuPartage`) tient la place du 🔗 (n° 5) et ouvre : copier le lien, l'envoyer par courriel, puis, pour une affaire que le serveur propose (`agenda_propose` : datée, ni close ni annulée, pas finie), « Ajouter à <l'agenda de l'appareil> » et « Autre agenda… ». Par défaut : Calendrier (fichier `.ics`) sur iPhone, iPad et Safari sur Mac, Google Agenda sur Android, le fichier `.ics` ailleurs (« mon agenda », que le navigateur télécharge) ; puis Google, Outlook.com, Microsoft 365, Yahoo, le fichier. Bulle née de l'icône au bureau ; feuille montée du bas, sur un voile, sous 480 px. Une affaire réservée au conseil n'emporte que titre, dates et lien ; Google et Outlook en ligne reçoivent la description tronquée.
- **Pourquoi** : « ajouter à son agenda, par défaut celui de sa plateforme, mais les autres aussi, avec le maximum d'infos » ; H garde la rangée d'actions à sa longueur et regroupe ce qui fait SORTIR l'affaire.
- **Écarté** : neuf maquettes — une icône de plus après 🔗 (A, et J « choisir une fois puis un clic », recommandée), la vignette d'échéance cliquable (B), un bouton scindé à libellé (C), la liste toujours ouverte (D), un aperçu complet avant l'ajout (E), un bouton dans le corps (F), une capsule en dernière ligne (G), un bandeau d'invitation (I). Le 🔗 en un clic sur l'affaire (le prix de H, accepté). Les autres publications gardent le 🔗 (n° 5).
- **Tenu par** : `e2e/agenda-affaire.spec.ts`, `e2e/partage-courriel-champ.spec.ts` ; `api/tests/test_rendez_vous_agenda.py` (échappement, réservée au conseil, 403, 404) ; `npm run lint:regles-partagees` (la règle `agenda_propose`, servie avec l'affaire).

### n° 90 · en vigueur — « Répondre » s'écrit sous chaque réponse de la Suite
16/12/2026 · #3622 · l'utilisateur, sur maquette (2 « Lien sous le message », parmi quatre) · §3 « La carte d'AFFAIRE »
- **Décidé** : dans la Suite d'une affaire, sous chaque entrée de type réponse (un message de la discussion), un lien écrit « 💬 Répondre » (« ↩️ Rouvrir la discussion » sur une affaire close ; rien sur une affaire absorbée ni une actualité : `gesteReponse`). Il mène à la page de l'affaire, formulaire de réponse ouvert sous le fil, curseur dans le texte (`lienRepondre`, paramètre `repondre`, retiré à l'arrivée). Le bouton sous le fil des messages reste ; l'en-tête de carte ne reprend aucune icône Répondre (n° 83).
- **Pourquoi** : un résident a répondu dans la Suite d'une affaire du conseil ; l'auteur a cherché deux fois sur la carte comment lui répondre, sans trouver le bouton, qui ne vit que sur la page de l'affaire.
- **Écarté** : 1, une icône à côté du drapeau (muette, aussi peu visible qu'avant) ; 3, un bouton unique en bas de la Suite (loin du message auquel on répond) ; 4, la réponse écrite sur place dans la carte (un second endroit où écrire une réponse, à tenir à parité avec la page).
- **Tenu par** : `front/e2e/repondre-depuis-la-suite.spec.ts`, `front/e2e/repondre-sous-le-fil.spec.ts`.

### n° 91 · en vigueur — L'écran dit « Dossier », plus « Affaire »
16/12/2026 · #3643 · l'utilisateur · §15
- **Décidé** : l'objet suivi s'appelle « dossier » partout où on le lit — écran, courriels, cloches, PDF, manuel, README, messages de l'API, prompts de l'assistant, textes livrés en base (migration 0363) —, accords et pronoms au masculin (« Nouveau dossier », « dossier clos », « Lié au dossier »). Le mot vient toujours de la déclaration (`#lib/entites/ticket.ts`, n° 49), qui garde « affaire » dans `libelleAbandonne`. Les états communs à l'actualité et au dossier se disent en tampons invariables : « Épinglé », « Urgent », « Archivé » ; l'abrégé de gouttière devient « DOSS. » ; le dossier se lit « qui le lit », l'actualité « qui la lit ». « Dossier IMAP » devient « Répertoire IMAP ». Restent : les identifiants (`affaire`, `/suivi-affaires`, `TK-…`), l'adresse `affaire@`, la clé `affaire` du glossaire, et le mot dans l'historique déjà écrit ; les sujets « Affaire #TK-… » déjà partis restent reconnus à la relève.
- **Pourquoi** : « affaire » porte des sens parasites (commerciale, judiciaire, « une bonne affaire ») ; « dossier » est le mot du syndic et de la copropriété.
- **Écarté** : garder « affaire ».
- **Tenu par** : `npm run lint:vocabulaire-ecran` (le mot abandonné compris), `api/tests/test_vocabulaire_dossier.py` (code de l'API, catalogue des messages, manuel, README), `test_courriel_reponse_ticket.py` (les trois mots du sujet relevés).

### n° 92 · révisé — Badges et TC : la règle de la copropriété, ses exceptions, un commentaire
18/12/2026 · — · l'utilisateur · §15
- **Décidé** : un nouveau badge Vigik ouvre le ou les bâtiments des lots de son porteur (les logements ; une annexe ouvre sa circulation), plus les accès fixes des badges ; une nouvelle télécommande ouvre les accès fixes des télécommandes. Les accès fixes se règlent par copropriété dans Admin › Copropriété › Périmètres (case « Accès fixes »), jamais en dur. Deux exceptions du conseil, cumulées : le profil du porteur (un lot du conseil n'est pas en « excès ») et la case « Exception décidée par le conseil syndical » posée sur l'objet — ni complété, ni jugé, rangé parmi les exceptions du constat. Un champ « Commentaire » (section Description du cadre, pliée) note un motif ou une difficulté, lu par le conseil seul. Dans le tableau, il prend **sa propre ligne**, pleine largeur, sous l'accès et au-dessus du filet, seulement s'il est rempli — jamais une colonne ; en correction, elle se tait.
- **Pourquoi** : la règle variait d'une copropriété à l'autre, et le constat exigeait déjà les bâtiments de tous les lots que la déduction refusait de poser (« deux bâtiments = on ne sait pas »).
- **Remplace** : « deux bâtiments rendent *on ne sait pas* » (#953) et « proposer, jamais poser » pour les bâtiments des logements (25/10/2026, #2217) ; la section Description de l'accès, « sans objet » depuis #1329.
- **Tenu par** : `api/tests/test_acces_exceptions_cs.py`, `test_acces_constats_telecommandes.py`, `test_acces_portillons.py`, `front/e2e/portes-badge.spec.ts`, `front/e2e/commentaire-sous-ligne.spec.ts`.
- **Historique** : 18/12/2026 — le commentaire quitte sa colonne pour une ligne sous l'accès (l'utilisateur, sur capture : la colonne prenait la place des autres).


### n° 93 · révisé — Épinglé et urgent se lisent pareil à l'accueil et dans Dossiers
18/12/2026 · — · l'utilisateur, sur capture · §3 Règles
- **Décidé** : le liseré rouge d'une carte dit l'urgence de l'affaire (`urgente`, servi) — la même règle sur la carte du Fil (`FluxCard`) que sur celles de la liste (`CarteTicket`, `CarteActualite`) ; le registre (#3169) range la carte dans un bandeau, il ne colore pas son bord. L'épinglé se dit une fois, par la pastille « 📌 Épinglé » : l'épingle flottante (`.pin-badge`) que seule l'actualité portait est retirée. Un dossier épinglé échappe à la fenêtre du Fil comme une actualité : il reste au bandeau « Épinglé » tant qu'il n'est pas clos.
- **Pourquoi** : le même dossier épinglé et urgent avait le liseré dans Dossiers et pas à l'accueil, qui montrait pourtant sa pastille « ⚡ Urgent » ; seule l'actualité épinglée portait l'épingle flottante, en plus de sa pastille.
- **Écarté** : poser l'épingle flottante aussi sur les dossiers (l'épinglé dit deux fois) ; colorer le bord selon le registre dans la liste.
- **Tenu par** : `front/e2e/epingle-urgence-deux-rendus.spec.ts`, `api/tests/test_registre_fil_http.py`.
- **Historique** : 18/12/2026, même soir (#3713) — la pastille seule ne suffisait pas à la liste : la liste Dossiers regroupe aussi ses épinglées sous le bandeau de l'accueil (n° 94). La carte, elle, dit toujours l'épinglé une fois, par sa pastille.

### n° 94 · en vigueur — Dossiers regroupe ses épinglées sous le bandeau « Épinglé » de l'accueil
18/12/2026 · #3713 · l'utilisateur, sur capture (le constat) ; règle dérivée (le regroupement) · §6 Listes
- **Décidé** : l'onglet Liste de Dossiers montre ses affaires épinglées en tête, sous le bandeau « 📌 Épinglé » de l'accueil — un seul composant, `BandeauRegistre` (`BandeauEpingle` jusqu'au n° 129) —, le reste après lui ; l'option décide (`epingleesEnTete`), jamais l'ordre reçu. Pas de bandeau dans une recherche (la liste suit la pertinence), aux Archives, au Kanban ni sur la page d'un dossier. La pastille « 📌 Épinglé » reste sur chaque carte. Le bouton des options garde son sens : il ouvre le panneau, `aria-pressed` y dit « panneau ouvert ».
- **Pourquoi** : « On ne comprend pas que ces 2 affaires sont épinglées » — la liste les tenait en tête sans le dire, et le retrait de l'épingle flottante (n° 93) avait ôté le seul signal fort, qui ne valait que pour les actualités.
- **Écarté** : un état « épinglé » du bouton des options (icône pleine, `aria-pressed`, « Désépingler ») — il n'apparaît que si une option est active, il ne désépingle pas, et `aria-pressed` y dit déjà le panneau ouvert ; un intitulé propre à la liste (« Épinglés ») — les deux écrans diraient la même chose de deux façons.
- **Tenu par** : `front/e2e/epingle-urgence-deux-rendus.spec.ts`.

### n° 95 · en vigueur — Le nombre de suites d'un dossier se lit dans sa gouttière
21/12/2026 · #3853 · l'utilisateur, sur maquette (B « Gouttière », parmi cinq) · §3
- **Décidé** : la carte repliée d'un dossier dit combien de suites il porte, dans sa gouttière, sous le classement — et sous la vignette d'échéance au Fil (n° 81) : une pastille d'une ligne, horloge, nombre, « suite(s) », de la teinte de la carte (`SuitesGouttiere`). Au téléphone, elle se range sur la ligne de la gouttière. Le même composant sur les trois cartes : Fil (`FluxCard`), Dossiers (`CarteTicket`) et actualité de la liste (`CarteActualite`). Zéro suite : rien. Le nombre est SERVI pour le lecteur (`nombre_suites` ; au Fil, `meta.affaire.nombre_suites`, `utils/nombre_suites`) : le « La suite · n » de la carte dépliée, hors synthèse, sans ce que le lecteur a masqué ; l'écran ne compte rien.
- **Pourquoi** : « faire apparaître le nombre de suites sans avoir à ouvrir un dossier ». Sur trois étages (icône, nombre, mot), la pastille grandissait la carte basse : constatée à l'écran, elle passe sur une ligne.
- **Écarté** : A, une pastille « 4 suites » dans la dernière ligne (lue en dernier, mêlée aux autres) ; C, une bulle au bout du titre et « +2 nouvelles » (un suivi de lecture par personne, à chiffrer) ; D, la ligne « La suite · 4 · dernière le… » sous l'aperçu (une ligne de plus par carte) ; E, le compte accolé à « + Ajouter une suite » (contre le n° 83, deux formes selon le droit de répondre).
- **Tenu par** : `api/tests/test_nombre_suites.py` (fiche, liste et fil égaux au fil ouvert, masquage compris), `test_requetes_listes_affaires.py` (une requête pour toute la liste), `front/e2e/suites-gouttiere.spec.ts`.

### n° 96 · en vigueur — Toute affaire close reçoit sa synthèse, sauf un bug
21/12/2026 · #3848 · l'utilisateur · §3
- **Décidé** : la règle du n° 74 vaut toujours, à une exception : une affaire de catégorie Bug, résolue ou annulée, ne reçoit pas de synthèse IA — ni par la file, ni par le bouton du conseil. Une demande déjà en file pour un bug s'annule au passage suivant ; les synthèses de bugs déjà produites sont retirées comme par « Retirer la synthèse » — Suite supprimée, synthèse `annulee`, texte gardé en base (migration 0396, décidé le même jour : « les retirer »).
- **Pourquoi** : « pour la synthèse quand une affaire est terminée, ne la fais pas pour les affaires de type bug (ça n'a rien à voir avec les autres types d'affaires) » — un bug parle du site, pas de la résidence.
- **Écarté** : revenir à « les affaires du carnet seulement » (03/10/2026), que le n° 74 avait remplacé pour une bonne raison.
- **Tenu par** : `test_synthese_eligibilite.py` (`est_bug` lu dans `production` seulement ; un bug clos non produisible).

### n° 97 · en vigueur — Au fil, un bug s'efface : fond neutre, gouttière « BUG » grise
21/12/2026 · #3848 · l'utilisateur, parmi trois allures · §3
- **Décidé** : au fil d'activité (et à ses Archives), la carte d'une affaire Bug prend la forme de la carte archivée — fond neutre sans ombre, pleine au survol et dépliée (`CarteListe discret`, même classe `.attenue`) — et sa gouttière dit 🐛 « BUG » en gris (`--color-text-muted`) au lieu de la nature de l'affaire. La règle est servie (`meta.affaire.discret`, `nature_affaire.discret_au_fil`) : le site et les apps la lisent, aucun ne relit la catégorie. Le contenu de la carte ne change pas. Divergence déclarée (`standards/11` §14) : la liste Dossiers garde la carte pleine d'un bug, la demande portait sur le fil.
- **Pourquoi** : « ces affaires de type bug, pourrais-tu les distinguer plus discrètement dans le fil d'actualité ? » — elles avaient la carte d'un dossier, gouttière orange « DOSS. ».
- **Écarté** : la ligne compacte (titre et pastilles seuls, sans extrait ni vignette) ; la gouttière seule, carte pleine.
- **Tenu par** : `front/e2e/bug-discret-fil.spec.ts` (allure, gouttière, contraste clair et sombre), `api/tests/test_flux_pastilles.py`.

### n° 98 · en vigueur — Le conseil confie les badges du lot tant qu'aucun copropriétaire n'y est inscrit
23/12/2026 · #3934 · l'utilisateur · §15
- **Décidé** : dans Espace CS › Baux, chaque bail en cours a son bouton « 🔑 Accès », qui ouvre les badges du registre posés sur SON lot — le Vigik de l'appartement, la télécommande du parking —, plus ceux que le bail a déjà reçus d'un autre lot. Le conseil les remet au locataire et les reprend, « 🪄 Auto » compris, tant que le lot n'a aucun copropriétaire inscrit (`acces_par_le_conseil`, servi par `appartenance.conseil_decide_des_acces`) ; dès qu'un copropriétaire y est inscrit, la même fenêtre se lit sans case ni bouton, avec « il décide seul de ses badges ». Chaque remise et chaque retour garde son auteur et sa date (`remise_acces`) — la fin du bail aussi —, lus dans « 📁 Historique des badges », plié, au bas de la fenêtre, chez le conseil comme chez le copropriétaire. Chez le copropriétaire, un bail de parking montre l'avertissement Vigik PUIS ses télécommandes (l'avertissement les cachait).
- **Limite connue** : un lot à deux copropriétaires inscrits garde son bail sans bailleur ; ni le conseil ni eux n'y confient de badge. Aucun bail en cours ne s'y trouvait le 23/12/2026.
- **Pourquoi** : « par défaut c'est le CS, mais le copropriétaire est seul maître de ces infos », et « indiquer qui fait quoi pour ne pas perdre l'historique » — `modifie_par_id` ne garde que le dernier geste (n° 92).
- **Écarté** : un objet libre « Vigik » ou « Télécommande » dans l'inventaire du bail (il ne serait pas le badge du registre, et la fenêtre du locataire ne le verrait pas) ; les badges de tous les lots de la personne (elle se regroupe par nom, homonymes compris) ; le conseil décidant sur un lot à deux copropriétaires inscrits sans bailleur — on ne choisit pas pour eux.
- **Remplace** : l'e2e « sans bailleur inscrit, le bail n'offre pas les badges à confier » (#3778) ; le bouton « Accès » de l'en-tête de la personne, côté conseil, qui ouvrait les badges du membre du conseil lui-même.
- **Tenu par** : `api/tests/test_acces_par_le_conseil.py`, `front/e2e/badges-du-lot.spec.ts`.

### n° 99 · en vigueur — Le conseil accueille un locataire une fois, et choisit d'envoyer son nom au groupe
23/12/2026 · #3935 · l'utilisateur · §15
- **Décidé** : dans Espace CS › Baux, le bloc d'une personne porte « 👋 Message de bienvenue » : le texte de l'annonce d'arrivée, publié au fil d'actualité, et au groupe WhatsApp si la case est cochée — cochée d'avance depuis le n° 131. Une fois par PERSONNE, jamais par lot ni deux fois : le serveur retient l'envoi (`bienvenue_le`, lu sur tous ses baux) et refuse le second ; le bouton disparaît quand il a servi, quand le locataire a publié sa propre annonce, ou deux mois après sa plus ancienne entrée connue (#3973, demandé le 23/12/2026 ; `arrivee_ancienne`, servi, et le serveur refuse alors l’envoi ; une entrée inconnue laisse le bouton). Accueilli puis inscrit, il n'en publie pas une seconde (reconnu à son compte, à son nom complet ou, sans prénom saisi, à son nom de famille dans le même bâtiment). Le message dit le nom et le bâtiment du logement, jamais l'étage, le lot, le courriel ni le téléphone. L'auteur est le locataire s'il a un compte (il lit et corrige sa présentation), sinon le membre du conseil.
- **Lien du groupe** (23/12/2026, #3969, l'utilisateur) : il mène aux consignes de la résidence (`/consignes`, qui passe par la connexion), pas à la fiche de l'actualité, que le message dit déjà en entier.
- **Limite connue** : deux homonymes sans compte sont une seule personne, comme à l'écran ; supprimer le bail efface la mémoire de l'envoi ; sans compte, l'intéressé ne corrige pas l'annonce lui-même, il le demande au conseil.
- **Pourquoi** : « le CS peut émettre un message de bienvenue… dans le fil d'actualité, dans le WhatsApp (optionnel)… impossible de lancer ce message 2 fois de suite ».
- **Écarté** : un bouton par bail (trois lots, trois messages) ; le groupe coché d'office (lu par toute la résidence, le bâtiment visé n'y restreint rien) ; l'étage au groupe (la personne ne l'a donné que pour l'application).
- **Remplace** : « une annonce nominative n'a pas à quitter l'application » (`utils/annonce_arrivee`, #821) — vrai encore pour l'annonce que publie l'arrivant. La politique de confidentialité le dit (migration 0400).
- **Tenu par** : `api/tests/test_bienvenue_locataire.py`, `front/e2e/bienvenue-locataire.spec.ts`.

### n° 100 · en vigueur — Les badges se lisent et se déplacent sous leur bail
23/12/2026 · #3955 · l'utilisateur · §15
- **Décidé** : sous chaque bail en cours (Espace CS › Baux et Mes lots › Gestion locative), les Vigik et télécommandes du lot, avec où ils sont — « Chez locataire », « Chez bailleur » — et le geste qui les déplace : « Remettre au locataire », « Rendre au bailleur ». Mêmes droits que la fenêtre « 🔑 Accès » (n° 98), qui garde le choix parmi tous les lots et l'historique. Un badge « chez le locataire » que ne porte aucun bail (l'import, la déclaration du locataire) se remet et se rend depuis le bail de SON lot, et « Tout récupérer » le prend aussi : le bouton et la route visent le même ensemble, et l'avis dit ce que le serveur a rendu (#3962). La vignette d'un lot y dit sa nature — « Logement », comme « Cave » et « Parking » (`libelle_nature`). Les lots d'une personne se rangent logement d'abord, puis caves, puis parkings, par numéro dans chaque nature : l'ordre est SERVI (`utils/ordre_baux`).
- **Pourquoi** : « affiche les Vigik/TC déjà affectés, et donne la possibilité de les réaffecter au bailleur » ; ces badges hors bail étaient refusés, « Déjà affecté à un autre bail », alors qu'aucun bail ne les tenait.
- **Écarté** : ouvrir au conseil les lots dont un copropriétaire est inscrit (contre le n° 98) ; le type complet « Appartement – T3 » sur la vignette.
- **Tenu par** : `api/tests/test_badges_sous_le_bail.py`, `api/tests/test_ordre_baux.py`, `front/e2e/badges-du-lot.spec.ts`.

### n° 101 · en vigueur — La date d'entrée d'un bail est facultative
23/12/2026 · #3956 · l'utilisateur · §9
- **Décidé** : ni « Nouveau locataire » ni « Nouveau bail » n'exige la date d'entrée. Vide, elle s'affiche « non renseignée » et se complète au crayon, sur tous les baux de la personne où elle manque. L'API sert alors le jour de la saisie, avec `date_entree_connue` à faux : les apps publiées décodent une date obligatoire.
- **Pourquoi** : personne ne connaît l'arrivée des anciens locataires, et une date inventée passerait pour vraie.
- **Écarté** : une date approchée ou conventionnelle ; servir un vide, qui casserait les apps publiées.
- **Tenu par** : `api/tests/test_date_entree_facultative.py`, `front/e2e/nouvel-arrivant.spec.ts`.

### n° 102 · en vigueur — « En main » propose le locataire du bail, inscrit ou non
23/12/2026 · #3958 · l'utilisateur · §15
- **Décidé** : dans Espace CS › Badges & TC, « En main » propose d'abord les locataires de Baux — ceux du lot choisi, ou de tous les baux en cours sans lot choisi —, puis les comptes. Le conseil y consigne le locataire de TOUT lot, copropriétaire inscrit ou non ; la remise et le retour gardent leur auteur, le copropriétaire les lit et peut les défaire. Le badge porte le bail, qui sait le nom : le parc affiche « Chez le locataire — Nom ». Quand un arrivant remplace un locataire, les badges de l'ancien reviennent puis passent au nouveau, les deux gestes tracés ; un badge perdu ne suit pas. Le badge d'un lot suit le bail de CE lot, quel que soit le bail par lequel la personne l'a reçu (#3968) ; la même personne ressaisie garde tout ce qu'elle avait, et un badge rendu revient au bailleur du lot qu'il ouvre, s'il est connu. Enregistrer un badge que le locataire avait déjà avant son bail (l'import, la déclaration) le rattache au bail sans écrire de remise : rien n'a changé de main. L'ancien compte perd son lien au lot, sauf si c'est la même personne. À la fin d'un bail, les badges que le locataire avait avant lui (import, déclaration) reviennent aussi, jamais celui d'un autre compte ; supprimer un bail ne rend que les siens.
- **Pourquoi** : « En main : c'est un locataire, inscrit ou pas ; les locataires non inscrits n'apparaissent pas » ; et « quand un locataire est renouvelé, faire les mises à jour ».
- **Nuance** : le n° 98 garde sa règle sur l'écran Baux seulement.
- **Limite connue** : le conjoint inscrit d'un locataire remplacé garde son lien au lot, à retirer à la main ; un bailleur qui termine lui-même un bail récupère les badges de ce lot, et les remet lui-même au suivant ; sans compte sur les deux baux, « la même personne » est le même nom complet, comme à l'écran des baux — deux homonymes n'en font qu'une, et un logement et un parking aux noms de deux conjoints, ou saisis l'un sans prénom, en font deux : la télécommande remise par le bail du logement se reprend alors à la main.
- **Écarté** : limiter le geste aux lots sans copropriétaire inscrit ; laisser les badges au bailleur lors d'un remplacement par le conseil.
- **Tenu par** : `api/tests/test_acces_passation.py`, `api/tests/test_badge_suit_son_lot.py`, `front/e2e/badge-en-main-locataire.spec.ts`.

### n° 103 · en vigueur — Une personne sans compte a sa fiche
23/12/2026 · #3972 · l'utilisateur (la fiche) ; Claude (le reste, à confirmer) · §15
- **Décidé** : dans Espace CS › Fiches, le copropriétaire que seul le fichier des lots nomme et le locataire que seul un bail décrit ont une fiche — identité et contact, lots et liens, baux, badges et télécommandes, à vérifier —, sans les sections qui n'existent que par un compte. La recherche et chaque nom « Sans compte » y mènent. Son adresse porte une référence (`fichier-34`, `bail-12`), jamais le nom ; elle cesse de répondre quand la personne s'inscrit. Nommé par le seul fichier des lots, on est « Copropriétaire », jamais « résident » : le fichier ne le dit pas. **Confirmé par l'utilisateur le 23/12/2026** : « Badge » et « à vérifier » jugent aussi ces personnes dans la recherche, comme leur fiche ; #3921 les en écartait.
- **Pourquoi** : la recherche ouvrait la fiche d'un de ses lots, où « Autres lots » restait vide : on lisait qu'elle n'en avait qu'un.
- **Limite connue** : deux homonymes sans compte partagent une fiche, comme dans la recherche (#3921) : elle montre toutes leurs coordonnées et le dit dès qu'elle réunit plusieurs lots. Un compte au même nom, lié à un autre lot, est montré et lié (« Compte au même nom »), jamais tenu pour la même personne : le nom ne le prouve pas.
- **Écarté** : remplir seulement « Autres lots » sur la fiche du lot.
- **Remplace** : « sa ligne mène à la fiche de son premier lot » (#3921).
- **Tenu par** : `api/tests/test_fiches_cs_sans_compte.py`, `front/e2e/fiches-conseil-sans-compte.spec.ts`.

### n° 104 · en vigueur — Un lot se nomme par sa porte ou sa place, puis son numéro
23/12/2026 · #3975 · l'utilisateur, sur le format · §2
- **Décidé** : partout où un lot est nommé — « Parking 50 (lot 490) », « Logement 321 (lot 312) » ; porte inconnue, « Cave (lot 417) » ; nom courant (#3959), « Local à vélos (lot 12) » ; une place dessinée avec une porte, « Box 1 (lot 443) » (n° 109). Porte égale au numéro : les deux se disent. Le nom est SERVI (`nom_du_lot`, `utils/libelles_lot`), dans la langue du lecteur, courriel et cloche compris ; le bâtiment s'y ajoute par `lotSitue` (`#lib/nom-lot`) : « Bât. 1 / Logement 321 (lot 312) ». « lot » et son numéro sont liés par une espace insécable : la ligne se coupe avant la parenthèse, jamais dedans (#3993). La vignette de nature du n° 100 disparaît à côté du nom, qui la dit déjà.
- **Divergences déclarées** : un tableau qui a une colonne par numéro (Admin › Lots, état descriptif) ; la case du plan des lots, où la place manque ; le rapprochement d'un fichier du syndic, qui ne connaît que le numéro de lot (`CorrectionImportLot`).
- **Pourquoi** : « à chaque fois que tu qualifies un bien, le référencer précisément » — l'écran disait « Bât. 1 / 490 » pour la place marquée 50 au sol.
- **Écarté** : « Lot : 490 / Réf : 50 » (deux étiquettes à déchiffrer, et le mot du lieu passe après celui de l'acte).
- **Tenu par** : `npm run lint:nom-lot`, `api/tests/test_nom_du_lot_source_unique.py`, `test_libelles_lot_servis.py`, `test_demande_badge_nomme_le_lot.py`, `front/e2e/lots-bailleur.spec.ts`.

### n° 105 · en vigueur — Un bail a la même carte pour le conseil, le bailleur et le locataire, et son historique
23/12/2026 · #3974 · l'utilisateur · §15
- **Décidé** : Espace CS › Baux, « Gestion locative » du bailleur et « Mes lots » du locataire rendent un bail par le même bloc (`BlocBail`) : lot, dates, badges, inventaire, « 📁 Historique du bail ». Le bailleur a les gestes du conseil sur ses seuls baux, sauf supprimer et accueillir ; « 🔑 Accès » est sur chaque bail, plus sur l'en-tête de la personne, où il n'ouvrait que le premier. Le locataire lit : tous ses baux, terminés compris, sans les notes du bailleur, ni son contact après la fin. Chaque geste garde son auteur et son heure (`geste_bail`), lus avec les badges (`remise_acces`) en une liste. Lecteurs : le bailleur (ses baux), le conseil (tous), le locataire (le sien). Le conseil garde ses gestes sur le bail d'un bailleur inscrit : « Garder, mais tracé » ; les badges restent au bailleur (n° 98). Tout s'efface trois ans après la fin du bail, `remise_acces` comprise ; un bail supprimé se relit aux Archives, « 📁 Baux supprimés ».
- **Étendu le 24/12/2026** (#4032, l'utilisateur) : « Mes lots & accès » n'offre aucun lien vers les baux de la résidence, conseil et administrateur compris — « ce n'est que la vue de l'utilisateur, les vues globales sont dans admin ou CS ». Un ancien lien `/mon-lot/location` du conseil mène toujours à Espace CS › Baux ; l'administrateur sans rôle de conseil, qui n'a pas l'Espace CS au menu, y va par Admin › Audit lots.
- **Pourquoi** : « la même UX que CS/BAUX sauf restreint aux lots appartenant au bailleur », « le bailleur est prioritaire », « un historique des actions en cas de litige ».
- **Amendé le 25/12/2026** (n° 115) : le locataire ne fait plus que lire — il commente et rend un lot ; l'historique porte un texte libre, le commentaire, écrit pour être lu des deux parties.
- **Amendé le 30/12/2026** (n° 133) : chez le conseil et le bailleur, le bloc se plie ; chez le locataire il reste ouvert.
- **Limite connue** : l'historique commence à sa mise en service ; il dit qu'un nom, un contact ou une note a changé, jamais sa valeur ; corriger le nom du locataire, même d'une faute, coupe ce que le locataire lit d'avant, rien ne distinguant une faute d'un changement de personne.
- **Écarté** : garder l'historique sans fin, ou l'effacer avec le bail ; retirer au conseil ses gestes quand un bailleur est inscrit ; recopier le nom ou les notes dans l'historique.
- **Tenu par** : `api/tests/test_historique_bail.py`, `front/e2e/historique-bail.spec.ts`, `front/e2e/gestion-locative-ses-lots.spec.ts`.

### n° 106 · en vigueur — Un plan se lit pareil dans « Mes lots », l'Espace CS et l'administration
23/12/2026 · #3990, #3992 · l'utilisateur · spec `plan-des-lots.md` §6
- **Décidé** : ESC et ASC sur le dessin, que la légende développe ; le lot en valeur en aplat d'or (contour épais au conseil, fin dans « Mes lots » où il bat), les voisins pâles dans « Mes lots » (24/12/2026, #3999 : « plus ressortir du 1er coup d'œil ») ; un lot ne porte que son numéro, gros dans « Mes lots », et son nom complet, « Logement 21 (lot 15) », vient au survol, au focus ou au toucher (« les écritures sont trop petites, mets juste le n° ») ; mon or bat trois fois à l'arrivée du plan sous les yeux, puis reste fixe (« faire la couleur clignotante ») ; sa porte en rouge gras ; une flèche à l'entrée, petite et grise aux autres étages que celui de la porte (24/12/2026, #3999 : « on a l'impression d'être au RdCh ») ; dans « Mes lots », le bâtiment et l'étage en gras au-dessus du plan ; les côtés nommés autour du dessin ; le plan sous le texte, jamais à droite. Les étages se lisent de gauche à droite du plus bas au plus haut, sous-sols compris, et le plan s'ouvre au rez-de-chaussée ; un sous-sol commun est dans la rangée de chaque bâtiment. Une place dessinée avec une porte est un box, tracé entre des murs ; sans porte, une place ouverte. Un nom garde la même taille à l'écran quelle que soit l'étendue du plan.
- **Étendu le 24/12/2026** (#4005, l'utilisateur) : la fiche d'une personne montre, sous le tableau de ses lots, un plan par niveau où elle en a un, dans le même cadre (`NiveauSitue`) ; le conseil y lit les voisins, et le plan s'ouvre sur le bâtiment entier, jamais sur le lot seul (« à minima du bâtiment, qu'on se repère »).
- **Pourquoi** : « rendre cohérent toutes les pages relatives aux plans », « dans CS, l'ordre des étages n'est pas intuitif : de gauche à droite, démarre par le RdC », « même les SS ».
- **Divergences déclarées** : dans « Mes lots », les voisins sont muets, box compris (#3990) ; la vue Coupe garde le dernier étage en haut, comme un immeuble.
- **Divergence déclarée** : l'export PDF d'une fiche du conseil ne porte pas les plans (spec §7, question 3) ; celui de « Ma fiche » les porte (n° 112).
- **Écarté** : un champ « box » à saisir sur chaque place ; le nom complet écrit dans la forme (essayé le 24/12/2026 : illisible sur une cave ou une place).
- **Tenu par** : `api/tests/test_plan_niveaux.py`, `api/tests/test_plan_mes_niveaux.py`, `front/e2e/plan-niveaux.spec.ts`, `front/e2e/plan-editeur.spec.ts`, `front/e2e/plan-mon-lot.spec.ts`, `front/e2e/fiches-conseil-plans.spec.ts`.

### n° 107 · en vigueur — Un découpage proposé est un aperçu, et dit ce qu'il remplace
23/12/2026 · #3932 · l'utilisateur (proposer sans enregistrer, ne rien écraser sans le dire) ; Claude (la forme, retenue telle quelle le 26/12/2026) · spec `plan-des-lots.md` §5
- **Décidé** : dans l'éditeur du plan, « Découper par les tantièmes » montre son résultat sur le plan pendant qu'on range les lots de chaque côté du couloir ; les outils et l'enregistrement attendent. Le nombre de zones remplacées est écrit au-dessus du bouton, qui change de nom : « Garder ce découpage » ou « Remplacer par ce découpage ». Gardé, c'est un seul geste à annuler, et rien ne part avant « Enregistrer ». L'ordre se règle par des boutons, au clavier comme à la souris.
- **Pourquoi** : une proposition est un premier jet ; on la juge dessinée, pas en chiffres.
- **Écarté** : une boîte de confirmation (elle cacherait le plan qu'on doit juger) ; le glisser-déposer des lots (rien au clavier).
- **Tenu par** : `front/e2e/plan-decoupage.spec.ts`, `api/tests/test_plan_proposition.py`, `api/tests/test_plan_decoupage.py`.

### n° 108 · en vigueur — Le plan nomme ses locaux et montre ses signes ; un résident ne lit que les signes
24/12/2026 · #3999 · l'utilisateur (locaux nommés, poubelles, matériel incendie, sortie du parking) ; Claude (ce qu'un résident en voit, à confirmer) · spec `plan-des-lots.md` §6
- **Décidé** : un local technique a sa teinte et son nom sur le dessin. Extincteur, bac à sable, plan incendie, bacs de tri et sortie du parking sont des pictogrammes sur une pastille pleine — rouge pour l'incendie, verte pour le tri et la sortie —, nommés dans la légende ; seule la sortie est écrite à côté de sa flèche. Dans « Mes lots », les signes se montrent, le nom et la teinte d'un local technique non.
- **Pourquoi** : un extincteur ou des bacs servent à tous ; situer un local électrique est une information sensible (règle 3 de la spec).
- **Écarté** : une nature de zone par sorte de local (chaque résidence a les siens) ; le nom de chaque signe écrit sur le dessin (il couvrirait les places voisines).
- **Tenu par** : `api/tests/test_plan_signes.py`, `api/tests/test_plan_mes_niveaux.py`, `front/e2e/plan-niveaux.spec.ts`, `front/e2e/plan-editeur.spec.ts`.

### n° 109 · en vigueur — Un emplacement se nomme « Parking » ou « Box », et se montre sur la portion de son bâtiment
24/12/2026 · #4019 · l'utilisateur · spec `plan-des-lots.md` §6
- **Décidé** : « Parking 50 (lot 490) », ou « Box 1 (lot 443) » quand la place est dessinée avec une porte — lu sur le dessin (`Lot.box`), jamais saisi. Dans « Mes lots » et sur la fiche d'une personne, un sous-sol commun s'ouvre sur la portion du bâtiment qui dessert le lot, avec sa cage et sa rampe, que le titre nomme : un plan par bâtiment. La légende distingue box et parking par le fond autant que par le trait. Deux signes voisins s'écartent : aucun n'en couvre un autre.
- **Pourquoi** : « affiche pour les parkings la portion du bâtiment qui le concerne et mets plutôt parking ou box que place » ; « c'est la légende qui ne permet pas de faire la différence » ; « il manque le bac à sable », caché sous l'extincteur voisin.
- **Remplace** : « Place 50 (lot 490) » (n° 104) et le sous-sol montré en entier (n° 106, extension #4005). La vue Plan du conseil garde le niveau entier.
- **Tenu par** : `api/tests/test_plan_portions.py`, `api/tests/test_plan_niveaux.py`, `api/tests/test_libelles_lot_servis.py`, `front/e2e/fiches-conseil-plans.spec.ts`, `front/e2e/plan-niveaux.spec.ts`.

### n° 110 · en vigueur — Un lot se nomme et se situe pareil dans « Mes lots », les Fiches, les Plans et l'administration
24/12/2026 · #4022 · l'utilisateur · spec `plan-des-lots.md` §6
- **Décidé** : partout, le nom servi (`nom_du_lot`), l'étage complet et le bâtiment qui SITUE le lot (`batiment_situation` : celui de l'acte, sinon celui que sa circulation dessert). « Box » se dit et se filtre comme une nature. Une pièce dessinée pour plusieurs lots ne nomme que ceux de la personne, et l'écran dit que l'emplacement exact n'y figure pas. Un lot pas encore dessiné se lit juste sous le tableau, avant les plans. La fiche d'un lot montre son plan, comme celle d'une personne. L'échelle est sous le dessin, jamais dessus.
- **Pourquoi** : « mets en cohérence les différentes vues Mes lots, CS (Fiches et Plans), Admin » ; « pourquoi ça affiche toutes les caves » sur la fiche d'une personne ; « et pourquoi il n'y a pas son logement ».
- **Écarté** : remplacer `batiment_nom`, que les apps publiées affichent et qui dit l'acte.
- **Tenu par** : `api/tests/test_batiment_du_lot.py`, `api/tests/test_plan_mes_niveaux.py`, `front/e2e/fiches-conseil-plans.spec.ts`, `front/e2e/admin-lots.spec.ts`, `npm run lint:nom-lot`.

### n° 111 · en vigueur — Les photos d'un sous-sol sont au conseil, et l'écran prévient des plaques
24/12/2026 · #3856 · Claude, par délégation (à confirmer) · spec `plan-des-lots.md` §6
- **Décidé** : dans la vue Coupe, l'en-tête d'un sous-sol et la case d'une place portent un appareil photo qui ouvre leurs photos ; « + Photos » sur l'en-tête en dépose, pour le niveau ou une de ses places. Le conseil et l'administration les déposent et les lisent, eux seuls. Avant l'envoi, l'écran demande de cadrer sans plaque ni personne et dit que rien n'est flouté. Un dépôt et un retrait partent aussitôt, un retrait se confirme.
- **Pourquoi** : une plaque est une donnée personnelle. Le bouton est à côté de la case, qui reste le lien vers la fiche ; un bouton de dépôt sur chaque case en aurait fait cent.
- **Écarté** : flouter (une détection qui manque une plaque promet à tort) ; ouvrir les photos à d'autres le jour où le schéma s'ouvrirait ; envoyer la liste entière (l'écran d'un autre effacerait la photo déposée entre-temps).
- **Limite connue** : une place remontée au-dessus du sol garde ses photos et son bouton, mais ne se choisit plus dans la saisie ; on les retire en la remettant au sous-sol.
- **Tenu par** : `api/tests/test_plan_photos.py`, `front/e2e/plan-photos.spec.ts`.

### n° 112 · en vigueur — Chacun lit sa propre fiche, dans « Mes lots & accès »
24/12/2026 · #4026 · l'utilisateur (la fiche, le PDF, l'emplacement, ce qui est retiré) · §15
- **Décidé** : « 🗂️ Ma fiche », cinquième onglet de « Mes lots & accès », ouvert à tout compte : la fiche que le conseil lit de cette personne (n° 103 et Espace CS › Fiches, #3780), mêmes sections, même ordre, même PDF. Le compte vient de la session, jamais de l'adresse ; un membre du conseil y lit la même version que tout le monde.
- **Divergences déclarées** : n'y sont pas le commentaire du conseil sur un badge, l'exception qu'il a décidée, l'auteur d'une modification, « À vérifier » ; le courriel et le téléphone des autres, dont le nom reste ; les liens vers la fiche d'une autre personne ou d'un lot, et « Copier le lien ». La note d'un badge est celle adressée à l'occupant ; les notes d'un bail et d'un objet remis restent au bailleur (#3974) ; les plans taisent les voisins, comme dans « Mes lots », à l'écran et dans le PDF (« dans la partie lot, il manque les plans des lots »), où ne figurent ni les signes ni l'échelle. L'écran et le PDF se disent « document personnel » au lieu de « réservée au conseil syndical ». Restent : suspension de la Communauté, dernière connexion, participation.
- **Limite connue** : ce PDF n'est pas une réponse complète à une demande d'accès aux données personnelles (RGPD) : il ne dit pas ce qui a été retiré.
- **Pourquoi** : « mettre la vue Fiches pour chaque individu et pour lui-même avec le PDF ».
- **Écarté** : « Mon profil », proposé par Claude ; servir la fiche du conseil en masquant à l'écran (les données partiraient quand même).
- **Tenu par** : `api/tests/test_ma_fiche.py`, `api/tests/test_ma_fiche_plans.py`, `front/e2e/ma-fiche.spec.ts`.

### n° 113 · en vigueur — Le lot choisi dans « Mes lots » a sa colonne de charges surlignée, sans clic
24/12/2026 · #4034 · l'utilisateur · §5
- **Décidé** : les pastilles « Lot affiché » désignent le lot partout sur l'écran : sa colonne du tableau des charges (sa part dans chaque bloc au téléphone), sa fiche, son plan. Le surlignage est permanent et suit la pastille ; jamais la couleur seule : la colonne est encadrée, ses valeurs en gras. Il vise le lot, jamais sa nature : deux parkings ont chacun leur pastille et leur colonne. Chez le bailleur, la même rangée, sur tous ses lots et au-dessus du tableau, remplace celle du plan, qui ne listait que les lots dessinés. Un seul lot : rien n'est surligné.
- **Pourquoi** : « faire la même chose que le lien faisait, mais sans avoir à cliquer, seulement en étant positionné sur le bon sous-menu ».
- **Écarté** : le lien « Voir sa colonne dans le tableau des charges » et son surlignage de 2,5 s ; n'afficher que la colonne choisie (on perdrait la comparaison et le total).
- **Tenu par** : `front/e2e/mes-lots-enrichis.spec.ts`, `front/e2e/plan-mon-lot.spec.ts`.

### n° 114 · en vigueur — Qui a la main sur un dossier se lit au pied de sa gouttière
25/12/2026 · #4056 · l'utilisateur, sur maquette (B, parmi trois) · §3
- **Décidé** : au pied de la gouttière d'un dossier, au Fil comme dans Dossiers, une bande dit en petit qui a la main — CS, AG, Syndic, Prestataire — ou l'état final (Résolu, Annulé, Fusionné), dans la teinte de l'état ; l'état en entier au survol. Au téléphone, une capsule au bout de la ligne, qui passe à la ligne si la place manque. Le badge d'état quitte la dernière ligne : à sa place, le ou les prestataires, en toutes lettres, quand le dossier EST chez eux ; désignés mais pas encore saisis, ils n'y sont pas. Une actualité sans suivi n'est chez personne. La date et l'heure quittent la grande taille dans TOUTES les gouttières (leur forme : n° 116) ; le Fil garde l'heure, le jour étant l'intitulé du groupe. Le mot et les noms sont SERVIS (`a_la_main`, `prestataires_en_main`, `utils/qui_a_la_main`).
- **Pourquoi** : « en dernier et en plus petit, pour ne pas trop augmenter la hauteur de la brique » ; « l'horaire n'a pas d'importance particulière ». L'état est déjà la main : le dire deux fois aurait pris la place du nom.
- **Écarté** : A et C, les deux autres maquettes du lien ci-dessous ; le nom du prestataire dans la gouttière (il ne tient pas dans cinq rem) ; une taille de date propre à Dossiers (la gouttière est un seul composant).
- **Limite connue** : « Demandeur » n'est pas montré, aucun état ne le dit.
- **Tenu par** : `api/tests/test_qui_a_la_main.py` (fiche, liste et fil égaux), `front/e2e/main-gouttiere.spec.ts`, `npm run lint:pastilles`.
- **Historique** : maquettes https://claude.ai/artifact/NWpF72pgFnwH8Y7mvgn8DW. Remplace « jour en grand » du n° 19 et « état » du n° 13.

### n° 115 · en vigueur — Un locataire rend un lot, le bailleur est prioritaire, et chacun laisse un commentaire daté
25/12/2026 · #4055 · l'utilisateur (« Immédiat, commenté ») ; Claude (seul logement et dernier lot, lot réattribué, avis au gestionnaire du site), confirmé par l'utilisateur le 25/12/2026 (« Garder les trois ») · amende le n° 105
- **Décidé** : dans « Mes lots », le locataire rend un lot loué avec ou sans bail — « Ce lot ne m'a pas été remis » ou « Je le rends », commentaire facultatif. Effet immédiat, badges compris ; chaque copropriétaire inscrit du lot est averti par la cloche, sinon le gestionnaire du site. Son seul logement ne se rend pas, ni son dernier lot : le départ reste au bailleur ou au conseil. Le bailleur est prioritaire : un lot qu'il réattribue ne se rend plus, et l'écran dit pourquoi ; un lot rendu ou retiré ne revient pas d'office par le fichier du syndic. Le bailleur voit le locataire rattaché sans bail (« Occupé », « sans bail ») et le retire. Bailleur, conseil et locataire ajoutent un commentaire à un bail, terminé compris : signé, daté, lu des trois, jamais modifié. Sans bail, l'historique se lit dans « 📁 Lots rendus ou retirés, sans bail » : aux Archives du bailleur et du conseil, dans « Mes lots » du locataire.
- **Pourquoi** : le rattachement d'office donne au locataire tous les lots de son propriétaire, parking gardé compris ; « un commentaire avec historique daté pour éviter toute contestation ».
- **Écarté** : un retour soumis à l'accord du bailleur ; rendre son seul logement ou son dernier lot (le bail d'habitation fini, les accès perdus d'un clic) ; un commentaire modifiable ou effaçable (il ne prouverait rien) ; retirer d'office les autres locataires quand un bail est créé (un conjoint y perdrait ses accès).
- **Tenu par** : `api/tests/test_retour_lot.py`, `front/e2e/rendre-un-lot.spec.ts`, `front/e2e/historique-bail.spec.ts`.

### n° 116 · en vigueur — La date d'une gouttière tient sur une ligne, l'année sur deux chiffres
25/12/2026 · #4088 · l'utilisateur (la forme) ; Claude (la taille : à confirmer) · amende le n° 114 · §3
- **Décidé** : « 25 déc. 26 » dans toutes les gouttières, au bureau comme au téléphone ; la date entière (« 25 déc. 2026 ») au survol. La date et l'heure prennent le cran `--fs-sm`, celui que le téléphone avait déjà.
- **Pourquoi** : « si tu écris l'année sur 2 chiffres au lieu de 4, tu peux peut-être tenir sur une ligne ». Au cran du texte, sept mois sur douze débordaient de la colonne (« 28 sept. 26 » : 76 px pour 71).
- **Écarté** : élargir la colonne (`--largeur-gouttiere`), qui prendrait la place du titre sur toutes les cartes.
- **Tenu par** : `front/e2e/gouttiere-nature.spec.ts` (les douze mois, dans les deux langues, sous Chromium et WebKit).
- **Remplace** : « 24 déc. » puis « 2026 » sur deux lignes (n° 114).

### n° 117 · en vigueur — Un PDF qui se prépare fait clignoter son bouton, puis s'ouvre
26/12/2026 · #4099 · l'utilisateur (le clignotement, l'ouverture) ; Claude (la boîte quand le navigateur refuse l'onglet : à confirmer) · étend le n° 21 · §3
- **Décidé** : sur tout bouton ou lien qui fait composer un PDF — guide, consignes, fiches, comptes rendus, exports —, le ⏳ de l'assistant clignote à la place de l'icône (`IconeAttente`, que `IconeIA` emploie), le bouton porte `aria-busy`, un second clic ne relance rien, et le PDF s'ouvre. Si l'attente a dépassé le délai où le navigateur accepte un onglet, une boîte « Votre PDF est prêt » l'ouvre d'un clic. Un échec se dit dans un toast. Le manuel en ligne, fichier statique, porte la même règle dans son propre script. ✨ reste à l'IA seule.
- **Pourquoi** : « le faire clignoter comme pour l'AI pour dire à l'utilisateur qu'il est en préparation » ; « il faut que le PDF s'ouvre ». Un PDF demande jusqu'à vingt secondes, et l'onglet blanc faisait recliquer.
- **Écarté** : télécharger le fichier (retenu d'abord, repris le même jour) ; ouvrir l'onglet dès le clic (blanc, il cacherait le clignotement).
- **Hors de la règle** : « Imprimer / PDF » (l'impression du navigateur), l'affiche de hall et les documents déposés, déjà rangés.
- **Tenu par** : `npm run lint:attente-pdf`, `front/e2e/attente-pdf.spec.ts`.

### n° 118 · en vigueur — Une fonction en panne se dit à sa place, elle ne ferme jamais le site
27/12/2026 · #4194 · l'utilisateur · non dit
- **Décidé** : un écran de l'espace connecté qui casse — vieil appareil, exception au rendu — affiche la carte d'erreur à sa place ; le menu reste et les autres écrans s'ouvrent. Un navigateur d'avant le plancher servi (Safari 14.1) lit quoi faire, la page restant là.
- **Pourquoi** : « même si une fonctionnalité [ne marche pas], mettre un message mais pas interdire l'accès ». Un résident sur iPad ancien ne voyait plus que « Le site n'a pas pu s'afficher ».
- **Écarté** : l'erreur rendue par la racine pour tout l'espace connecté, qui emportait le menu. Elle reste pour une adresse inconnue, qui n'a pas de squelette.
- **Tenu par** : `front/e2e/navigateur-ancien.spec.ts`, `npm run lint:navigateurs-anciens`.

### n° 119 · en vigueur — La mesure d'audience se demande : Oui ou Non, de même poids, à l'ouverture du site
27/12/2026 · #4226 · l'utilisateur · §15
- **Décidé** : tant que le compte n'a pas répondu, une boîte pose la question à l'ouverture du site. « Oui, j'accepte » et « Non, je refuse » ont la même apparence, rien n'est choisi d'avance. Oui : les pages vues portent le compte. Non : plus rien n'est mesuré, et ce qui était rattaché s'efface. Sans réponse : la vue est comptée sans le compte ; fermer la boîte n'est pas répondre, elle revient à l'ouverture suivante. La même question, avec la réponse donnée, est au profil.
- **Pourquoi** : une mesure rattachée au compte demande un accord préalable ; elle se refusait seulement depuis le profil.
- **Écarté** : la mesure anonyme pour tous (les statistiques par personne sont voulues, pour ceux qui les acceptent) ; la seule case « Refuser » du profil ; un bandeau de cookies (le site n'en pose aucun qui en demande un).
- **Complété** (28/12/2026, #4255) : la boîte et le profil disent à quoi sert un Oui, sans presser ; la boîte montre aussi « Vos droits (RGPD) », le texte du profil (`TexteDroitsRgpd`), APRÈS les deux réponses, qui restent visibles à l'ouverture sur un petit téléphone.
- **Moment** (28/12/2026, #4255) : la boîte ne vient plus dès la première connexion mais à une visite d'un autre jour (à Paris), une seule fois. Fermée, elle ne revient plus — au lieu de « à l'ouverture suivante » ci-dessus — et le compte reste sans réponse. Le serveur en décide (`telemetrie_question_a_poser`), rien n'est gardé sur l'appareil.
- **Sans le nom** (28/12/2026, #4287) : « Non » ne veut plus dire « plus rien n'est mesuré » mais « compté sans mon nom » (compteurs par jour, rien sous 5) — les réponses deviennent « Oui, avec mon nom » et « Non, anonyme », et la question est reposée une fois à qui avait répondu. Ce qui revient sur « Écarté » ci-dessus : l'anonyme vaut pour qui refuse, pas pour tous. Un « Non » donné à l'ancien texte ne compte toujours rien.
- **Plus tard** (28/12/2026, #4287) : la boîte porte un « Plus tard », discret et hors du groupe des deux réponses ; elle revient à la connexion suivante, ou à une visite d'un autre jour pour qui reste connecté. La croix garde son effet : la question ne revient plus.
- **Tenu par** : `api/tests/test_accord_mesure.py`, `api/tests/test_mesure_anonyme.py`, `front/e2e/accord-mesure.spec.ts`.

### n° 120 · en vigueur — Un lot au seul nom de famille se propose au conseil, il ne s'ouvre plus seul
27/12/2026 · #4231, #4232 · l'utilisateur (« Le conseil confirme », puis « s'il y a une homonymie dans la copropriété, il faut demander l'arbitrage au CS ») · restreint aux badges la règle du 03/08/2026 « un foyer partage ses accès »
- **Décidé** : à la validation d'un compte, un lot dont le fichier du syndic nomme la personne en entier (nom et prénom, « NOM Paul et Marie » compris) se rattache seul. Au seul nom de famille, il se propose, nom du fichier à côté, jamais coché d'avance : dans le formulaire de validation, puis sous les lots de la fiche de la personne. Un lot coché donne tout ce que donne le rattachement automatique, badges compris. Un lien déjà posé ne se retire pas. Homonymie — même nom et même prénom dans deux foyers sans lot en commun — : rien ne s'attribue seul, le conseil choisit en lisant qui d'autre porte ce nom, et ses lots. Badges : un foyer seul avec son nom les partage, quel que soit le prénom du fichier ; si deux foyers portent le nom, le lot de la ligne, puis le nom entier les départagent, sinon la ligne attend dans l'écran des imports (« à préciser », et sa note le dit).
- **Pourquoi** : le fichier ne distingue pas un foyer de deux familles du même nom ; le conseil, si.
- **Écarté** : refuser la validation tant que rien n'est coché — les apps ne montrent pas ces lots ; l'annonce qu'elles affichent dit qu'il en reste à confirmer sur le site.
- **Tenu par** : `api/tests/test_lots_du_nom.py`, `api/tests/test_homonymes.py`, `api/tests/test_badges_a_nom_partage.py`, `front/e2e/lots-du-nom.spec.ts`.

### n° 121 · en vigueur — Télémétrie : « uniques » ne nomme que des personnes ; un cumul porte son nom
28/12/2026 · #4263 · arbitré par délégation (coordination des sessions, Philippe informé) · non écrit dans `SKILL.md`
- **Décidé** : un mois passé se compte en personnes distinctes (`utils/telemetrie_presence`) ; un mois qui ne l'a pas été ne montre que ses vues. Dans « Top pages », en Année et Total, la colonne garde son nombre et s'appelle « Utilisateurs cumulés », expliquée par une infobulle ; en Jour et Mois, « Utilisateurs ».
- **Pourquoi** : un mois affichait plus d'« uniques » que la copropriété n'a de comptes. Par page, rien ne garde au-delà de 30 jours qui a lu quoi : le vrai nombre n'existe pas.
- **Écarté** : retirer la colonne de ces deux vues (une information visible disparaîtrait).
- **Tenu par** : `test_telemetrie_presence.py`, `e2e/telemetrie-nombres-fr.spec.ts`.

### n° 122 · en vigueur — Le stand-by est une pause d'un dossier, pas un état
28/12/2026 · #4298 · l'utilisateur · non écrit dans `SKILL.md`
- **Décidé** : une coche « ⏸ En stand-by » au Suivi d'une Suite, réservée au conseil, avec commentaire et date de reprise obligatoires. Le dossier garde son état et son porteur ; les relances se taisent jusqu'à la date ; tout changement d'état décoche. La dernière ligne dit « ⏸ Stand-by jusqu'au … », au fil comme aux Dossiers. La date de clôture n'en dépend pas. « À confirmer », lui, est un état.
- **Pourquoi** : un dossier en attente n'a pas changé de mains ; un état de plus perdrait qui doit agir.
- **Écarté** : un état « stand-by » dans le cycle.
- **Tenu par** : `api/tests/test_stand_by.py`, `front/e2e/case-montree-charge-envoyee.spec.ts`.

### n° 123 · en vigueur — « À confirmer » : la date de fin est celle du passage
28/12/2026 · #4298 · l'utilisateur (date) ; coordination (apps et lecture) · non écrit dans `SKILL.md`
- **Décidé** : sortir de « À confirmer » vers « Résolu » ou « Annulé » date la fin du jour de la mise à confirmer ; le conseil peut dire aujourd'hui ou un autre jour depuis l'ouverture, et l'Historique écrit la date retenue. Aucune clôture automatique. L'état est servi `proposable: false` et `a_proposer: true` (les apps installées ne savent pas l'envoyer). Une Étude & travaux reste lue des copropriétaires en y entrant.
- **Pourquoi** : on ignore quand les travaux ont été faits ; le passage à confirmer est la date la plus proche connue.
- **Écarté** : dater du jour de la clôture ; refermer la lecture à l'entrée.
- **Tenu par** : `api/tests/test_a_confirmer.py`, `front/e2e/case-montree-charge-envoyee.spec.ts`.

### n° 124 · en vigueur — Un état du suivi se dit par un disque de couleur, jamais blanc
29/12/2026 · #4311 · l'utilisateur (capture) ; coordination (teinte) · non écrit dans `SKILL.md`
- **Décidé** : « À confirmer » prend 🟤, qu'aucun autre état n'emploie. Aucun `emoji:` déclaré dans `front/src` n'est blanc ou creux. Au sombre, le ⚫ d'« Annulé » prend un liseré clair (`LibellePastille`, jeton `--color-lisere-disque-noir`).
- **Pourquoi** : ❔, blanc sur une pastille blanche, ne se voyait pas.
- **Écarté** : ❓ (rouge), déjà la catégorie « Question ».
- **Tenu par** : `npm run lint:pictogrammes`, `front/e2e/correction-suite.spec.ts`.

### n° 125 · en vigueur — Le décor de fête : deux fois plus grand, à 35 % d'opacité
29/12/2026 · #2312 · l'utilisateur (taille, opacité) ; règle dérivée (place du message) · non écrit dans `SKILL.md`
- **Décidé** : le décor couvre 260 px au bureau, 182 px sur mobile, à 35 % pour toutes les fêtes. Son message garde sa taille et sa hauteur, donc à mi-décor.
- **Pourquoi** : demande de l'utilisateur, sans raison donnée ; les maquettes du 29/10/2026 le voulaient à 130 px et 25 %.
- **Écarté** : descendre le message sous le décor doublé — les champs et les cartes le couvraient.
- **Tenu par** : `front/e2e/decor-fete.spec.ts`, `front/e2e/message-fete.spec.ts`.

### n° 126 · en vigueur — « À confirmer » a sa pastille dans le filtre Suivi
29/12/2026 · #4320 · l'utilisateur, sur capture · non écrit dans `SKILL.md`
- **Décidé** : le filtre Suivi dit « Ouvert · En cours · À confirmer · Résolu ». « En cours » réunit À l'AG, Chez le syndic et Chez le prestataire, sans « À confirmer ». Comme les autres, la pastille ne paraît que si un tel dossier est dans la liste.
- **Pourquoi** : un dossier à confirmer attend un constat, pas un traitement ; fondu dans « En cours », rien ne permettait de l'isoler.
- **Tenu par** : `npm run lint:filtre-statuts`, `front/e2e/recherche-affaires.spec.ts`.

### n° 127 · en vigueur — Deux locataires sur un même lot : une hypothèse, jamais un départ d'office
29/12/2026 · #4323 · l'utilisateur (deux hypothèses, départ, historique) ; règle dérivée (délai, repli) · non écrit dans `SKILL.md`
- **Décidé** : dans Espace CS › Comptes & accès, avant « Départs », le conseil voit chaque lot à deux locataires, et l'inscrit qui désigne un logement déjà loué. Même nom de famille : « Même foyer ». Sinon, second nouvel arrivant : « Remplacement probable » ; sinon « À confirmer ». Il confirme le foyer, ou enregistre un départ en disant qui est parti. Les locataires successifs d'un lot se lisent dans Espace CS › Baux › Archives, au conseil seul.
- **Pourquoi** : le second restait sans lot, ou partageait les badges d'un locataire parti, sans que personne ne le sache.
- **Écarté** : un départ enregistré d'office (il retire un lot et des badges) ; deviner le logement d'un propriétaire qui en a plusieurs.
- **Conservation** : le bail écrit au départ d'un locataire qui n'en avait pas s'efface trois ans après, avec son historique (`purge_historique_bail`) ; un vrai bail reste.
- **Tenu par** : `api/tests/test_second_locataire.py`, `api/tests/test_second_locataire_depart.py`, `front/e2e/seconds-locataires.spec.ts`.

### n° 128 · en vigueur — Le liseré d'un urgent est deux fois plus épais que les autres
29/12/2026 · — · l'utilisateur · non écrit dans `SKILL.md`
- **Décidé** : la carte d'un dossier ou d'une actualité urgente porte un liseré rouge de 8 px, le double de celui des autres cartes (4 px), au Fil comme dans Dossiers, sur le site et dans les apps. La règle est un rapport (`calc(2 * var(--lisere-carte))`), posé une fois dans `normes.css`. Quand il paraît reste au n° 93.
- **Pourquoi** : attirer l'attention ; à épaisseur égale, seule la teinte distinguait l'urgence.
- **Tenu par** : `front/e2e/epingle-urgence-deux-rendus.spec.ts`.

### n° 129 · en vigueur — L'urgence de l'accueil est une carte du fil, lue une seule fois
29/12/2026 · #4331 · l'utilisateur, sur capture ; règle dérivée (la quatrième urgence) · §3
- **Décidé** : le bandeau « 🔴 Urgence » rend ses dossiers par la carte du fil (`FluxCard`) — date, classement, suites, qui a la main, pastilles, auteur —, comme le bandeau « Épinglé ». Les deux sont un seul composant, `BandeauRegistre` : seuls l'intitulé et la teinte diffèrent. Ce qu'un bandeau montre ne revient pas dans le fil (`repartirParRegistre`) ; au-delà de trois, l'urgence que le bandeau ne montre pas y reste, même sous « Ce qui me concerne » (`chronologieSelonPortee`) , et quel que soit son âge : une urgence ne se filtre ni ne vieillit.
- **Pourquoi** : le même dossier ne disait ni sa date, ni son auteur, ni son numéro dès qu'il devenait urgent, et il se lisait deux fois sur la page.
- **Écarté** : ôter du fil tout le registre « urgent » — la quatrième urgence ne paraîtrait nulle part.
- **Remplace** : le cadre d'urgence, lien direct vers le dossier (#779) : la carte se déplie, comme toutes celles du fil, et son corps porte le lien. Le gras d'une actualité urgente (24/10/2026) se lit dépliée.
- **Tenu par** : `front/e2e/urgences-accueil.spec.ts`.

### n° 130 · en vigueur — Un dossier urgent reste dans « Urgence » jusqu'à sa clôture
29/12/2026 · #4339 · l'utilisateur, sur capture (la règle) ; règle dérivée (la quatrième urgence épinglée) · §3
- **Décidé** : au bandeau « 🔴 Urgence » de l'accueil, un dossier urgent reste, suites comprises, jusqu'à sa clôture ou au retrait de « Urgent » — et quel que soit son âge : il échappe à la fenêtre du fil. La règle est servie (`utils/registre_fil`), le site et les apps la lisent. Une urgence que le bandeau plafonné à trois ne montre pas prend le bandeau « 📌 Épinglé » si le conseil l'a épinglée, sinon elle reste au fil (n° 129).
- **Pourquoi** : la première suite l'en sortait ; un accusé de réception du syndic y suffisait, le problème entier.
- **Écarté** : ne l'en sortir qu'au premier changement d'état — un dossier pris en charge n'est pas un problème réglé ; garder la règle de #3169.
- **Tenu par** : `api/tests/test_registre_fil.py`, `api/tests/test_registre_fil_http.py`, `front/e2e/urgences-accueil.spec.ts`.

### n° 131 · en vigueur — L'accueil d'un arrivant part au groupe d'office, et le conseil le confirme
29/12/2026 · #4342 · l'utilisateur ; règles dérivées (l'étage, l'arrivant qui se déclare seul) · §15
- **Décidé** : partout où le conseil accueille un arrivant — validation d'un compte (« Nouvel Arrivant » cochée), « Accueil nouvel arrivant », Baux —, la case « Partager sur le groupe » est cochée d'avance (`BienvenueAuGroupe`) ; il confirme en validant, ou la décoche. Le serveur n'envoie que ce qu'on lui demande. Le groupe lit le nom et le bâtiment, jamais l'étage ni l'ancien occupant. Une fois par personne (`bienvenue_groupe_le`). À l'inscription, « Emménagez-vous dans la résidence ? » se lit sans déplier et dit ce que « Oui » déclenche.
- **Pourquoi** : « assure-toi qu'à l'inscription le message de nouvel arrivant est clair (emménagement) » ; « envoie aussi le message de bienvenue sur le WhatsApp (par défaut et à confirmer par le CS) ».
- **Limite connue** : qui se déclare seul au profil n'est annoncé que dans l'application ; le conseil l'annonce au groupe par « Accueil nouvel arrivant », qui rejoue aussi les autres envois.
- **Remplace** : au n° 99, la case décochée par défaut et « le groupe coché d'office » écarté ; à l'inscription (#4130), le bloc replié.
- **Tenu par** : `api/tests/test_bienvenue_groupe.py`, `front/e2e/arrivee-declaree.spec.ts`, `front/e2e/bienvenue-locataire.spec.ts`.

### n° 132 · en vigueur — L'intervenant se désigne aussi en Accès & accueil et en Nuisance
29/12/2026 · #4344 · l'utilisateur ; règle dérivée (le contrat, le motif affiché) · non écrit dans `SKILL.md`
- **Décidé** : le conseil désigne un prestataire sur un dossier du bâti, d'« Accès & accueil » ou de « Nuisance & propreté », à la création, à la correction et par une Suite. Le contrat, dans la même section, le suit. L'Équipement et le carnet d'entretien restent au bâti seul. Ailleurs (Question, Bug, Actualité), la section est éteinte, et son motif ne parle plus du liseré doré.
- **Pourquoi** : une entreprise intervient aussi sur une étiquette de boîte aux lettres ou un encombrant ; un dossier « Chez le prestataire » ne pouvait pas dire lequel.
- **Conséquence** : ces dossiers entrent au bilan et aux avis du prestataire, qui comptent toutes ses affaires (#1646).
- **Remplace** : « l'intervenant, au bâti seul » (23/09/2026, #1092), jamais inscrit ici.
- **Tenu par** : `api/tests/test_intervenant_affaire.py`, `api/tests/test_categories_ticket_concordance.py`, `front/e2e/intervenant-hors-bati.spec.ts`.

### n° 133 · en vigueur — La liste des baux se cherche, nomme le bailleur, et se plie par locataire puis par lot
30/12/2026 · #4364 · l'utilisateur ; règles dérivées (l'élément seul, la portée, le bail terminé) · §3 Règles
- **Décidé** : Espace CS › Baux montre un bandeau par locataire (`SectionPersonneBaux`), son bailleur à côté de son nom, et dedans un bloc par lot ; un seul ouvert à chaque étage (n° 17). La recherche porte sur le locataire, le bailleur, le lot, l'e-mail et le téléphone, et garde tous les lots de la personne trouvée. Le bailleur vient de son compte, sinon du fichier des lots ; inconnu, l'écran le dit.
- **Règles dérivées** : une section ou un lot SEUL s'ouvre sans clic (`ouvertOuSeul`) ; replié n'est pas détruit, sauf « Terminer », qui se désarme ; un bail terminé sans bailleur enregistré n'en nomme aucun, le lot ayant pu être vendu. « Gestion locative » du bailleur se plie aussi, sans recherche ni bailleur ; « Mes lots » du locataire reste ouvert (écart au n° 105 : il n'a que ses lots).
- **Pourquoi** : « ajouter le nom du bailleur (qui manque à côté du locataire) », « une section principale est dépliée à la fois ». **Écarté** : des sections par bailleur.
- **Tenu par** : `front/e2e/baux-sections.spec.ts`, `api/tests/test_bailleur_nomme_au_conseil.py`, `npm run lint:accordeon`.

### n° 134 · en vigueur — Une clé, un matériel : une carte, et un seul geste en avant
30/12/2026 · #4362 · l'utilisateur (« efficace, rapide et donc à jour » ; clés et matériel ensemble, consommables en attente) ; règles dérivées (le geste, l'étiquette) · non écrit dans `SKILL.md`
- **Décidé** : Espace CS › « Matériel & clés » tient les deux natures en une liste filtrée. La carte repliée porte le geste du moment, « Je prends » ou « Je rends », en un appui et sans rien demander (retour attendu sous sept jours). Dépliée, un seul bouton est plein : rendre le mien, sinon prendre, sinon le retour du premier. Pour ajouter, le nom et le rangement suffisent. « En panne » ne s'offre qu'au matériel.
- **Pourquoi** : une liste qui demande une saisie à chaque sortie n'est plus à jour au bout d'un mois.
- **Sécurité** : le QR code d'une clé se colle à son rangement, jamais sur elle — il nomme la résidence ; l'étiquette ne porte que le repère. La cloche ne dit que le repère (« C-03 vous est confié »), jamais ce que la clé ouvre ni où elle se range.
- **Écarté** : un stock de consommables (ampoules) et la file d'attente sans réseau, hors de ce lot ; deux onglets, un par nature.
- **Tenu par** : `front/e2e/materiel-cles.spec.ts`, `api/tests/test_materiel.py`, `api/tests/test_materiel_rappels.py`.
