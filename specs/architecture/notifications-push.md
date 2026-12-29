# Notifications push — le relais APNs de la plateforme (#2458)

> ⏸ **État au 19/11/2026 : le relais est écrit, branché sur FCM et APNs, et éteint
> faute de secrets posés.** Le relais répond sous le nom dédié du registre
> (`registre/relais.py`) ; une installation lui parle par `transport.TransportDeLInstallation`.
> Rien ne part tant que Philippe n'a pas posé le compte de service FCM et la clé `.p8`
> (`scripts/exploitation/poser-secret-push.sh`) ni allumé le service `notifications_push`,
> coupé partout. Seules sonnent sur un téléphone l'**alerte d'une actualité ⚡ urgente** et,
> chez le conseil et l'administration, celle d'un **dossier urgent** (décisions de Philippe des 17 et
> 18/11/2026, puis du 29/12/2026 : §6.4 et §12).
> Côté apps : philippe-tressard/coprofirst-ios#283 et philippe-tressard/coprofirst-android#280.

> 🧭 **Spécification de CIBLE, validée par Philippe le 03/11/2026** (§10). Écrite le
> 02/11/2026 pour le chantier de l'application iOS native (#2460) ; comme
> [`multi-coproprietes.md`](multi-coproprietes.md), elle n'est pas historique et se
> tient à jour **à chaque arbitrage**, daté. Les lots d'implémentation (§9) sont
> ouverts ; ce qu'ils ont livré se lit dans leurs tickets.
>
> **Où la vérité se lit** : l'avancement, dans les tickets (#2458, chapeauté par
> #2460) ; les décisions et leurs raisons, ici ; une fois le code écrit, les règles
> dans les modules qu'il nomme (§8) et les garde-fous qui les tiennent — ce document
> ne recopiera pas leurs listes.

## 1. Le besoin et la difficulté

