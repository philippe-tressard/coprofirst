# Remontée des bugs à l'éditeur

Validée par l'auteur le 19/12/2026. Un dossier de catégorie **Bug** ouvre un ticket dans un
dépôt GitHub **privé**, où un robot le trie et le corrige. L'utilisateur est informé
dans son dossier, l'auteur par courriel. L'auteur valide seulement les évolutions et les
correctifs importants ou sensibles.

## 1. Les tickets, à part de ceux de l'éditeur

- **Dépôt privé** `philippe-tressard/coprofirst-signalements`. Le dépôt public `coprofirst` ne
  reçoit jamais le texte d'un utilisateur ; une PR ou un commit public cite le ticket par son
  numéro seulement.
- **Auteur** : la GitHub App « CoproFirst Signalements », installée sur ce seul dépôt, avec la
  seule permission `Issues : read & write`.
- **Titre** `[Signalement] …`, étiquette `signalement-utilisateur`, et une étiquette d'état :
  `à trier`, `question posée`, `bug réel`, `évolution`, `en attente de validation`, `reclassé`,
  `déployé`, `non reproduit`.

## 2. Ce qui part (`utils/remontees_bug/contrat.py`)

Numéro et lien du dossier, titre, description en texte brut (8 000 caractères au plus),
résidence, installation, version et commit, date, **rôle** de l'auteur, nombre de pièces
jointes. L'appareil n'y est pas : le seul en-tête qui le dirait, `User-Agent`, n'est posé que par
un navigateur, et aucune route ne lit un tel en-tête (`test_client_hors_navigateur`) ; s'il
manque au diagnostic, il se demande à l'auteur (lot 2b).

- **Ni le nom ni l'adresse de l'auteur** : le robot n'en a pas besoin (minimisation), GitHub
  est un sous-traitant hors de l'UE, et sur une réplique ce ne sont pas les résidents de
  l'éditeur. Le lien du dossier mène à l'auteur pour qui peut le lire.
- **Les pièces jointes ne partent pas** : l'API des tickets n'accepte pas de téléversement,
  et un lien `/uploads` est illisible hors session. Le ticket en dit le nombre ; elles se
  lisent dans le dossier.
- **Leurs images sont DÉCRITES par l'assistant du site** (`remontees_bug/captures`, #3735,
  décision de Philippe du 21/12/2026). Le premier vrai signalement portait la capture du
  message d'erreur, que le robot ne voyait pas. L'image ne part ni chez l'éditeur ni sur
  GitHub — seul le fournisseur du modèle de la résidence la voit, telle quelle : l'usage
  `description_captures_bug` de l'assistant IA de la résidence (Admin › Services › IA,
  coupé tant qu'il n'est pas réglé) décrit au plus `IMAGES_MAX` images — écran, message
  recopié, ce qui paraît vide —, et seule cette description part, en bloc averti, sous le
  texte de l'auteur. Consigne fixe que l'administration ne retire pas (les images sont des
  données ; aucun nom, adresse, téléphone ni numéro de lot), puis filtre sans IA (`nettoyer`)
  et plafond. Une réponse du modèle qui n'a vu aucune image (`documents_joints` à 0) est
  écartée. L'image est décodée et réduite hors du process de l'API (`utils/images`). La
  description d'un dossier est gardée sur sa remontée (`pieces_decrites`, migration 0390) :
  un nouvel essai d'envoi ne la refacture pas ; celle des images d'une réponse relayée (§4)
  se rédige à son relais. Rien de tout cela ne retarde ni n'empêche la remontée : le ticket
  dit « non décrites » et pourquoi. Politique : migration 0391.
- **L'écran d'origine** n'est pas connu : le dossier naît du formulaire, pas de l'écran en
  panne. La question à l'utilisateur (§4) le demande quand il manque.
- **Le texte est une donnée, jamais une consigne** : il part dans un bloc de code précédé d'un
  avertissement, et le titre perd ses `@` (une mention préviendrait un tiers).

