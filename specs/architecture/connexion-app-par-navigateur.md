# Connexion à l'app par le navigateur — la passkey sur toute installation (#3905)

> 🧭 **Serveur et page codés, apps à venir** (25/12/2026) : aucune app n'offre encore le geste.
> **Où la vérité se lit** : l'avancement, dans les tickets ; les règles, en tête de
> `auth/remise_app.py` et de la page ; les décisions et leurs raisons, ici, à jour de chaque
> arbitrage, daté.

## 1. Le besoin

Un administrateur inscrit depuis la v4.17.0 présente une passkey à chaque connexion (#3775).
Dans une app, une passkey est liée à un domaine, et le système n'en laisse l'usage qu'à une app
associée à ce domaine. Chaque système a sa limite, et là où elle s'applique, l'administrateur ne
peut pas entrer dans l'app :

- **iOS** : l'association se lit dans l'app, qui n'a que les domaines **inscrits à sa
  construction**. Une installation auto-hébergée n'y figure pas ;
- **Android** : aucun domaine ne s'inscrit dans l'app. Le système lit `assetlinks.json` sur
  l'installation (`get_login_creds`), quel que soit son domaine. La limite tient à la version :
  **avant Android 14**, l'app ne peut pas présenter une passkey sans une bibliothèque que la
  licence de l'app exclut (précisé le 26/12/2026, #4114).

Le navigateur du téléphone, lui, sait présenter la passkey de n'importe quel site. L'app ouvre
donc une page de l'installation dans le navigateur du système ; la personne y présente sa
passkey ; l'app reçoit de quoi ouvrir **sa** session. C'est le modèle d'OAuth pour les apps
natives ([RFC 8252](https://www.rfc-editor.org/rfc/rfc8252)), avec PKCE
([RFC 7636](https://www.rfc-editor.org/rfc/rfc7636)) : l'app tire un secret, le
`code_verifier`, n'en montre d'abord que le condensé, le `code_challenge`, et prouve à la fin
qu'elle détient le secret.

## 2. Le principe : on remet une preuve, pas une session

```
 App                      Navigateur du système               Installation
  │ tire verifier, state           │                                │
  │ ouvre /auth/connexion-app ────▶│                                │
  │   #defi=<challenge>&state=…    │   « Continuer avec ma passkey »│
  │                                │── POST /auth/app/defi ────────▶│ défi WebAuthn, lié au challenge
  │                                │◀───────────────────────────────│
  │                                │   passkey                      │
  │                                │── POST /auth/app/code ────────▶│ vérifie, rend un code (60 s)
  │◀── https://coprofirst.fr/app/retour#code=…&state=…&iss=… ───────│
  │ vérifie state et iss                                            │
  │── POST /auth/app/session {code, code_verifier} ────────────────▶│ ouvre la session, pose les cookies
```

Le navigateur n'a **jamais** de session : ni cookie posé, ni session existante réutilisée. Le
code ne vaut rien sans le `code_verifier`, que l'app n'envoie qu'à l'installation, à l'échange.

## 3. Les décisions

| # | Sujet | Décision | Raison |
|---|---|---|---|
| R1 | Ce qui donne un code | une **passkey présentée dans ce parcours**, par un geste. Une session déjà ouverte dans le navigateur n'en donne jamais | sinon toute app ouvrirait la page et obtiendrait un code sans que la personne agisse (RFC 8252 §8.6) |
| R2 | Mot de passe | la page n'en demande **aucun** ; il se saisit dans l'app, comme aujourd'hui | une app hostile qui afficherait la page dans son propre cadre le lirait ; une passkey n'y est pas utilisable |
| R3 | Adresse de retour | **`https://coprofirst.fr/app/retour`**, la même pour toutes les installations et les deux apps, constante du serveur | le système n'y livre que l'app déclarée par ce domaine (§4) |
| R4 | Paramètres | dans le **fragment** (`#`), à l'aller comme au retour | un fragment ne part ni au serveur, ni dans son journal, ni dans un `Referer` |
| R5 | PKCE | **S256 seul, obligatoire** ; pas de champ « méthode » ; un challenge fait 43 caractères base64url | sans choix, pas de rétrogradation vers `plain` |
| R6 | Liaison | le challenge s'enregistre **avec le défi WebAuthn**, et se relit de cette ligne | la signature de la passkey couvre la demande précise de l'app ; le challenge ne se substitue plus ensuite |
| R7 | Code | 256 bits, **60 secondes**, un seul usage, stocké par son **empreinte** | l'échange suit le retour, séparé de la passkey par un toucher au plus ; `auth/empreinte_jeton` est la porte des jetons |
| R8 | Deux installations | l'app exige `iss` = l'installation qu'elle a ouverte, et n'échange qu'avec elle | parade au mélange d'installations (§5, M6 ; [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207)) |
| R9 | Voie native | elle **reste** : sur iOS, pour les domaines inscrits ; sur Android, à partir d'Android 14, quel que soit le domaine. Ce parcours sert les autres cas | aucune régression, et un geste de moins là où elle marche |

**Écartés** :

- **un schéma propre** (`fr.coprofirst.app:/…`) : n'importe quelle app peut le déclarer. Une app
  hostile mènerait le parcours avec **son** `code_verifier` et recevrait le code. PKCE protège
  d'une interception, pas d'une usurpation ;
- **un retour vers le domaine de l'installation** : iOS exige un domaine inscrit à la
  construction, c'est le problème de départ ;
- **l'appairage par code affiché** (RFC 8628, celui de la TV) : l'attaquant lance la demande, la
  victime la confirme, et l'attaquant entre. Admis pour une TV en lecture, pas pour un
  administrateur ;
- **transmettre les cookies du navigateur**, ou un jeton de session dans l'adresse de retour : un
  lien capté serait une session.

## 4. Le retour vers l'app

### 4.1 Pourquoi un domaine de l'éditeur

Un lien `https` déclaré par l'app est la forme que la RFC 8252 (§7.2) préfère : le système
vérifie, dans un fichier servi par le domaine, que l'app lui appartient. Ce domaine doit être
connu à la construction ; il est donc celui de l'éditeur des apps, pas celui de l'installation.

Ce que `coprofirst.fr` devient, et ne devient pas :

- c'est lui, et non un sous-domaine neuf : il est déjà servi, et l'éditeur ne l'abandonnera pas
  avant ses apps ;
- il sert deux fichiers d'association et une page. Si la page se charge, il ne reçoit **ni code**
  (R4), **ni adresse d'installation** — à condition que la page de l'installation pose
  `no-referrer` : la politique du `Caddyfile` enverrait son origine. Il voit l'adresse IP du
  visiteur, comme tout site ;
- **il devient une partie de confiance**, avec son déploiement et Cloudflare devant lui. Lire
  passivement un code n'ouvre rien sans le `code_verifier` ; mais qui **modifierait** ce qu'il
  sert entrerait, de deux façons : en déclarant une app hostile dans les fichiers d'association
  (M3), ou en ajoutant à la page de repli un script qui lise le code d'une demande que
  l'attaquant a lancée lui-même et fait ouvrir par la victime sur un ordinateur (M5). D'où une
  politique de contenu propre à cette page (`default-src 'none'`), et les trois fichiers
  comparés **chaque jour**, sur le site servi, à ceux du dépôt ;
- iOS lit l'association quand l'app s'installe ; Android aussi, et le navigateur peut la relire
  pendant le parcours. **Une panne de `coprofirst.fr` peut donc empêcher cette connexion**, jamais
  la connexion par mot de passe ni une session ouverte ;
- le domaine est **figé** tant qu'une app en circulation le porte.

La page de repli s'affiche si l'app n'a pas pris le lien (ordinateur, app absente). Elle est
statique, **sans aucun script**, et dit : « Revenez dans l'app CoproFirst et recommencez la
connexion. »

### 4.2 iOS

`ASWebAuthenticationSession`, retour
[`.https(host:path:)`](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession/callback) :
**iOS 17.4 au moins**, et l'hôte doit être un domaine associé à l'app. L'app vise iOS 17.0 : voir
§9. `prefersEphemeralWebBrowserSession` est demandé : le parcours n'a besoin d'aucun cookie du
navigateur.

### 4.3 Android

[Auth Tab](https://developer.chrome.com/docs/android/custom-tabs/guide-auth-tab)
(`androidx.browser` 1.9 au moins, Chrome 137 au moins) : le navigateur vérifie que l'app et le
domaine ont le même éditeur, puis rend le résultat à l'app qui l'a ouvert. Un navigateur sans
Auth Tab ouvre un Custom Tab ; le retour passe alors par un **lien d'application vérifié**
(`autoVerify`).

**L'app n'offre le geste que si l'une des deux voies est sûre** : Auth Tab pris en charge, ou
lien vérifié pour elle (`DomainVerificationManager` depuis Android 12 ; avant, l'adresse de
retour se résout sur elle, par défaut). Sinon elle ne sait pas qui recevrait le code : elle
n'ouvre pas le parcours, et le dit.

**Risque résiduel, déclaré.** Sur Android 11 et avant, si notre app n'est pas installée ou pas
vérifiée, le système peut proposer une autre app qui déclare le même lien. Il faut alors une app
hostile installée, qui mène le parcours, une personne qui présente sa passkey sur la page de sa
résidence, puis qui choisit cette app. Le serveur ne peut pas le distinguer. Un schéma propre
exposerait au même vol **toutes** les versions d'Android.

### 4.4 Ce qui n'est pas établi

La documentation lue le 25/12/2026 ne répondait pas à ces questions. Le même jour, des essais au
simulateur (iOS 26.5 et 27.2) et à l'émulateur (Android 17, Chrome 145) ont répondu aux
principales, sans rouvrir la spec (détail : `coprofirst-ios#804`, `coprofirst-android#698`).

- **Établi** : le fragment revient entier, sur iOS et par les deux voies d'Android ; iOS se
  contente de `webcredentials` ; la passkey sert en session éphémère ; dans un Custom Tab, l'app
  ne s'ouvre qu'au **toucher** du bouton de la page.
- **La page n'interroge pas** `isUserVerifyingPlatformAuthenticatorAvailable()` : sur iOS, elle
  répondait non alors que la passkey marchait.
- **Encore INCONNU, jamais supposé** : iOS 17.4 à 18, Android avant 14 (le seul que ce parcours
  serve, R9 ; les essais ont porté sur Android 17), une passkey présentée jusqu'au
  bout dans Auth Tab, les navigateurs autres que Chrome. Arbitré le 25/12/2026 par la
  coordination : ces réponses viennent avec l'app elle-même, sur appareil, **avant la livraison
  du geste** et non avant le code. Là où l'une manque, l'app ne l'offre pas.

| Question | Si la réponse est non |
|---|---|
| iOS rend-il le **fragment** de l'adresse de retour ? Android aussi, par les deux voies ? | **la spec se rouvre** : en requête (`?`), l'hébergeur et Cloudflare verraient passer les codes, y compris ceux d'une demande lancée par un attaquant (M5) |
| Quel service d'association iOS exige-t-il, `webcredentials` ou `applinks` ? (des développeurs rapportent le premier) | déclarer celui qui marche |
| La passkey se présente-t-elle dans une session **éphémère** iOS ? | session ordinaire : la page n'utilise de toute façon aucun cookie (R1) |
| Auth Tab, et les navigateurs autres que Chrome, présentent-ils la passkey ? | le geste ne s'offre pas sur ces navigateurs |
| Le bouton « Revenir dans l'app » ouvre-t-il l'app depuis un Custom Tab, dans chaque navigateur ? | le geste ne s'offre que par Auth Tab |

Si le retour `https` lui-même échoue sur une plateforme, la spec **se rouvre** : on ne se replie
pas en silence sur un schéma propre.

## 5. Les menaces et leurs parades

| # | Menace | Parade | Reste |
|---|---|---|---|
| M1 | **Interception du retour** par une autre app | lien vérifié par le système (R3) ; sans `code_verifier`, le code ne s'échange pas (R5) | — |
| M2 | **Rejeu du code** | consommé à la première présentation, même avec un mauvais vérificateur ; une seconde ferme la session ouverte et s'écrit au journal (§6.2) | qui rejoue un code capté ferme une session toute neuve : une gêne, pas un accès |
| M3 | **App qui se fait passer pour la nôtre** | elle peut mener le parcours, pas recevoir le retour (R3) ; rien sans geste ni passkey (R1) ; la page nomme la résidence et l'app | Android 11 et avant, §4.3 |
| M4 | **Fixation** : faire entrer la victime dans le compte de l'attaquant | l'app refuse un retour sans demande en cours ou au `state` différent ; et le code de l'attaquant est lié à un autre challenge | — |
| M5 | **Lien ouvert sur un autre appareil** : l'attaquant envoie l'adresse de sa propre demande | le code revient sur l'appareil de la **victime**, où aucune demande n'attend, ou sur la page de repli, qui n'a pas de script. L'attaquant n'a rien à relever : aucune route ne dit si un code est né | un `coprofirst.fr` modifié livrerait ce code : §4.1 |
| M6 | **Mélange d'installations** : une installation hostile renvoie le navigateur vers la vraie page d'une autre, avec le challenge de l'app | `iss` diffère de l'installation ouverte : l'app refuse et n'envoie ni code ni vérificateur (R8) | — |
| M7 | **Page affichée dans le cadre d'une app** (WebView) | aucun mot de passe à y saisir (R2) ; la passkey y exige une association que l'app hostile n'a pas ; `frame-ancestors 'none'` contre un cadre web | — |
| M8 | **Fuite** par un journal, un `Referer`, l'historique | fragment (R4), effacé de l'adresse dès sa lecture ; ni code, ni challenge, ni `state` au journal ; code mort en 60 s | si l'app ne prend pas le lien, l'adresse de retour reste dans l'historique, avec un code mort |
| M9 | **Compte fermé, mot de passe changé ou passkey retirée** entre code et échange | `exiger_compte_ouvert` rejoué, empreinte du compte comparée à celle du code, codes emportés par `revoquer_sessions` (§6.2) | — |
| M10 | **Robot qui ouvre l'adresse** (`standards/03` §5 bis) | l'ouverture n'appelle aucune des trois routes ; le défi se tire au bouton (`POST`), et seul l'échange consomme le code | — |
| M11 | **Déni de service** sur les tables | un code n'existe qu'après une passkey valide ; les défis gardent leur limite et leur purge | — |
| M12 | **Règle de connexion oubliée** par ce second chemin | les règles s'appellent, ne se recopient pas (§6.3) | — |

## 6. Le serveur

### 6.1 Les routes

Toutes sont **neuves** ; aucune route existante ne change. Elles vivent dans
`routers/auth_app.py`, leurs règles dans `auth/remise_app.py`.

| Route | Appelée par | Corps | Réponse | Limite |
|---|---|---|---|---|
| `POST /auth/app/defi` | la page | `code_challenge` | les options WebAuthn, comme `/auth/passkeys/connexion/defi` | `LIMITE_DEFI_PASSKEY` |
| `POST /auth/app/code` | la page | `reponse` (celle de l'appareil) | `code`, `emetteur`, `retour` | `LIMITE_SECRET_EPROUVE` |
| `POST /auth/app/session` | l'app | `code`, `code_verifier` | `UserRead` et les cookies, comme `POST /auth/login` | `LIMITE_SECRET_EPROUVE` |

- `emetteur` est l'origine de la copropriété servie (`passkeys.domaine()`), `retour` la
  constante R3. **Aucune adresse ne vient d'une requête** : il n'y a pas de redirection à
  détourner.
- `POST /auth/app/code` n'admet que l'origine **du site** : les origines Android que rend
  `origines_admises` sont celles de la voie native.
- Un défi tiré pour ce parcours (`connexion_app`) ne vaut pas pour `/auth/passkeys/connexion`,
  ni l'inverse.
- **Un seul refus** à l'échange, pour un code inconnu, échu, servi ou mal prouvé : 401
  « Cette connexion a expiré. Recommencez depuis l'app. » Le journal, lui, distingue.
- Corps bornés par le schéma : `code_challenge` 43 caractères, `code_verifier` 43 à 128, dans les
  alphabets de la RFC 7636. Un corps mal formé rend 422 et ne consomme rien : il ne vient pas de
  l'app.
- Un compte fermé garde le **403** de la connexion et sa phrase, à la remise comme à l'échange : la
  passkey a déjà prouvé que c'est son titulaire.

### 6.2 Le code

Table neuve `code_connexion_app` : empreinte du code (unique), compte, challenge, empreinte du
compte (`jwt.empreinte_du_compte`), `session_id` tiré d'avance, `expire_le`, `servi_le`. La table
des défis reçoit une colonne nullable pour le challenge.

- **Consommation atomique** : `UPDATE … SET servi_le WHERE empreinte = … AND servi_le IS NULL`,
  dans la transaction qui ouvre la session. De deux échanges simultanés, le second attend, trouve
  le code servi, et c'est un rejeu.
- **Un refus consomme** : mauvais vérificateur ou compte fermé, la consommation se valide
  **avant** de lever — une exception annulerait sinon la transaction, et le code resservirait.
- **La ligne survit dix minutes**, au lieu d'être supprimée en étant servie comme l'est un défi :
  un second passage doit retrouver la session à fermer
  ([RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), code présenté deux fois), que
  `session_id`, tiré d'avance, désigne. Chaque tirage emporte les lignes de plus de dix minutes.
- L'empreinte du vérificateur se compare au challenge par `hmac.compare_digest`.
- Une ligne tombe avec son compte (`utils/suppression_compte`), et **avec ses sessions** :
  `revoquer_sessions` supprime aussi les codes en attente. Retirer une passkey ferme les sessions
  sans changer l'empreinte du compte : sans cela, un code tiré juste avant le retrait ouvrirait
  une session juste après.

### 6.3 Ce qui s'appelle, et ne se recopie pas

| Règle | Porte |
|---|---|
| vérifier la passkey | `auth/passkeys.eprouver`, à qui l'on passe l'usage du défi et les origines admises, et qui rend aussi le challenge lu sur la ligne du défi ; `compte_de_la_passkey` l'appelle pour la connexion du site |
| le condensé d'un vérificateur | `auth/pkce.condense`, celui de la connexion par Google et Apple |
| compte inactif, adresse non vérifiée | `session_ouverte.exiger_compte_ouvert`, à l'émission **et** à l'échange |
| poser les cookies | `session_ouverte.ouvrir_session(session_id=…)` |
| fermer la session d'un rejeu | `auth/jetons_rafraichissement`, par l'identifiant de session : `fermer_session_designee`, que la déconnexion appelle aussi |
| adresse sans passkeys (IP, secours) | `passkeys.domaine()`, 409 |

L'app reçoit le même `UserRead` : mot de passe temporaire, passkey à enregistrer et textes à
accepter gardent leurs portes actuelles.

### 6.4 Les modes

| Mode | Conduite |
|---|---|
| Démo | les trois routes sont **fermées** (`demo.GESTES_FERMES`) : aucun compte publié n'a de passkey |
| Suspension | elles restent ouvertes : on se connecte pour lire, comme `/auth/login`. Les deux routes de la passkey du site y sont depuis #4046 ; `test_suspension_connexion.py` refuse une route qui ouvre une session et n'y serait pas |
| Installation commune | code, défi et émetteur sont ceux de la copropriété servie (`contexte`) : un code de l'une est inconnu de l'autre |
| Bascule | les tables sont répliquées ; un parcours coupé par une bascule se recommence |

### 6.5 Le journal

Par `journaliser_securite`, avec l'identifiant du compte seul : échange refusé (avec son motif),
code rejoué. Ni le code remis ni la connexion réussie (25/12/2026) : la politique de
confidentialité annonce « les connexions refusées », et aucune autre connexion réussie ne s'y écrit.

## 7. La page et les apps

**La page** `/auth/connexion-app` n'est **pas** réclamée par les liens d'application des deux
apps, qui citent `/auth/connexion` exactement (vérifié le 25/12/2026) : elle reste donc dans le
navigateur. Elle :

1. pose `no-referrer` (§4.1), lit le fragment, l'efface de l'adresse, et refuse un challenge ou un `state` mal formé ;
2. affiche « Connexion à l'app CoproFirst », le nom de la résidence, et « Ne continuez que si
   vous venez de le demander dans l'app » ; elle ignore toute session du navigateur ;
3. au bouton « Continuer avec ma passkey » : tire le défi, présente la passkey, demande le code,
   puis revient à l'app. Par Auth Tab et sur iOS, elle y mène d'elle-même : le navigateur
   intercepte. Dans un Custom Tab (l'app le dit dans le fragment, `voie=lien`), elle **attend le
   toucher** sur « Revenir dans l'app » : un lien suivi sans geste se chargerait dans le
   navigateur, sur une page sans bouton. Passé 60 s, elle dit que la demande a expiré ;
4. dit chaque refus en clair, sans mener au retour. Le client du front répond à un 401 en
   renouvelant la session du navigateur : `/auth/app/code` rejoint donc
   `CHEMINS_SANS_RENOUVELLEMENT`. Français et anglais.

**L'app** :

1. éprouve l'installation comme avant un mot de passe (sa garde de l'hôte), puis lit
   `version_contrat` ;
2. tire `code_verifier` et `state` (32 octets aléatoires chacun), gardés **en mémoire**, avec
   l'origine de l'installation — sur Android, dans l'état d'instance que le système conserve : il
   peut arrêter l'app pendant que le navigateur est devant ; **une seule demande à la fois**, oubliée à la fermeture, au
   retour ou après cinq minutes ;
3. au retour : `state` égal, `iss` égal **à la lettre** à l'origine ouverte, sinon rien ne part ;
4. échange **une fois**, sans nouvel essai, **celui de la bibliothèque compris** (OkHttp renvoie
   seul certaines requêtes) : un second envoi se lirait comme un rejeu et fermerait la session
   neuve. Si la réponse se perd, la personne recommence ;
5. poursuit comme après `POST /auth/login` (session gardée, biométrie, portes).

## 8. Compatibilité

| App | Installation | Ce qui se passe |
|---|---|---|
| ancienne | à jour | rien ne change : aucune route modifiée, aucune ne devient obligatoire |
| neuve, sans voie native (R9) | ancienne | `version_contrat` trop basse : le geste ne s'offre pas, et l'app dit que l'installation doit être mise à jour. La porte se juge **avant** d'ouvrir la page, qui n'existerait pas |
| neuve, iOS | domaine inscrit | voie native, inchangée (R9) |
| neuve, iOS | à jour, autre domaine | ce parcours |
| neuve, Android 14 et plus | toute version qui déclare l'app | voie native, inchangée (R9) |
| neuve, Android 14 et plus | ne déclare pas l'app | voie native refusée par le système ; l'app relit `assetlinks.json` après l'échec et dit que la résidence n'autorise pas encore l'app |
| neuve, Android avant 14 | à jour | ce parcours |
| neuve | démo | non offert |
| neuve | ouverte par un **second nom** d'hôte | la passkey et `iss` valent pour l'adresse déclarée de la copropriété, pas pour ses autres noms. L'app compare l'hôte appelé à cette adresse **avant** d'ouvrir la page, et propose de passer à celle-ci ; d'où l'app la lit se règle au lot C, au contrat |
| neuve | adresse IP, secours | un 409 dit sa phrase sur la page ; l'app n'attend rien |

**Les liens actuels ne doivent pas en souffrir.** Avant Android 12, le système ne confie les liens à
une app que si **tous** les hôtes qu'elle déclare se vérifient : `coprofirst.fr` déclaré sans son
fichier couperait ceux de `5hostachy.fr` et de `demo.coprofirst.fr`. iOS lit aussi l'association à
l'installation de l'app. Les fichiers du lot A sont donc **servis et constatés avant toute build**
qui déclare ce domaine.

Le contrat gagne une version **mineure**. Seule `POST /auth/app/session` entre au client des apps.

## 9. Les iPhone restés en iOS 17.0 à 17.3

**Décidé le 25/12/2026** par la coordination, sur délégation de Philippe : l'app les accepte
toujours, **sans ce geste**, avec la phrase « Mettez à jour iOS pour vous connecter avec une
passkey. » Rien ne cesse de marcher, et tous ces iPhone peuvent passer à 17.4. Écarté : porter le
minimum de l'app à 17.4, qui les priverait de ses mises à jour.

## 10. Les lots

B pouvait rouvrir la spec : il devait passer avant tout code du produit. Ses essais au simulateur
et à l'émulateur ont répondu (§4.4) : C s'écrit, et le reste de B se joue avec D et E, avant leur
livraison. Chaque lot écrit d'abord les tests ci-dessous, et les voit **échouer**.

**A — Site de l'éditeur** (`coprofirst-site#315`). Les deux fichiers d'association, la page
`/app/retour`. Tests, joués à chaque PR et chaque jour sur le site **servi** : fichiers en
`application/json`, sans redirection, déclarant notre app et **elle seule** ; sur
Android, les clés de Google Play et **jamais la clé de débogage**, que les fichiers des
installations portent pour ouvrir les liens dans les essais — une app signée d'elle recevrait
les codes ; page servie à l'identique du dépôt, `default-src 'none'`, sans `<script>`.

**B — Épreuve sur appareils** (TestFlight interne et piste interne de Google Play, le lot A
servi : une build du poste n'a pas la bonne clé). Une page d'essai
d'un poste de développement, jamais livrée, mène au retour avec un faux code ; la passkey
s'éprouve sur la page de connexion d'une installation réelle. Répond au tableau du §4.4 sur
iOS 17.4 et la dernière version, Android 11 et 13, Chrome et un autre navigateur.
Résultats datés dans ce document.

**C — API et page** (`coprofirst`). Tests d'API, avec l'appareil logiciel d'`aides_passkeys` :

- le parcours entier ouvre une session ; `/auth/me` la reconnaît ;
- vérificateur faux → 401, et le **bon** ensuite → 401 aussi (consommé) ;
- code présenté deux fois → 401, session de la première fermée, ligne au journal ;
- deux échanges simultanés → un seul 200, et aucune session ne survit ;
- code à 61 s → 401 ; code d'une autre copropriété → 401 ;
- mot de passe changé, compte désactivé, passkey retirée ou lien de secours servi entre code et
  échange → refus ;
- une session valide sans passkey présentée n'obtient **aucun** code ;
- défi `connexion` présenté ici, défi `connexion_app` présenté là-bas → refus ;
- réponse portant une origine Android native → refus ;
- challenge absent, de 42 caractères ou hors alphabet → 422 ;
- ni la base ni le journal ne contiennent le code ou le vérificateur en clair ;
- `POST /auth/app/code` ne pose aucun cookie.

Tests de navigateur : ouvrir la page n'appelle aucune des trois routes ; le fragment quitte
l'adresse ; une session ouverte ne change rien ; le retour porte `code`, `state` et `iss`, sans
`Referer` ; un refus 401, avec ou sans session ouverte, n'appelle pas
`/auth/refresh` et ne mène nulle part ; dans un Custom Tab, rien ne part avant le toucher. À déclarer dans les garde-fous existants : `_PUBLICS_ASSUMES`,
`test_limites_debit_auth`, `GESTES_SENSIBLES`, `GESTES_FERMES`, la table de la suspension,
`test_jetons_empreinte`, le catalogue des messages, le contrat. Le manuel attend D et E : il ne
décrit pas un geste qu'aucune app n'offre.

**D — iOS** (`coprofirst-ios#804`) et **E — Android** (`coprofirst-android#698`). Tests communs, sur un
faux navigateur :

- `state` différent, `iss` différent (d'une barre finale, même), retour sans demande en cours →
  **aucune requête n'est émise** ;
- contrat trop ancien → geste absent ;
- connexion coupée après l'envoi → un seul envoi reçu par le serveur, la demande est oubliée ;
- fermeture par la personne → rien ne se dit ;
- le vérificateur n'est ni journalisé, ni écrit dans un fichier ou un réglage de l'app ;
- Android : app arrêtée par le système pendant le parcours → la connexion aboutit au retour ;
- Android : le retour a son **propre** filtre d'intention (dans un même filtre, hôtes et chemins se
  croisent), et les liens d'aujourd'hui s'ouvrent toujours, Android 11 compris ;
- Android : ni Auth Tab ni lien vérifié → geste absent ; `androidx.browser` passe le contrôle des
  licences de l'app.

**Fait quand** : un administrateur entre dans l'app avec la passkey créée sur le site, constaté
sur appareil — pour D, sur une installation **hors** des domaines inscrits ; pour E, sur un
appareil **d'avant Android 14**.