L'application iOS (stack.md § [Application mobile](stack.md#application-mobile))
reçoit des **notifications push APNs dès sa v1**. Aujourd'hui, rien de tel n'existe :
ni Web Push, ni APNs ; seule la **cloche** de l'application (`models/notifications.py`,
`routers/notifications.py`), alimentée par une seule porte, `utils/cloche` (#1187).

**La difficulté propre au multi-installations** : APNs n'accepte un envoi que signé
par la **clé `.p8`** du compte Apple Developer de CoproFirst (équipe `GUX8KASNTG`,
application `fr.coprofirst.app`). Cette clé ne peut **pas** être confiée aux
installations : le code est public et chaque exploitant le modifie librement (§4.11 de
`multi-coproprietes.md`, « ce que *non détournable* peut vouloir dire sous l'AGPL ») ;
une clé posée chez lui serait une clé donnée — elle permettrait d'écrire à **tous** les
téléphones de toutes les installations.

## 2. Le principe

Un **relais de notifications**, opéré par la plateforme à côté du registre, **seul**
détenteur de la clé `.p8`. Une installation ne parle jamais à Apple : elle demande au
relais d'avertir un appareil, par une requête **signée de sa clé Ed25519** et
**accompagnée de son bail** ; le relais vérifie les deux, compose lui-même la charge,
et la transmet à APNs.

```
[cloche de l'installation] ──▶ utils/cloche._poser ──(après commit)──▶ client du relais
                                                                           │ HTTPS, signé (Ed25519) + bail
                                                                           ▼
                                                [relais — référence, nom dédié du registre]
                                                    vérifie bail, signature, fraîcheur, débit
                                                                           │ HTTP/2, JWT ES256 (.p8)
                                                                           ▼
                                                                    [APNs d'Apple] ──▶ iPhone
                                                                                         │ à l'ouverture
                                                                                         ▼
                                                              GET /notifications sur l'installation
```

**La notification push ne porte rien** : elle dit seulement « il y a du nouveau
dans telle installation ». L'application lit le détail **par l'API**, à l'ouverture,
avec la session de la personne — la même porte que la cloche.

## 3. Les décisions

| # | Sujet | Proposition | Raison |
|---|---|---|---|
| N1 | Détenteur de la clé `.p8` | **la référence seule**, comme la clé des baux (`CLE_SIGNATURE_BAUX`) : un réglage de son environnement (§4.8 bis), créé sur l'actif, jamais sur le poste ni dans le dépôt | la seule pièce secrète ; tout le reste tient avec le code lu |
| N2 | Où répond le relais | sous le **nom dédié du registre**, préfixe `/plateforme/` — `POST /plateforme/notifications` ; un nom propre viendra avec la sortie de l'application (§10, décision 1) | le tunnel n'ouvre déjà que `/api/plateforme/` sous ce nom (règle 8 du §4.11) ; un second nom (`push.coprofirst.fr`) ne s'impose que si le relais déménage — le nom dédié le permet déjà |
| N3 | Qui le relais admet | une installation dont le **bail se croit** (signé par la clé des baux de son époque, non échu, état `active`) et qui **autorise le service** `notifications_push` ; la requête est signée par la clé dont le bail porte l'empreinte | le levier est le bail (D23) ; le relais n'a pas besoin de lire la base `plateforme` : il juge sur pièces, et peut déménager sans elle |
| N4 | La charge | **composée par le relais**, jamais par l'installation : un texte générique fixe et l'**abonnement** opaque (§5) | une installation modifiée ne peut rien glisser vers Apple : la garantie tient chez qui détient la clé, pas dans le code d'autrui |
| N5 | Ce que l'installation envoie | un schéma **fermé** (champs inconnus refusés) : l'appareil (jeton, environnement), l'abonnement, le **niveau** (`normal` ou `urgent`, §10 décision 2), l'horodatage et un nonce — rien d'autre | la minimisation se contrôle par le contrat, pas par la bonne foi ; le niveau est la seule information sur le contenu, et elle est arbitrée |
| N6 | Où naît l'envoi | **une seule porte** : là où se pose une notification de cloche (`utils/cloche._poser`), après le commit de la transaction | la cloche suit déjà le profil (#1187) ; un appel dispersé dans les routeurs recréerait les vingt-deux copies d'avant #1187 |
| N7 | Le service | `notifications_push` dans `utils/services.SERVICES` : **coupé par défaut** partout, et sur une réplique soumis au bail (il n'entre pas dans `SERVICES_HORS_BAIL`) | rien ne sort de l'installation sans accord (§4.8) ; en démo, aucun service ne s'allume (#1902) |
| N8 | Le journal | des **identifiants** : l'installation, l'`appareil.id`, l'`apns-id` rendu par Apple et le statut — **jamais** un jeton d'appareil, même tronqué | un jeton d'appareil est un identifiant d'une personne ; la règle de `utils/journal_securite` (#777) vaut ici |
| N9 | Une panne du relais | la cloche ne perd rien : le push est un **avertissement de plus**, jamais le seul chemin d'une information | la référence est derrière une box résidentielle (§4.11, règle 4) |

## 4. Le relais (côté référence)

**Une route publique, gardée dans cet ordre** — l'ordre du registre
(`registre/routeur.py`), dont le relais reprend les gardes **en les appelant**,
jamais en les recopiant :

1. **Servie seulement ici** : chez la référence dont le relais est configuré, sous
   le nom dédié (`servi_ici`) ; ailleurs, 404.
2. **Taille et débit plafonnés** : une requête de quelques centaines d'octets ; un
   plafond **par installation** (identifiant du bail) en plus de celui par adresse —
   une installation bavarde ne prive pas les autres.
3. **Le bail se croit** : la fonction qui le juge est **celle de l'installation**,
   `inscription/constat.constater` (par `bail_valide` : clés par époque, clés révoquées,
   empreinte de la clé de l'installation ; puis l'échéance et l'état) — une seule règle
   pour « ce bail est-il bon ? ». Puis : état `active`, `notifications_push` dans
   `services_autorises`.
4. **La requête est signée** par la clé dont le bail porte l'empreinte, sur les
   octets reçus (`registre/signature.verifier`).
5. **Fraîche et unique** : `emis_le` à moins de 5 minutes de l'horloge du relais, et
   un nonce jamais vu dans cette fenêtre — un envoi rejoué n'avertit pas deux fois.
   Le cache des nonces est un état de **processus** de la plateforme, pas d'une
   copropriété (`DU_PROCESSUS` de `test_etat_module_par_copropriete.py`, avec sa
   raison).

**Puis la transmission** (`utils/push/relais.transmettre`, la même pour la route et
pour la référence elle-même) : FCM pour un appareil `fcm` (§11), APNs pour un appareil
`apns` (`utils/push/apns.TransportApns`, #2494) ; un refus motivé tant que le secret de
la plateforme manque. L'envoi à APNs : HTTP/2 (`httpx[http2]`) vers `api.push.apple.com` (ou
`api.sandbox.push.apple.com` pour un appareil de développement), jeton
d'authentification JWT ES256 signé par la clé `.p8`, renouvelé entre 20 et
60 minutes comme Apple l'exige, `apns-topic: fr.coprofirst.app`.

**Ce que le relais répond** à l'installation : `envoye`, `jeton_perime` (APNs a
répondu `410 Unregistered` ou `400 BadDeviceToken` — l'installation retire l'appareil)
ou `refuse` avec un motif en clair, sans rien répéter de la requête.

**Ce que le relais ne garde pas** : aucun jeton d'appareil, aucune table d'appareils.
Il transmet et oublie ; son journal ne porte que ce que N8 admet.

**La référence pour elle-même** : elle n'a pas de bail (elle les signe, règle 7 du
§4.11). Elle passe par la **même fonction de transmission** que le relais, en
processus, sans requête vers elle-même ; seul le contrôle du bail est sans objet.
Son service `notifications_push` reste coupé tant que son administrateur ne l'allume
pas.

## 5. La charge — sans aucune donnée personnelle

`standards/14` §3 bis : ce qui part chez Apple ne dit **ni qui, ni quoi, ni où**.

```json
{ "aps": { "alert": { "title": "CoproFirst", "body": "Vous avez une nouvelle notification.",
                      "loc-key": "Vous avez une nouvelle notification." },
           "sound": "default", "mutable-content": 1 },
  "a": "<abonnement>" }
```

Pour un avis **urgent** seulement (`Notification.urgente` : fuite, ascenseur bloqué),
`aps` porte en plus `"interruption-level": "time-sensitive"` — il traverse le mode
Concentration (§10, décision 2). Tous les autres partent au niveau normal.

- **L'abonnement** est un identifiant aléatoire **tiré par l'application** à
  l'enregistrement de l'appareil, un par installation où la personne est connectée.
  Il ne signifie rien hors du téléphone : c'est l'application qui sait à quelle
  installation il correspond, et y lit `GET /notifications`.
- **Ni** le nom de la résidence, **ni** son adresse, **ni** le titre de la
  notification, **ni** son type, **ni** l'identifiant d'un utilisateur ou d'une
  notification : Apple apprendrait sinon qu'un téléphone appartient à telle résidence,
  ou ce qui s'y passe.
- **`apns-collapse-id` = l'abonnement** : plusieurs notifications rapprochées ne font
  qu'**une** bannière sur le téléphone (la règle « jamais deux fois le même avis pour
  un même fait » vaut aussi ici).
- Le texte est **fixé par le relais**, en français ; il n'est pas un réglage d'une
  installation (N4). L'app le traduit dans la langue de l'appareil par une **clé** de son
  catalogue (#3320) : `loc-key` chez Apple — la phrase française elle-même, qu'une app
  qui ne la connaît pas affiche telle quelle. Chez Google, **aucun texte ne part** (#3506) :
  un message de données (`data: {a}`, `collapse_key`, priorité), sans bloc `notification` —
  le SDK Firebase en afficherait le `body` français sans lire `body_loc_key`. L'app Android
  compose la bannière elle-même, app fermée comprise, avec la phrase de `CORPS` traduite par
  ses ressources. La priorité reste `high` pour un avis urgent seulement : un message de
  données en priorité normale peut attendre une fenêtre du mode Doze, comme une notification
  normale le pouvait déjà ; un avis ordinaire n'a pas à réveiller le téléphone. La bascule
  a précédé l'allumage du relais Android : aucune version publiée ne recevait de push, donc
  aucune version minimale n'a été relevée.
- **Le détail se lit sur le téléphone, il ne part pas** (#4053) : `mutable-content` laisse
  l'extension de l'app iOS remplacer ce texte par ce qu'elle lit auprès de l'installation
  (§6.6) ; l'app Android fait de même à la réception de son message de données. Le texte
  générique reste le repli d'une lecture qui échoue. Une app sans extension ignore la clé.
- **Aucune pastille** (`badge`) : aucun nombre ne part chez Apple ; l'application
  calcule ses non-lues à l'ouverture (§10, décision 3).

## 6. L'installation

### 6.1 La table `appareil`

| Colonne | Sens |
|---|---|
| `id` | identifiant, le seul que le journal écrit |
| `utilisateur_id` | FK `utilisateur.id` — à qui l'appareil sonne |
| `jeton` | le jeton APNs ou FCM, **en clair** (voir ci-dessous), unique |
| `plateforme` | `apns` (iPhone, défaut) ou `fcm` (Android, #2789) — le service à qui le relais transmet, et le motif du jeton (`envoi.MOTIFS_JETON`) |
| `environnement` | `production` ou `developpement` — l'APNs à viser |
| `abonnement` | l'identifiant opaque tiré par l'application (§5), unique |
| `cree_le`, `vu_le` | `NaiveDatetime` par `horloge.maintenant()` ; `vu_le` se rafraîchit à chaque enregistrement |

⚠️ **Le jeton se garde en clair, et c'est une exception déclarée** à la règle « un
jeton se stocke par son empreinte » (#1389) : celle-ci vise les jetons qu'on
**vérifie** (rafraîchissement, liens), qu'une copie de la base rendrait utilisables. Un
jeton APNs ne s'utilise qu'avec la clé `.p8`, que l'installation n'a pas ; et on doit
le **transmettre**, pas le comparer — une empreinte ne servirait à rien. L'exception
est écrite avec sa raison dans le modèle (`models/appareils.py`), et sa contrepartie
— le jeton n'entre jamais dans un journal — est tenue par un test.

La table est une **donnée de la copropriété** (base de l'installation, §4.3) : elle
part dans l'export (#1749) et dans l'export des données d'une personne, et ne
remonte **jamais** au registre — le rapport nocturne compte au plus des appareils, il
ne les nomme pas.

### 6.2 Les routes

| Route | Dépendance | Geste |
|---|---|---|
| `POST /appareils` | `get_current_user` | enregistre (ou rafraîchit) `{plateforme, jeton, environnement, abonnement}` (`plateforme` absente = `apns`, l'app iOS déjà publiée ; `environnement` sans objet pour `fcm`) pour la personne connectée ; un jeton déjà connu sous un autre compte **change de main** — le téléphone a changé de session |
| `DELETE /appareils/{abonnement}` | `get_current_user` | retire l'appareil de la personne — appelé par l'application à la **déconnexion** ; l'abonnement d'un autre compte rend 404 |
| `POST /appareils/{abonnement}/jeton-lecture` | `get_current_user` | émet le **jeton de lecture** de CE téléphone (§6.6) : `{jeton, expire_le}`, rendu une fois ; il remplace le précédent |
| `GET /appareils/avertissement` | `lecteur_du_compte` | la dernière alerte ⚡ du compte, pour la bannière (§6.6) ; 404 s'il n'y en a pas de récente |

Préfixe au pluriel, tag `appareils`, nommage français (#1056). Client TypeScript : aucun
— la PWA n'enregistre pas d'appareil ; le client Swift se génère du contrat publié
(#2456).

**Aucun réglage par personne** (§10, décision 4) : ni choix « sur mon téléphone »
dans le Profil, ni route pour en écrire un. Le profil de la cloche décide déjà ce qui
sonne (§6.4), et les réglages de notifications d'iOS décident du reste.

### 6.3 Quand un appareil disparaît

L'appareil suit les **sessions** de la personne — une session fermée ne doit pas
laisser un téléphone sonner :

- **déconnexion** : la route ci-dessus ;
- **toutes les sessions fermées** — rejeu d'un jeton de rafraîchissement, mot de
  passe changé ou réinitialisé : la porte qui les ferme,
  `auth/jetons_rafraichissement.revoquer_sessions`, retire aussi ses appareils ;
- **compte supprimé, désactivé ou banni** : `utils/suppression_compte.supprimer_compte`
  et les gestes du cycle de vie du compte ;
- **jeton périmé** : la réponse `jeton_perime` du relais ;
- **abandon** : un appareil que l'application n'a pas ré-enregistré depuis 60 jours
  (`vu_le`) se purge, par la tâche de purge existante (`POST /admin/maintenance/purges`).

### 6.4 La porte d'envoi

L'envoi naît **dans `utils/cloche._poser`, et nulle part ailleurs** — c'est déjà le
seul endroit où une `Notification` se construit (🔒 `test_cloche_porte_unique.py`). Il
hérite donc de ce que la cloche décide déjà : le **profil** (`sonner`) et les **motifs
système** (`sonner_systeme`). Une cloche qui ne sonne pas ne pousse rien.

1. `_poser` note, dans la session SQLAlchemy, le destinataire à avertir.
2. **Après le commit** seulement, l'envoi part, hors de la requête : une
   notification annulée par un `rollback` n'a pas averti un téléphone.
3. Un envoi par **appareil** du destinataire ; un échec est journalisé (N8), jamais
   remonté à la requête qui a posé la notification.
4. Rien ne part si le service est coupé (`service_actif(cfg, SERVICE_PUSH)`)
   — en démo, jamais.
5. Hors requête, l'envoi se fait dans le contexte de la copropriété
   (`contexte.dans(copro)`) : la configuration et les appareils lus sont les siens.
6. Le **niveau** de l'envoi est `urgent` si l'une des notifications du commit pour ce
   destinataire l'est (`urgente`), `normal` sinon — rien d'autre du contenu ne la suit.
7. **Seule l'alerte part** (18/11/2026, §12) : `noter` ne retient qu'une notification du
   type `porte.TYPE_POUSSE` (« urgence »), celle que pose `alerte_actualite.poser_l_alerte`
   — pour une actualité, et depuis le 29/12/2026 pour un dossier (`utils/alerte_dossier`).
   Toute autre cloche reste dans l'application.

### 6.5 Le service

Une entrée de `utils/services.SERVICES` — la liste fait foi là, pas ici :

- libellé : *Notifications sur téléphone (iOS)* ; clé d'activation `push_actif` ;
- **ce qu'on perd** en le coupant : *« Les téléphones ne sonnent plus ; la cloche de
  l'application reste, et l'application iOS la montre à l'ouverture. »* ;
- requis : aucun réglage de l'installation — le relais est celui de la plateforme ;
- sur une **réplique**, `autorise_par_la_reference` exige le service dans le bail ;
  le registre peut l'accorder sans changer le format du bail (`services_autorises`
  est une liste de codes, `SERVICES_AUTORISABLES` s'en déduit).

### 6.6 La bannière détaillée (25/12/2026, #4053)

Philippe veut, sur la bannière d'une alerte ⚡, son titre, ses pastilles et ses premières
lignes. Rien de cela ne passe par Apple ni Google : le signal réveille l'app, qui lit le
détail auprès de l'installation.

- **Par un jeton à lui** : l'app est fermée, et sa session est gardée derrière la
  biométrie. Le téléphone connecté demande d'avance un jeton de lecture, le range pour ce
  seul usage, et le redemande en ré-enregistrant son appareil. C'est la portée
  `avertissement` des jetons d'appareil (`auth/jetons_appareil.PORTEES`) : une route, en
  lecture ; ni la cloche, ni le profil, ni écriture.
- **Il tombe avec l'appareil** : la ligne `jeton_avertissement` part avec celle de
  l'appareil, en base, par tous les chemins du §6.3 ; un téléphone qui change de compte le
  perd ; un mot de passe changé le fait taire. Seule son empreinte se garde.
- **Ce que la route rend** : `notification_id`, `titre`, `etiquettes`, `extrait`, `urgente`,
  `lien` — la dernière alerte de moins de 24 heures (`utils/pastilles_cloche.RECENTE`). Les
  droits se jugent à la lecture : une actualité ou un dossier que la personne ne lit plus rend 404.
- **Le même texte partout** : l'extrait EST le corps de la notification de cloche, le début
  de l'actualité, du dossier, ou de la Suite qui les rend urgents
  (`alerte_actualite.corps_de_l_alerte`).
  Le code n'y ajoute ni nom, ni coordonnée, ni lot.
- **Les pastilles** sont celles du Fil, plus le lieu et la catégorie
  (`badges_fil.etiquettes_dossier`) ; `GET /notifications` les sert aussi.

Les consignes d'Apple et de Google relues ce jour-là, et ce qu'elles interdisent aux apps
(pas de second son, aucun canal recréé, un texte neutre quand les aperçus sont masqués),
sont dans le ticket. La politique de confidentialité le dit (migration 0412), par un texte
accepté par Philippe le 25/12/2026 ; sa version anglaise attend sa relecture (#3303).

## 7. Conformité

- **Donnée personnelle** : le jeton d'appareil et l'abonnement sont des identifiants
  pseudonymes d'une personne. Finalité : l'avertir de ce qui la concerne dans sa
  résidence ; base légale : son geste (elle installe l'application, accepte les
  notifications dans iOS et les retire quand elle veut) ; durée : celle de ses
  sessions (§6.3). La **politique de confidentialité** de l'installation le dira
  avant que le service s'allume.
- **Destinataires** : le relais (la plateforme, qui ne garde rien, N8) et **Apple**,
  hors de l'Union, qui reçoit le jeton et la charge générique — c'est le prix d'APNs,
  à déclarer dans la politique et dans la fiche de confidentialité de l'App Store.
- **Opérateur de plateforme** (D5) : par le relais, il voit passer des identifiants
  d'installation et des jetons, jamais un contenu ni un nom ; son journal ne garde que
  les premiers.

## 8. Les garde-fous attendus du code

Chacun naîtra avec son lot, et c'est son **test** qui tiendra la règle — pas cette
liste :

- l'envoi n'est appelé que depuis `utils/cloche` (comme `test_cloche_porte_unique.py`) ;
- la charge envoyée à APNs n'a que les clés de §5, quoi que contienne la requête ;
- le relais refuse : sans bail, bail échu ou d'une clé révoquée, service non accordé,
  signature d'une autre clé, horodatage hors fenêtre, nonce rejoué, champ inconnu ;
- aucune ligne de journal ne contient un jeton d'appareil (comme
  `test_journal_securite.py`, chez la fonction et ses appelants) ;
- `revoquer_sessions` et la suppression d'un compte retirent ses appareils ;
- le service est coupé par défaut, et coupé sur une réplique sans bail qui l'accorde
  (`test_services_registre.py`) ;
- le nouveau routeur est nommé par un test (`test_routeurs_nommes_par_un_test.py`) et
  sa table enregistrée (`test_modeles_enregistres.py`) ;
- une dépendance neuve pour HTTP/2 (`h2`, via `httpx[http2]`) passe la liste blanche
  des licences (`scripts/ci/licences_politique.py`).

## 9. Les lots d'implémentation

Ouverts le 03/11/2026 : P1 #2494, P2 #2493, P4 #2495 ; P3 vit dans le dépôt de
l'application.

| Lot | Contenu | Dépend de |
|---|---|---|
| P1 | **Le relais** côté référence : route, gardes, transmission, journal — **écrit le 18/11/2026 avec FCM** (#2789), **APNs branché le 19/11/2026** (#2494, clé `.p8` en `APNS_CLE` et `APNS_ID_CLE`) | la clé `.p8` créée par Philippe dans le compte Apple Developer — créée le 18/11/2026, à poser |
| P2 | **L'installation** : table `appareil` et sa migration, routes, porte d'envoi dans `utils/cloche`, service, purges, suppression avec les sessions | P1 (pour l'essai de bout en bout ; le code peut précéder) |
| P3 | **L'application** (dépôt `coprofirst-ios`) : demande d'autorisation, enregistrement à la connexion, retrait à la déconnexion, lecture de `GET /notifications` à l'ouverture | P2 et le contrat publié (#2456) |
| P4 | **Politique de confidentialité** et fiche de l'App Store | P2 |

## 10. Les décisions de Philippe (03/11/2026)

Les quatre questions posées par cette spécification ont été tranchées le
03/11/2026 (#2458), en suivant les recommandations :

1. **Nom du relais** : le **nom dédié du registre** pour l'instant (N2) ; un nom
   propre quand l'application sortira.
2. **Urgence** : le niveau *time-sensitive* d'iOS pour les seuls avis **urgents**
   (fuite, ascenseur bloqué) ; tous les autres au niveau normal (N5, §5, §6.4).
   Apple apprend qu'un avertissement est urgent, rien de plus.
3. **Pastille** : **non** en v1 — l'application la calcule à l'ouverture, aucun
   nombre ne part chez Apple (§5).
4. **Réglage par personne** : **non** — les réglages de notifications d'iOS
   suffisent, pas de doublon avec le profil de la cloche (§6.2).

## 11. Android — Firebase Cloud Messaging (16/11/2026, #2789)

Philippe a accepté le 16/11/2026 le SDK Firebase Messaging dans l'app Android. Même
principe, même charge vide : le relais transmet un appareil `fcm` à **FCM HTTP v1**
(`utils/push/fcm.TransportFcm`), au nom du **compte de service** du projet Firebase de
CoproFirst, détenu par la **référence seule**, comme la clé `.p8` (N1). La charge
(`envoi.charge_fcm`) : aucun texte (un message de données, §5, #3506), `data.a` = l'abonnement,
`android.collapse_key` = l'abonnement, `android.priority` = `high` pour un avis urgent
seulement. `UNREGISTERED` ou `INVALID_ARGUMENT` → `jeton_perime`. Une montre Wear OS
reprend l'avis du téléphone ; elle ne reçoit rien de plus. La politique de
confidentialité nomme Google et FCM (migration 0342).

**Branché le 18/11/2026** (« voie A », décision de Philippe) : le relais transmet un
appareil `fcm` par `TransportFcm`, au compte de service du réglage `FCM_COMPTE_SERVICE`
(`utils/push/relais`) ; sans lui, il refuse et rien ne part.

**Gestes de Philippe** : créer le projet Firebase et son compte de service (rôle
*Firebase Cloud Messaging API Admin*), le poser sur la référence seule par
`scripts/exploitation/poser-secret-push.sh` (les deux `.env`, le fichier effacé) ; le
fichier `google-services.json` de l'app Android ; allumer le service
`notifications_push`.

## 12. Ce qui sonne sur un téléphone : l'alerte

### 12.1 D'une actualité ⚡ (18/11/2026, #2789)

Décision de Philippe, mot pour mot : « les actualités ⚡ Marquer urgente en provenance de
CS ou du syndic », précisée le même soir par « oui, la recommandation ». Les trois points
qu'elle laissait ouverts, tranchés :

1. **La porte unique est gardée (N6)** : publier une actualité ne faisait sonner la cloche
   d'aucun résident (WhatsApp, courriels, affiche seulement). Une actualité qui **devient**
   urgente (⚡, à sa publication, à sa correction ou dans une Suite) fait donc sonner la
   cloche de ses **lecteurs** — `ticket_visible`, l'auteur du geste excepté, chacun selon
   son profil —, et seules ces notifications-là partent vers un téléphone. Une fois par
   passage à l'urgence ; rien d'une actualité réservée au conseil.
2. **« CS » = les modérateurs** : le geste ⚡ d'un membre du conseil syndical ou d'un
   administrateur (`est_moderateur`).
3. **Le syndic, pour la suite** : un compte syndic (statut `syndic`) ne publie pas
   d'actualité (#1091) ; ses droits ne changent pas. Il comptera le jour où il le pourra.

La cloche et la bannière disent le début de l'actualité depuis #4053 (§6.6) ; ce qui sonne,
et chez qui, n'a pas changé.

La règle vit dans `utils/alerte_actualite` (qui sonne) et `utils/push/porte.TYPE_POUSSE`
(ce qui part) ; 🔒 `test_alerte_actualite.py`, dont un contrôle exige que chaque chemin du
geste ⚡ (`appliquer_options`) appelle l'alerte.

### 12.2 D'un dossier urgent (29/12/2026, #4325)

Décision de Philippe : « Oui, fais sonner ». Un dossier urgent faisait déjà sonner la cloche
du conseil, sans que son téléphone le dise. Il pose désormais une alerte :

1. **Chez qui** : le conseil syndical et l'administration
   (`destinataires.membres_cs_ou_admin`), jamais les autres résidents ; chacun selon son
   profil et son droit de lire (`ticket_visible`), l'auteur du geste excepté. Le syndic
   n'est pas alerté : il garde la cloche ordinaire de tout dossier créé urgent, sans
   sonnerie ; s'il ne peut pas l'ouvrir, l'avis est neutre (« Dossier urgent de la
   résidence »), sans rien du dossier ni lien (#4327). S'il est aussi du conseil ou de
   l'administration, il suit leur règle.
2. **Quand** : à la création d'un dossier urgent — l'alerte y **remplace** la cloche
   « Nouveau ticket », une notification par personne —, puis quand un dossier le devient.
   Un dossier déjà urgent qu'on corrige ou qu'on suit ne resonne pas.
3. **Ce que dit l'alerte** : le début du dossier, ou de la Suite qui le rend urgent — le
   texte de la cloche, borné comme pour une actualité.

| Chemin | L'alerte |
|---|---|
| dossier créé urgent | sonne |
| case « Urgente » ou priorité, à la correction du dossier | sonne si elle le rend urgent |
| Suite ajoutée ou corrigée | de même |
| bogue urgent rendu à la copropriété (reclassement accepté, catégorie changée) | sonne : le conseil n'en savait rien |
| dossier né d'un courriel, d'une visite périodique, de l'accueil d'un arrivant, d'un point du conseil | ne naît jamais urgent : ne sonne pas |
| fusion de dossiers | ne touche pas la priorité : ne sonne pas |
| bogue | n'est pas l'affaire du conseil : ne sonne pas |
| actualité urgente devenue dossier | a déjà sonné : ne resonne pas |

La règle vit dans `utils/alerte_dossier` ; 🔒 `test_alerte_dossier.py`, dont un contrôle
refuse une écriture de la priorité hors des chemins qui appellent l'alerte.