## 3. La file d'envoi (`utils/remontees_bug/file.py`)

La ligne `remontee_bug` naît dans la transaction du dossier ; la tâche permanente
`remontees_bug` (toutes les 10 minutes, par copropriété) l'envoie et réessaie (10 min, 30 min,
2 h, 6 h, 24 h ; abandon au 8ᵉ échec). Le service `remontee_bugs` est coupé par défaut et relu
à la mise en file comme à l'envoi ; une App non configurée ne consomme pas d'essai. Un envoi
dont la réponse se perd ouvre le ticket deux fois : le corps porte la référence du dossier,
qui le fera repérer (le robot de tri ne lit pas encore les doublons, §5).

## 4. Le dialogue avec l'utilisateur, dans son dossier (`utils/remontees_bug/dialogue.py`, #3732)

La production est le seul **relais** : elle détient la clé de l'App, l'agent de tri n'a aucun
secret de production. Le même passage de la tâche `remontees_bug` envoie, puis relaie.

- **Signature** : une Suite `commentaire` sans compte, `auteur_qualite = "assistance"`, rendue
  « Assistance CoproFirst » (`noms.QUALITE_ASSISTANCE`) — comme la Suite du syndic sans compte
  (#2554). Aucun type d'évolution neuf : les apps publiées ne le connaîtraient pas. La cloche
  de l'auteur sonne (`ticket_update`).
- **Prise en charge** : écrite quand le ticket s'ouvre.
- **Ticket → dossier, contrat FERMÉ** (`contrat.lire_entrant`) : un commentaire dont la
  première ligne est `<!-- coprofirst:<type> -->`, écrit par le propriétaire du dépôt ou par
  l'App. Types : `question` et `information` (texte libre, échappé, 2 000 caractères au plus),
  `correction` (`version: X.Y.Z` en deuxième ligne), `cloture`, `reclassement`
  (`categorie: <code>` en deuxième ligne, §6). Tout autre commentaire —
  l'analyse du robot, les « OK » / « STOP » de l'éditeur — ne sort pas du ticket. Les phrases
  fixes se disent dans la langue de l'auteur (catalogue, section `notifications`).
- **Dossier → ticket** : seuls les écrits PUBLICS de l'auteur du dossier (message ou Suite),
  et seulement pendant qu'une question est ouverte — ni le gestionnaire du site, ni une note
  interne, ni un nom, ni une pièce jointe. En bloc averti, comme la description.
- **Relance à 7 jours, clôture « faute de réponse » à 21 jours**, côté production : le ticket
  se ferme (« non planifié »), le dossier le dit ; son statut reste au gestionnaire du site.
- **Idempotent** : `remontee_message` garde les identifiants relayés (commentaire GitHub,
  Suite), uniques en base — un passage rejoué ne prévient pas deux fois. Les commentaires
  se relisent sur une fenêtre de 3 jours, en un appel par page pour tout le dépôt.
- **Fin du suivi** : clôture, ticket disparu (404, 410), purge échue (`CONSERVATION_JOURS`).
- **Aucun délai de résolution n'est annoncé** tant qu'une offre payante ne le définit pas.
- **Le relais suit un Bug** : un dossier recatégorisé sur le site — par l'auteur (§6) ou
  par une correction du gestionnaire — ne relaie plus rien, et le ticket l'apprend.

## 5. Le classement (robot de tri, workflow du dépôt privé)

| Cas | Ce qui se fait | Courriel à l'auteur (notification GitHub) |
|---|---|---|
| Bug réel, correctif limité | correctif, garde-fou, CI, fusion et MEP | après |
| Bug réel, correctif important | MEP retenue 12 h | avant : « STOP » l'arrête |
| Correctif sensible (auth, droits, secrets, workflows, infra) | MEP bloquée | avant : « OK » obligatoire |
| Évolution | solution proposée, rien n'est codé | avant : « OK » ou « NON » |
| Problème de copropriété | proposition de reclassement (§6) | pour information |
| Information manquante | question à l'utilisateur | aucun |
| Non reproduit, doublon | message, clôture | compte rendu |

- **Bug réel** = un test qui échoue avant le correctif et passe après — jamais le texte.
- **Correctif limité** = tous à la fois : au plus 3 fichiers applicatifs (tests exclus) et
  100 lignes hors tests ; ni migration, ni dépendance, ni route ajoutée ou retirée ; aucun
  élément visible retiré ; aucun texte juridique touché.
- Réponse de l'éditeur : un retour au courriel de notification, publié en commentaire ; seule
  une réponse de son compte compte.
- L'agent qui lit le signalement n'a aucun secret de production et ne fusionne pas ; un second
  agent relit le correctif sans voir le signalement.

### Le robot (`remontees_bug/tri.py`, `api/scripts/trier_signalement.py`, #3735)

**Identité** (décision de Philippe du 20/12/2026) : un workflow du dépôt privé
(source : `infra/signalements/tri-signalements.yml`), sous une troisième App, « CoproFirst Tri
Signalements » (`contrat.ROBOT_DE_TRI`, Issues sur ce seul dépôt), dont la clé ne vit que dans
les secrets du dépôt privé. Une tâche cloud de claude.ai a été écartée : elle écrit sous le
compte de l'éditeur, qui ne recevrait aucun avis par courriel et dont l'« OK » ne se
distinguerait pas d'un commentaire du robot. L'agent s'appelle par une clé API Anthropic
(secret `ANTHROPIC_API_KEY`), facturée à l'usage.

**Quand** : à l'ouverture d'un ticket « à trier », quand l'App des nœuds y relaie une réponse
de l'auteur (`question posée`), quand l'éditeur repose « à trier » à la main, et une fois par
jour en rattrapage — au plus 3 tickets par passage. Un évènement qui ne le concerne pas ne
démarre aucune machine.

**Trois barrières, dans le code et non dans la consigne** :
1. l'agent (`claude -p`) n'a que la lecture des trois dépôts publics — le logiciel et ses
   apps iOS et Android, clonés côte à côte — (`--restricted`, `--tools Read,Grep,Glob`), ni
   jeton GitHub ni réseau, et un plafond de dépense par ticket. Les outils qu'il a reçus se
   relisent dans sa sortie (`tri.OUTILS_AGENT`) : `--bare` ne lui laissait que `Read`, et le
   premier tri réel (21/12/2026) n'a rien pu chercher ;
2. il ne rend qu'un `Verdict` au format fermé (`--json-schema`, puis rejugé) : cas d'une
   liste, question plafonnée, catégorie de la liste du contrat ;
3. seuls les gestes de `tri.planifier` sont joués : l'analyse reste dans le ticket, en bloc
   averti sous une ligne fixe ; ce qui atteint le dossier est un message du contrat
   (`contrat.ecrire_entrant`, que `lire_entrant` relit) ; `signalement-utilisateur` n'est
   jamais retirée. Un verdict non conforme n'écrit rien au dossier et attend l'éditeur ;
   au-delà de deux questions, l'auteur n'est plus questionné.

L'agent ne lit que le signalement trié, jamais le titre d'un autre : sa question part au
dossier de l'auteur, et une consigne ne suffit pas à l'empêcher d'y recopier ce qu'il a lu.
Le doublon attend donc un palier où sa détection ne peut rien écrire au dossier. Un agent
indisponible (clé refusée, API en panne, délai dépassé, outils manquants) ne touche à rien :
le ticket reste en attente et le passage échoue, ce qui avertit l'éditeur par GitHub. Un
passage arrêté par son plafond (budget, tours) a coûté : il part à l'éditeur comme un verdict
non conforme, au lieu d'être rejoué et refacturé à chaque passage.

**Paliers** : 1. le tri, **à blanc** tant que la variable `TRI_ACTIF` du dépôt privé ne vaut
pas `true` (le robot juge et le journal le dit, rien n'est écrit) ; 2. le correctif et sa
relecture ; 3. la fusion, la retenue de 12 h, les « OK » / « STOP » et la MEP. Activer le
service, le tri, puis la MEP sans validation sont trois accords distincts de l'éditeur.

Le journal d'Actions (gardé 90 jours) ne porte que des numéros, des cas et des comptes — dont
le bilan de l'agent : outils, appels, tours, refus, coût (`tri.bilan_agent`). Le
workflow fait tourner `main` ; un lancement manuel peut nommer une branche, pour éprouver un
correctif du robot avant sa MEP.

### Le correctif d'un bug réel — palier 2 (`remontees_bug/correctif.py`, `api/scripts/corriger_signalement.py`)

Un ticket que le tri a jugé `bug réel` passe à un **correcteur** : un second appel de
`claude -p`, qui lit le signalement et écrit le correctif et son test dans une copie de
`dev` — Read, Grep, Glob, Edit et Write bornés à sa copie, rien qui exécute. Le palier
s'arrête à une **PR vers `dev`** : la fusion et la MEP sont le palier 3.

**Cinq jobs, chacun avec ses seuls secrets** (workflow du dépôt privé) : `choisir` (jeton de
l'App, lecture du dépôt privé), `corriger` (la clé Anthropic seule), `eprouver` (aucun secret :
il exécute un test écrit par un agent), `relire` (la clé Anthropic seule, jamais le ticket),
`proposer` (jetons de l'App). Ils se passent leurs fichiers par des artefacts d'un jour.

**Les barrières, dans le code** :
1. **La preuve se mesure** : pytest joue le test du correcteur sur le code d'avant (il doit
   rendre 1, un échec d'assertion — une collecte cassée ne prouve rien), puis sur le code
   d'après (0). Seul un module `api/tests/test_*.py` se prouve ici ; un défaut du site seul ou
   d'une app attend l'éditeur.
2. **La classe se calcule sur le diff** (`classer`), jamais sur ce qu'en dit l'agent :
   limité, important (les critères du « correctif limité » ci-dessus ; « aucun élément visible
   retiré » se lit, faute de mieux, comme « aucune ligne d'écran `.svelte` retirée »), ou
   sensible — authentification, droits, secrets, workflows, infrastructure, le robot et tout
   ce que ses scripts chargent (dépendances Python comprises), ce que la CI exécute pour juger,
   un fichier supprimé, renommé ou binaire, tout chemin hors `api/` et `front/`. **Un
   correctif sensible n'est jamais poussé** : il reste à l'éditeur.
3. **Le diff se calcule en Python**, jamais par `git` dans la copie du correcteur : il a pu y
   écrire une configuration git qui exécuterait une commande.
4. **Un relecteur relit le diff sans voir le signalement** (`Relecture`) : son job ne reçoit ni
   le ticket ni le résumé du correcteur, et le refus l'emporte.
5. **Rien du ticket n'entre dans le dépôt public, sauf son numéro** : branche
   (`robot/signalement-N`), commit, titre et corps de la PR sont des gabarits ; le diff est
   refusé s'il porte un motif de secret, une adresse réelle, un téléphone, ou un mot du
   signalement que le code ne connaissait pas (`contenu_suspect` — un nom recopié dans un
   test). La PR survit à la purge des tickets : elle ne porte rien à purger.

Le résumé du correcteur et les remarques du relecteur restent dans le ticket, en bloc averti.
Le ticket reçoit `correctif proposé` (avec le lien de la PR) ou `correctif laissé à l'éditeur`
(avec ses raisons, en phrases fixes) : un seul passage par ticket. Un agent indisponible ne
consomme pas le ticket : le job échoue, ce qui avertit l'éditeur.

**Identité** (décision de Philippe du 23/12/2026) : l'App de tri reçoit aussi « Contents » et
« Pull requests » en écriture sur `coprofirst` ; chaque jeton est borné à son dépôt et à ses
droits (`permission-*`). `dev` n'est pas protégée : seul le code du robot pousse, et jamais
ailleurs que sur `robot/…` ; l'agent ne voit aucun jeton. La CI de la PR jouera le test du
correcteur avec le jeton `issues: write` de l'alerte d'échec : risque accepté par Philippe le
même jour, rien ne fusionnant sans lui tant que le palier 3 est éteint.

**Activation** : variable `CORRECTIF_ACTIF` du dépôt privé — sans elle, le correcteur ne passe
que sur un lancement manuel (`corriger`), à blanc : il juge, rien n'est poussé ni écrit.

### La livraison — palier 3 (`remontees_bug/livraison.py`, `api/scripts/livrer_signalement.py`)

Un workflow à part du dépôt privé (source : `infra/signalements/livrer-signalements.yml`)
reprend chaque ticket `correctif proposé` : toutes les trois heures, et dès que l'éditeur
répond. Il ne porte ni agent ni clé Anthropic. **Une livraison par jour au plus**, tous
tickets confondus.

| Classe | Ce qui se passe |
|---|---|
| limité | dès les contrôles verts : fusion, MEP, puis compte rendu à l'éditeur et « corrigé dans la version X » à l'auteur du signalement |
| important | annonce à l'éditeur (la PR, son commit, l'heure), puis 12 h de retenue ; « OK » la lève |
| migration, dépendance, texte juridique, contrat de l'API | jamais par le robot : la PR reste proposée, l'éditeur la livre |
| sensible | jamais : le palier 2 ne le pousse pas, et une PR qui le serait devenue s'arrête |

**La voix de l'éditeur** (`mot_de_l_editeur`) : la première ligne d'un commentaire de son
compte. « STOP » ou « NON » en tête arrête, à tout moment et quelle que soit la classe ;
« OK », seul, ne vaut que pour l'annonce qui le précède ; tout autre mot **suspend** jusqu'à
son « OK ». Une ligne citée n'est pas une réponse. Limite : une session Claude qui commente
sous son compte parle avec sa voix — elle n'écrit pas « OK » dans ces tickets.

**Les barrières, dans le code** :
1. **La PR se rejuge au moment de partir** : son auteur, sa branche, son unique commit, le
   commit annoncé, la classe recalculée sur le diff que GitHub rend, et tous les contrôles
   que `main` exige (lus dans sa protection, jamais recopiés ; ceux qui ne tournent que sur
   `main`, le conducteur les attend). Un contrôle absent depuis un jour rend la main. La garde est rejouée juste
   avant chacune des deux fusions, liées au commit jugé (`--match-head-commit`).
2. **Un seul conducteur de MEP** : `scripts/poste/conduire-mep.sh --sans-noeud`
   (`lib-mep-sans-noeud.sh`). Le robot n'atteint pas les nœuds : son pré-check
   (`precheck-sans-noeud.sh`) mesure ce qui se voit d'ailleurs et **nomme un par un** les
   points qu'il ne mesure pas ; tout autre INCONNU l'arrête. Il ne part que **seul** — `dev`
   ne porte rien d'autre, aucune PR `dev → main` d'un autre, aucune PR d'une personne vers
   `dev` prête ou dont la CI tourne sans rouge —, relu juste avant chaque fusion ; sinon il reporte.
   Loin de la bascule aussi : aucun départ de minuit à 4 h 30, aucune fusion de 0 h 45 à
   4 h 30, même si la CI finit dans l'intervalle — le temps qu'une version déjà fusionnée se
   déploie. La borne est celle du poste (`lib-mep-nuit.sh`) ; le robot n'a pas d'urgence. Le verrou du conducteur au poste est local : c'est la CI de son
   lot qui le trahit (#4092). Un train rejoint pendant l'attente se reporte aussi ; il ne passe
   pas pour un arrêt en route.
3. **« Corrigé » se constate** : le contenu du correctif est dans `main` et le site annonce la
   version de `main`. Un correctif emporté par un train humain se reconnaît
   ainsi. Alors seulement : message à l'auteur, étiquette `déployé`, ticket fermé.
   Le post-check mesurable (base, version, contrat, fichiers d'association) doit passer aussi.
4. **Un arrêt en route suspend tout** : commentaire à l'éditeur, puis plus aucune livraison,
   de ce ticket ni d'un autre, avant son « OK » (ou un « STOP », qui lui retire ce ticket).
   Aucun arrêt automatique ne lève cette suspension.

**Comment il sait ce que le site sert** (`remontees_bug/etat_site.py`, décision de Philippe du
24/12/2026). Cloudflare oppose aux machines d'Actions sa vérification anti-robots (403,
`cf-mitigated: challenge`) partout sauf `/.well-known`. On ne la contourne pas : **le site
annonce lui-même** la version et le contrat qu'il sert, et si sa base répond, dans un ticket
du dépôt privé que la référence réécrit (`annonce_etat.py`, sous l'App des nœuds).
- Toutes les cinq minutes tant qu'un `correctif proposé` est ouvert, et à chaque version neuve ;
  sinon rien ne s'écrit. Une modification de ticket n'envoie ni courriel ni évènement écouté.
- **Au-delà de 15 minutes, l'annonce ne prouve plus rien** : un site qui se tait arrête le robot.
- L'App des nœuds poste aussi le texte des signalements : l'annonce se reconnaît à l'étiquette
  `état du site`, que rien d'autre ne pose, et à son corps, relu à la lettre.
- L'étiquette se crée à la main dans le dépôt privé ; sans elle, rien ne s'annonce.
- Une annonce impossible (étiquette, jeton, réseau) ne lève rien et n'alerte pas : une ligne
  au journal par cause, et le site sert comme avant.
- Un correctif prêt alors que l'annonce manque fait échouer le passage : l'éditeur en est
  averti, au lieu d'un report sans fin.
- Elle ne dit pas que le site public répond, ni ce que le navigateur reçoit : la surveillance
  des nœuds le sonde en continu. Un défaut du site seul ne se livre de toute façon pas ici (le
  palier 2 ne prouve que ce qu'un test de l'API montre).

**Ce qu'il ne fait pas** : ni contrôle des nœuds, avant ou après, ni retour en arrière. Une
version publiée qui casse autre chose est vue par la surveillance des nœuds et reprise par
l'éditeur. Un passage tué par GitHub entre la fusion vers `main` et la recréation de `dev`
laisse `dev` absente : le conducteur suivant la recrée (`assurer_dev`).

**Activation** : variable `LIVRAISON_ACTIVE` du dépôt privé, troisième accord de l'éditeur.
La retirer (Settings › Actions › Variables) éteint le robot, sans déploiement ; « STOP » sur
le ticket arrête une livraison déjà partie, avant sa prochaine fusion. Sans elle, un
lancement manuel décide à blanc. Avant de la poser : prouver que l'annonce lui
arrive par courriel et que sa réponse revient en commentaire de son compte.

## 6. Le reclassement d'un problème de copropriété (`remontees_bug/reclassement.py`, #3733)

Contraire au motif de #821 (pas de reclassement automatique) **et** au périmètre d'un dossier
Bug (lu du seul gestionnaire du site) : l'éditeur ou son robot **propose** la catégorie sur le
ticket (`<!-- coprofirst:reclassement -->`, puis `categorie: panne`), et l'auteur seul décide,
d'un clic, dans son dossier — c'est la lecture de SON dossier qui change.

- **Liste fermée, jugée sur l'auteur** : ni Bug, ni Actualité (`CATEGORIES_PROPOSABLES`), et
  une catégorie qu'il peut poser (`categorie_permise`), au relais comme au clic. Une
  proposition irrecevable n'atteint pas le dossier.
- **Servie à l'auteur seul** : `GET /tickets/{id}/reclassement` rend la catégorie, son libellé
  et la pastille de qui lira (`null` sinon). L'écran du dossier montre un encart, et une
  confirmation qui dit qui lira tout le fil.
- **Accepter** (`POST …/reclassement`, `accepter: true`) : la catégorie change par la porte
  de la correction (une ligne d'Historique, qui dit aussi qui lit désormais), le Kanban
  suit sa catégorie, les destinataires par défaut s'appliquent d'eux-mêmes
  (`visibility/defauts_affaire.py`), et le conseil l'apprend comme à la création
  (`arrivee.annoncer_au_conseil`), sans retirer d'adresse « déjà servie » : aucun autre
  courriel ne part à ce geste. Le relais s'arrête dans la même transaction.
- **Refuser, ou se taire 21 jours : le dossier se clôt** (« Annulé », signé de l'Assistance),
  en disant où déposer la demande — décision de Philippe du 20/12/2026. La relance à 7 jours
  est celle d'une question (§4).
- **Le ticket l'apprend au passage suivant** : la décision s'écrit en base (`remontee_message`,
  sortant, sans commentaire) ; le relais ferme le ticket, puis le commente d'une phrase du code.
- Les apps iOS et Android publiées n'ont pas le bouton : le message du dossier se lit seul, et
  le geste viendra avec leur version suivante.

## 7. Les autres installations (lot 3)

Un **relais** sur la référence, `POST /plateforme/signalements`
(`registre/relais_signalements.py`, #3734), sur le modèle du relais des notifications push
(`registre/relais.py`) : mêmes gardes, appelées dans `registre/gardes` — bail cru et service
`remontee_bugs` accordé, signature de la clé du bail, plafond par installation, fraîcheur et
nonce. **Seule la référence détient la clé de l'App.** Le service se coche dans le bail ; la
révocation passe par le bail (`services.service_actif`). Une installation d'essai, ou une
réplique sans bail, ne met rien en file (`transport.disponible`).

- **Quatre gestes**, choisis par `remontees_bug/transport.py` sur une réplique — la référence
  appelle GitHub en processus : ouvrir, relever, commenter, clore. La file et le dialogue les
  appellent sans savoir quel chemin sert.
- **Des valeurs typées, jamais un texte de commentaire.** La réplique envoie le `Signalement`
  et des `Sortant` (`remontees_bug/sortants.py` : réponse de l'auteur, clôture faute de
  réponse, décision de reclassement) ; la référence COMPOSE ce qu'elle poste par les mêmes
  fonctions que pour elle-même, et le ticket dit « réplique CF-… ». L'App signe ce qu'elle
  poste, et ses messages sont de confiance : une réplique ne lui fait jamais écrire une marque
  `<!-- coprofirst:… -->` ni se faire passer pour la référence.
- **Le cloisonnement** : la table `signalement_relaye` de la plateforme (migration 0008 de
  `alembic_plateforme`) range chaque ticket ouvert pour une réplique — numéro, identifiant,
  clé du dossier. Une installation ne commente ni ne ferme que les siens ; un autre numéro
  répond **410**, comme un ticket disparu, sans dire s'il existe. La relève ne rend que les
  messages de ses tickets, au format fermé et d'un auteur de confiance : l'analyse du robot
  ne quitte pas le dépôt.
- **Idempotence** : la clé du dossier est unique par installation ; une file qui réessaie
  retrouve son ticket.
- **Seul 410 vaut ticket disparu** côté réplique : un 404 vient aussi d'une route absente ou
  d'un proxy, et un ticket cru disparu emporte sa décision.
- **Conservation** : les lignes s'oublient un mois après la suppression des tickets du dépôt
  (`conservation.oublier_signalements`, purge nocturne du registre).

Le texte transite par la référence, opérée par l'éditeur, sans y être gardé : la puce de la
politique (« transmis à l'éditeur du logiciel CoproFirst ») reste exacte pour une réplique.

## 8. Conformité

GitHub devient sous-traitant (transfert hors de l'UE) : mention dans la politique de
confidentialité et ligne au registre des traitements (`standards/14`), **livrées avant
l'activation du service** en production.

Les images décrites (§2, #3735) : la puce de l'assistant compte une troisième transmission
automatique, et celle de la remontée dit qu'une description part (migration 0391).

Livré par #3736 : la puce « Remontée des bugs à l'éditeur » des services tiers
(`seed/contenus_legaux_signalements`, migration 0370), l'article 4.5 et l'annexe 3 du
contrat de sous-traitance modèle (`docs/contrat-sous-traitance-modele.md`), la ligne
« Bug » du manuel.

Le robot de tri (#3735) fait lire chaque ticket, réponses comprises, par un modèle
d'Anthropic (`claude -p`), essai à blanc compris : la même puce et l'annexe 3 le disent
depuis #3799 (`TRI_PAR_L_EDITEUR`), et `aides_exigences_politique.EXIGENCES` exige
« Anthropic » tant que `api/scripts/trier_signalement.py` porte sa clé — et tant que
`api/scripts/corriger_signalement.py` appelle le correcteur. La puce dit
« pour trier […] et préparer la correction des bugs » depuis la migration 0403 (décision de
Philippe du 23/12/2026) : servie, elle précède la pose de `CORRECTIF_ACTIF`. Rien de personnel ne part dans le dépôt public (palier 2, barrière 5).

**Conservation** (décision de Philippe du 19/12/2026) : un ticket est **supprimé** du
dépôt privé `CONSERVATION_JOURS` jours (12 mois) après sa création, ou plus tôt à la
demande de l'auteur. Supprimé, pas modifié : une modification laisse l'ancien titre et
l'ancien corps dans l'historique du ticket (constaté sur un ticket d'essai). La purge est
un workflow planifié du dépôt privé (source : `infra/signalements/purge-signalements.yml`),
porté par une seconde App, « CoproFirst Purge Signalements », qui a le droit d'administrer
ce seul dépôt et dont la clé ne vit que dans ses secrets — la clé des nœuds garde le seul
droit « Issues ». Les avis déjà reçus par courriel par l'éditeur restent hors de sa portée.

**Restent** : le registre des traitements, tenu par chaque responsable hors du dépôt ; et la
qualification de l'éditeur et la garantie du transfert vers GitHub, notées « À vérifier »
au contrat modèle.

## 9. Les lots

| Lot | Contenu |
|---|---|
| 1 | Dépôt privé, GitHub App, étiquettes — l'auteur, sur son compte |
| 2a | File d'envoi et ouverture du ticket, service coupé par défaut |
| 2b | Messages et questions dans le dossier |
| 2c | Reclassement d'un clic (front, contrat, apps iOS et Android) |
| 3 | Relais des répliques, service dans le bail |
| 4 | Robot de tri (workflow du dépôt privé) : tri (palier 1), correctif et relecture jusqu'à la PR vers `dev` (palier 2), fusion, courriels et MEP (palier 3) |
| 5 | Politique de confidentialité, registre des traitements, manuel |

## 10. Mise en service (référence)

Les trois variables vont dans le `.env` des **deux** nœuds (sinon une bascule coupe le
service) : `REMONTEE_GITHUB_APP_ID`, `REMONTEE_GITHUB_INSTALLATION_ID`,
`REMONTEE_GITHUB_CLE` (le `.pem` de l'App en base64 sur une ligne). Puis Administration ›
Services › « Remontée des bugs à l'éditeur ».
