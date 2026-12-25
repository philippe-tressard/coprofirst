---
name: security-audit
description: "Audit de sécurité OWASP Top 10 de 5Hostachy (FastAPI + SvelteKit + PostgreSQL), et les portes uniques de la sécurité (§11). À charger avant de toucher à l'auth, aux droits, aux secrets, au téléversement, aux fichiers servis ou à une exposition publique — et au journal de sécurité, aux jetons, à un conteneur ; avant une version, ou pour un audit."
argument-hint: "Facultatif : la portée de l'audit (ex. « auth seulement », « téléversement », « complet »)"
---

# Security Audit — 5Hostachy (OWASP Top 10)

Audit de sécurité complet du projet. Exécuter chaque vérification dans l'ordre, reporter les findings, et proposer des fixes.

## Stack technique

- **Backend** : FastAPI + SQLModel + PostgreSQL
- **Frontend** : SvelteKit (SSR + CSR)
- **Auth** : JWT en cookie HTTP-only (bcrypt)
- **Déploiement** : Docker sur Raspberry Pi 5, Caddy reverse proxy

## Procédure d'audit

### 1. SQL Injection (A03:2021)

**Rechercher** les requêtes SQL brutes avec interpolation :
```bash
git grep -nE "text\(f[\"']|\.format\(|%\s" -- 'api/app/*.py' | grep -E "SELECT|INSERT|UPDATE|DELETE"
```

**Règle** : SQLAlchemy ORM = safe. `text()` avec f-string/format = CRITIQUE.
**Fix** : `text("... :val").bindparams(val=...)` — toujours des paramètres liés.

### 2. XSS — Cross-Site Scripting (A07:2021)

**Rechercher** les usages de `{@html}` dans Svelte :
```bash
git grep -n "@html" -- 'front/src/*.svelte'
```

**Règle** : Tout `{@html}` DOIT passer par une fonction de `#lib/sanitize.ts` — elles sont **trois** (`safeHtml`, `safeRichContent`, `safeDescription`), toutes adossées à DOMPurify. Vérifié en CI par `npm run lint:html` (`ux-patterns`, « Les quatre règles du front », règle 1), qui exige que le nom vienne de l'**import** : une fonction locale homonyme ne prouve rien (#429).
**Exceptions** : déclarées dans `front/scripts/check-html.mjs` (`EXCEPTIONS`), avec leur raison — et le contrôle **échoue** si l'une cesse de servir. Ne pas les recopier ici : cette ligne n'en nommait qu'une sur deux, et un audit qui la suivait signalait la seconde comme un écart qui n'en était pas un (#1051).
**Fix** : `import { safeDescription } from '#lib/sanitize.ts'` → `{@html safeDescription(contenu)}` — et jamais un helper local, fût-il correct : c'est ainsi que trois copies de `safeDescription` ont coexisté.
**Aperçu fidèle** : un HTML complet montré tel qu'il partira (aperçu d'un courriel, d'une affiche) ne passe pas par `{@html}` mais par un `<iframe srcdoc>` au bac à sable **VIDE** (`sandbox=""`) — sans `allow-scripts` ni `allow-same-origin` : le cadre n'exécute rien et ne lit rien de l'application, ce qui rend tenable de ne pas l'assainir (l'aperçu doit rester fidèle). 🔒 `npm run lint:ilots-clairs` refuse un cadre sans `sandbox` vide — absent, ouvert par un jeton ou calculé (#2945).

Configuration DOMPurify — **lire `front/src/lib/sanitize.ts`**, jamais cette page (la liste
recopiée ici avait perdu `details` et `summary`, #992).

### 3. Téléversement : une seule porte (A01:2021)

🔴 **Le geste ne se réécrit pas, il s'appelle.** Un fichier reçu s'écrit sur
disque par `utils/fichiers.enregistrer_fichier_recu`, et nulle part ailleurs.
Les règles vivent dans `FAMILLES` du même module — liste blanche de types,
plafond de taille, extensions autorisées —, une entrée par famille (lire
`FAMILLES`, jamais une liste recopiée ici).

**Un routeur nomme une famille**, il ne redéfinit pas ce qu'il accepte.

#### Ce que l'audit du 19/09/2026 a trouvé (#1026)

Le téléversement avait **trois écritures** aux règles différentes (documents privés sans type
ni plafond, une signature recopiée), et **trois imports de tableur sans aucun contrôle** : hors
de la portée du test de signature, qui ne voyait que les points qui ÉCRIVENT sur le disque. Le
détail est dans l'en-tête de `test_televersement_source_unique.py`.

⚠️ **Une duplication de règle de sécurité ne produit aucun signal** : un fichier
accepté à tort est stocké, servi, et personne ne s'en plaint. C'est pourquoi
cette question se mesure par des contrôles, et non en relisant les routeurs.

#### Les contrôles, et ce que chacun tient

| Contrôle | Ce qu'il refuse |
|---|---|
| `test_televersement_source_unique.py` | une écriture de fichier reçu hors du module ; une liste MIME ou un plafond redéclaré dans un routeur ; une famille qui oublie l'une des trois règles |
| `test_signature_fichiers.py` | un point de réception — toute route déclarée dont un paramètre est un `UploadFile`, relevée sur les routes, jamais une liste — qui n'APPELLE pas la règle, directement ou par une aide résolue par ses imports (`aides_sources.atteint`) ; un nom en commentaire ou un import non appelé ne suffit pas (#2912) |
| `test_pieces_jointes.py` | une divergence entre ce que le front propose et ce que le serveur accepte |

Le PDF d'affiche de hall est la **seule** écriture déclarée hors du module :
l'application le **produit**, il n'est pas reçu, donc il n'a ni type à vérifier
ni signature à confronter. La distinction est écrite dans le contrôle.

#### Le nom stocké

`nom_stocke` : préfixe UUID, radical assaini, et **extension dérivée du type**,
jamais du nom fourni. `/uploads/*` est servi en statique et Caddy pose le
`Content-Type` d'après l'extension sur disque : un `.html` téléversé sous un
type MIME autorisé s'exécuterait sur notre origine.

#### La racine du volume

`Settings.uploads_dir`, lue par le seul contexte de copropriété ; un fichier ne
se situe que par `utils/stockage`, qui borne toute clé sous la racine (#1748).
Elle était écrite six fois, puis traduite en `"/app" + url` à trois endroits. Un fichier posé hors du volume n'est ni répliqué vers le
standby par `bascule.sh`, ni sauvegardé par `backup.py` — il est perdu à la
première bascule, sans aucun signal.

### 3 bis. Contrôle d'accès : chercher la règle à son CONTENU (A01:2021)

Une règle d'accès vit dans `auth/deps.py` (dépendances et prédicats),
`auth/appartenance.py` (« est-ce le vôtre ? ») ou `utils/visibility/` (« qui
voit quoi ») — la règle d'emplacement est dans `api-scaffold` §0.2.

🔴 **Ce que l'audit doit chercher, c'est la règle recopiée qui ne LÈVE pas.**
Une visibilité rend `False`, une liste fait `continue` : ni l'une ni l'autre ne
porte de `HTTPException` ni un nom en `*_visible`. L'audit du 02/10/2026 en a
trouvé trois (#1551), identiques à leur source ce jour-là, donc invisibles à
l'usage — la divergence n'arrive que le jour où la source apprend quelque chose.

| Contenu qui trahit une copie | Source | Contrôle |
|---|---|---|
| `….roles_autorises` lu | `visibility.profil_admet` | `test_profil_acces_source_unique.py` |
| un élément de `….user_lots` jugé sur `actif` | `deps.est_rattache_au_lot` | `test_appartenance_lot_source_unique.py` |
| un champ comparé à l'identité du compte courant (quel que soit son nom, `in` compris, #2940) par `auth/appartenance.py`, recomparé ailleurs | le prédicat du module (`peut_defaire_le_versement`…) | `test_appartenance_source_unique.py` |

**Le geste d'audit** : pour une règle neuve, se demander *quelle donnée elle
lit* (un champ de profil, `actif`, un champ de propriété), puis chercher cette
lecture sur l'AST hors de la source. Un écran qui **liste** ce qu'un geste
**autorise** doit appeler le même prédicat : sinon il propose un bouton qui
rend 403, ou tait un geste permis.

### 4. Authentication & Session (A07:2021)

#### Cookies JWT
```bash
git grep -nE "secure=|samesite=|httponly=" -- 'api/app/*.py'
```

**Vérifier `auth/session_ouverte.COOKIE_OPTS`** — la seule pose des cookies de session ; `routers/auth.py` n'en pose aucun (#2933) :
- `secure=settings.cookie_secure` (True en prod, False en dev via `.env`)
- `samesite="strict"`
- `httponly=True`

#### SECRET_KEY
```bash
git grep -nE 'secret_key.*=.*"' -- 'api/app/*.py'
```

**Vérifier dans `config.py`** :
- `field_validator` rejetant les valeurs connues insécurisées
- Longueur minimale 32 caractères

#### Password hashing
```bash
git grep -nE "bcrypt|passlib|sha256|md5|hashlib|plaintext" -- 'api/app/*.py'
```
**Attendu** : bcrypt uniquement (via `passlib` ou `bcrypt` direct).

#### Poser un mot de passe = fermer les sessions qu'il ouvrait

🔴 Les deux routes qui posent un mot de passe ont **divergé** jusqu'au 19/09/2026 : une seule
révoquait les sessions actives (#1027).

**Le geste s'écrit une fois** : `app/utils/mots_de_passe.poser_mot_de_passe()` —
hachage, révocation des autres sessions, et la session appelante conservée quand
elle se présente. `api/tests/test_reinitialisation_mot_de_passe.py` refuse qu'une
route hache un mot de passe elle-même.

Les jetons d'accès tombent aussi : ils portent l'**empreinte du compte**
(`auth/jwt.empreinte_du_compte` — le condensé du mot de passe et
`generation_sessions`), que `_get_current_user` compare à chaque requête (#1063).
Un mot de passe neuf la change ; un rejeu détecté aussi (§7). 🔒 `test_jeton_revocable.py`.

### 5. CORS (A05:2021)

```bash
git grep -nE "CORSMiddleware|allow_origins|allow_methods|allow_credentials" -- 'api/app/*.py'
```

**Vérifier dans `app/intergiciels.py`** (`CORSMiddleware`, #2933) :
- `allow_origins` : liste explicite (JAMAIS `["*"]` avec `credentials=True`)
- `allow_methods` : liste explicite (`["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"]`)
- `allow_credentials=True` seulement si origins explicites

### 6. Rate Limiting (A04:2021)

```bash
git grep -nE "slowapi|RateLimiter|throttle|limiter" -- 'api/app/*.py'
```

**Les limites vivent dans `api/app/utils/limiter.py`**, une constante par
**intention** — lire le module, jamais une liste recopiée ici. Chaque constante dit pourquoi
elle vaut ce qu'elle vaut — et c'est là qu'on lit la valeur, pas ici.

🔴 Ce tableau les recopiait, et il a été **faux** : une liste recopiée ne dit rien des routes
qu'elle omet (#1027).

🔒 **Le contrôle qui remplace ce tableau** : `api/tests/test_limites_debit_auth.py`
relève les routes par ce qu'elles ATTEIGNENT (`aides_sources.routes_qui_atteignent`) :
`verify_password` → `LIMITE_SECRET_EPROUVE`, `exiger_cle_maintenance` → `LIMITE_CLE_PARTAGEE`,
plus toute route d'un module `auth*.py` (audit du 23/11/2026 : la portée était un nom de
fichier). Une route qui n'éprouve le secret que dans un cas compte la TENTATIVE
(`utils/limiter.compter_tentative_secret`), jamais l'enregistrement (🔒 `test_tentative_secret.py`).
Il exige que sa
valeur vienne d'une constante de `utils.limiter`, que le décorateur soit **sous**
celui de la route (au-dessus, il n'a aucun effet, en silence) et que la fonction
reçoive une `request` (sans elle, slowapi lève au premier visiteur, pas au
démarrage).

🔒 **Les limites valent PAR VISITEUR** depuis le 25/09/2026 (#1300) : Caddy lit
`Cf-Connecting-Ip` d'un proxy de confiance (le réseau Docker, pas le LAN) et
uvicorn prend ce qu'il transmet. `api/tests/test_adresse_client.py` tient la
chaîne. Et PAR ROUTE, toutes adresses réunies : 🔒 `test_limite_par_route.py`.

🔒 **Un appel qui se FACTURE** (fournisseur d'IA, `utils.llm.demander`) porte
`LIMITE_APPEL_FACTURE` : `api/tests/test_limite_appel_facture.py` relève dans le
code les routes qui l'atteignent. Aucune ne l'avait avant le 25/09/2026 (#1299).

**Ce qu'il reste à faire à la main** : juger si le plafond d'une route est *bien
réglé*. Le contrôle vérifie qu'il existe et qu'il est nommé, jamais qu'il est
prudent.

### 7. Refresh Token Rotation (A07:2021)

**Vérifier** que `/auth/refresh` :
1. Invalide l'ancien refresh token (`revoked=True`)
2. Crée un nouveau refresh token
3. Retourne le nouveau token en cookie
4. **Ferme toutes les sessions du compte** quand un jeton déjà **échangé** revient
   après le délai de grâce : c'est le seul signal d'un vol de session (27/09/2026).
   Les **jetons d'accès** du compte tombent au geste suivant : le rejeu incrémente
   `generation_sessions`, qui entre dans leur empreinte (`fermer_apres_rejeu`,
   #2481 — 🔒 `test_client_hors_navigateur.py`).
   Un jeton fermé par une déconnexion ou un mot de passe posé ne déclenche rien.
   La règle, la purge qui garde les jetons échangés et le délai vivent dans
   `app/auth/jetons_rafraichissement.py` — 🔒 `test_jeton_rejoue.py` éprouve les
   trois révocations et refuse une purge, un échange ou une révocation (`.revoked`)
   écrits ailleurs.

5. **Le jeton en base est une EMPREINTE** (`auth/empreinte_jeton`, #1389) : le
   cookie porte le brut, `refresh_token.token` son HMAC. Vaut aussi pour les
   jetons de mot de passe oublié et de vérification d'adresse. 🔒
   `test_jetons_empreinte.py` refuse une écriture ou une recherche en clair.

6. **La déconnexion ferme la session présentée, jetons d'accès compris** (arbitré le
   23/11/2026) — et rien d'autre : ni les autres sessions du compte, ni ses montres,
   ni ses appareils push. Une session est `refresh_token.session_id`, tirée à la
   connexion et recopiée par chaque rotation ; le jeton d'accès la porte (`sid`) et
   `_get_current_user` le refuse dès qu'elle n'a plus de jeton valable
   (`fermer_session`, `session_encore_ouverte`). Un jeton d'accès sans `sid` (émis
   avant) expire seul. Journal : `session_fermee`. 🔒 `test_deconnexion_session.py`.

Une **clé partagée** (`MAINTENANCE_KEY`) se compare par `hmac.compare_digest`, en
octets — jamais `==` : 🔒 `test_cle_maintenance.py` refuse un réglage secret
comparé par égalité.

### 8. Secrets & Configuration (A02:2021)

```bash
git grep -nE 'secret_key.*=.*"|password.*=.*"|api_key.*=.*"' -- 'api/app/*.py'   # secrets écrits en dur
grep -n '\.env' .gitignore && cat .env.example                                     # .env ignoré, exemple sans valeur
```

#### Un secret s'écrit une fois, et jamais dans une URL (#1596, #1598)

- **La clé du bridge WhatsApp** : `.env` seulement (`WHATSAPP_API_KEY`), lue par
  le bridge et par `utils/whatsapp.entetes_bridge` — `ConfigSite` la refuse
  (`utils/reglages.REFUSEES`, #2055). Le bridge refuse au démarrage une clé vide, d'exemple ou
  trop courte, et ignore `?apikey=`. 🔒 `api/tests/test_cle_bridge_whatsapp.py`,
  `whatsapp-bridge/tests/contrat-http.test.js`.
- **Le SSH entre les nœuds** authentifie aussi le SERVEUR : clé d'hôte épinglée
  dans `/root/.ssh/known_hosts_bascule`, commande écrite dans
  `scripts/lib/lib-ssh-noeuds.sh` seulement. 🔒 `scripts/poste/scripts-ci-ssh-noeuds.sh`
  (job `test-scripts`) refuse la confiance d'office (`StrictHostKeyChecking` à `no`) et toute copie.

#### Aucune personne réelle dans le dépôt — il est PUBLIC (#1493)

Un test, un e2e, un commentaire qui cite le cas signalé : le nom vient de l'écran,
du fichier d'import ou du courriel — c'est une donnée personnelle publiée, et
l'historique git la garde (`standards/14`). Trente-trois fichiers en portaient le
01/10/2026 : syndic, résidents, l'auteur.

- Un nom inventé **de même forme** (casse, trait d'union, accent, particule —
  c'est souvent ce que le test éprouve), jamais le vrai, même pour « reproduire
  exactement ».
- 🔒 `api/tests/test_identites_fictives.py` tient une **liste blanche** de noms
  inventés : un nom de personne hors de la liste fait échouer la CI. Une liste
  noire republierait les vrais noms, compilés. Ses limites — formes repérées et
  ce qu'il ne voit pas — sont écrites dans son en-tête.
- Sa portée : **tout fichier texte suivi par git** (`git ls-files`), moins les
  exclusions nommées de `NON_LUS` — attribution légale, `package-lock.json`,
  binaires (#2961). Elle était une liste de dossiers, et un dossier neuf
  échappait au contrôle jusqu'à ce qu'on pense à l'ajouter (#1544, #2961) : un
  dossier de premier niveau ni lu ni exclu nommément fait désormais échouer.
- Un nom se cherche et se remplace **sans tenir compte de la casse** (v2.89.2 en avait laissé trois).
- Ce qu'aucun contrôle ne lit est public aussi : **message de commit, titre et
  corps d'un ticket ou d'une PR**. Y décrire le cas sans le nom (« un
  copropriétaire homonyme d'une banque »).
- L'attribution légale (licences, SPDX, mentions légales) nomme l'auteur : c'est
  la seule exception, et elle est hors de la portée du contrôle.
- L'historique git est accepté tel quel, non réécrit (arbitré le 01/10/2026).

#### Exception assumée : l'identifiant SSH d'exploitation et les IP du LAN (#1581)

Arbitré par Philippe le **06/10/2026** (option « garder »), après l'audit du
02/10/2026 : l'identifiant SSH des nœuds et leurs adresses `192.168.1.x`
figurent dans les scripts, crontabs, sudoers et documents d'exploitation d'un dépôt
PUBLIC. Ce n'est **pas** un oubli, c'est une décision :

- une adresse du LAN (RFC 1918) n'est pas routable depuis Internet, et l'accès SSH
  se fait par clé ed25519 — pas de mot de passe à deviner ;
- les sortir du dépôt toucherait crontabs, sudoers et une quarantaine de scripts
  (un lot d'infrastructure entier, avec le risque d'un nœud qui ne se reconnaît
  plus), pour un gain de sécurité que la clé et le non-routage rendent faible.

⚠️ **Ce que la décision suppose, et que le poste ne peut pas vérifier** : le port
22 des nœuds n'est ouvert nulle part sur la box. Si un jour il l'est (redirection,
accès distant), l'exception **se rouvre** et ces identifiants se sortent du dépôt.

🔒 `api/tests/test_hygiene_depot.py` l'enferme : l'identifiant et les IP restent
dans `scripts/`, `infra/`, `docs/`, `.claude/` et deux fichiers de la racine —
**jamais** dans `api/app`, `front/src`, le bridge ni un test — et le nombre de
fichiers qui les portent est **fixé** : il échoue dans les deux sens (un fichier de
plus, ou un retiré sans baisser la valeur). Un nouvel identifiant d'infrastructure
s'écrit dans les scripts d'exploitation, pas dans l'application.

### 9. Dépendances vulnérables (A06:2021)

Les deux portes que la CI joue, chacune avec ses exceptions déclarées (`audit-exceptions.json`, qui
échouent si l'une cesse de servir) : `cd api && python scripts/check_audit_python.py` et
`cd front && npm run lint:audit` (#2933 — `pip audit` n'existe pas, et un audit nu ignore les exceptions).

### 10. Headers de sécurité (A05:2021)

**Vérifier dans `Caddyfile`** :
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Strict-Transport-Security` (HSTS)
- `Content-Security-Policy`

### 11. Les portes uniques de sécurité — le détail (`api-scaffold` §0.3 en garde la liste courte)

Venu de `CLAUDE.md` (#2709). Une règle de sécurité s'appelle par sa porte ; le test nommé
refuse la copie.

- **Réglages** (#2055) : `PUT /config` n'écrit qu'une clé DÉCLARÉE dans `utils/reglages`
  (par onglet, familles lues sur leurs registres). Une clé inconnue, réservée au serveur
  (`llm_<usage>_reference`) ou dotée d'une route dédiée est refusée, et la requête n'écrit
  rien. Une clé n'appartient qu'à UN onglet, un bouton n'enregistre que son onglet (#2057,
  `configSite.ECRIVAINS`). Le nom de la résidence n'a qu'une source, `site_nom` (#2056).
  🔒 `test_reglages_liste_blanche.py` (lit aussi les charges du front). **Qui règle quoi** :
  `docs/carte-reglages.md`, GÉNÉRÉE par `python scripts/ci/carte_reglages.py --ecrire` depuis
  `utils/reglages_carte` — jamais éditée ; 🔒 `test_carte_reglages.py` échoue si le document
  diffère, si l'accès déclaré n'est pas la dépendance que la route prend (#2061), ou si une
  variable de `Settings` n'a pas de thème. **Un réglage écrivable est LU** : 🔒
  `test_reglages_lus.py` (#2059).
- **Jetons** (#1389) : rafraîchissement, mot de passe oublié, vérification d'adresse se
  stockent par leur empreinte, `auth/empreinte_jeton.empreinte` (HMAC avec `SECRET_KEY`), à
  l'écriture ET à la recherche ; le brut ne vit que dans le cookie ou le lien. Changer
  `SECRET_KEY` ferme toutes les sessions et invalide les liens — voulu.
  🔒 `test_jetons_empreinte.py`.
- **Le compte d'une adresse** (#1550) : `auth/adresse_compte` — `compte_par_adresse`
  (insensible à la casse et aux espaces) et `normaliser_adresse`, la forme sous laquelle une
  adresse s'écrit ET se cherche. 🔒 `test_adresse_compte_source_unique.py`.
- **Changer l'adresse d'un compte est une DEMANDE** (#1549) :
  `utils/verification_adresse.demander_changement_adresse`, pour le profil comme pour
  l'administrateur — mot de passe de qui agit, lien à la nouvelle adresse (jeton de
  l'inscription, avec `nouvelle_adresse`), avis à l'ancienne, qui reste celle du compte
  jusqu'au clic, journal. 🔒 `test_changement_adresse.py` (refuse aussi `x.email = …` hors de
  la confirmation du lien).
- **Journal de sécurité** (#1040, #1548, #2941) : tout geste de `GESTES_SENSIBLES` (la table,
  avec la raison de chacun, `api/tests/aides_gestes_sensibles.py`) appelle
  `utils/journal_securite.journaliser_securite`, jamais un `logger` local ; l'export complet de
  la copropriété laisse sa ligne. **Jamais de donnée personnelle dans une ligne de journal** — un
  identifiant, jamais une adresse, un mot de passe ou un jeton, même tronqué (#777). Niveau
  `WARNING`, jamais `ERROR` : le point 6 du pré-check compte les `ERROR`/`CRITICAL`
  (`MOTIF_ERREURS_API`). 🔒 `test_journal_securite.py` (la table se vérifie contre ce que le CODE
  émet : toute fonction de `app/` qui appelle `journaliser_securite` y est déclarée, et l'inverse ;
  le relevé des écritures sur un compte lit tout `app/`, portes d'écriture et écritures sans ligne
  déclarées ; refuse un code absent de `_NIVEAUX`, et la donnée personnelle chez les appelants).
  **Exception déclarée** (#2973, arbitrée par Philippe le 23/11/2026) : au premier démarrage, le
  seed écrit dans le journal du CONTENEUR les mots de passe temporaires des deux comptes initiaux
  — la seule voie de la première connexion ; leur changement forcé : #3019.
- **Portes de lecture et de refus** — le cookie d'accès ne se lit qu'à `auth/deps.py`
  (🔒 `test_lecture_jeton_acces_source_unique.py`) ; « un externe ne contribue pas » s'écrit
  `deps.exiger_non_externe` (🔒 `test_refus_externe_source_unique.py`) ; « quels bâtiments sont
  les siens », `utils/mes_batiments.batiments_de_l_utilisateur` (🔒 `test_regle_acces_source_unique.py`) ;
  le profil d'accès d'un document, `visibility.profil_admet` (🔒 `test_profil_acces_source_unique.py`).
- **HTML d'un utilisateur côté serveur** (#2150) : `utils/html_sur` (`nh3`, liste blanche de
  `#lib/sanitize.ts`). Le corps d'un courriel s'échappe ; un champ riche y entre par
  `html_riche(…)` ou `| safe`, redéfini pour assainir. 🔒 `test_html_sur.py` (charge hostile
  dans chaque variable de chaque modèle ; `Markup(x)` refusé hors de la porte).
- **Courriel reçu lu par le modèle** (#2369) : `utils/ia_courriel.lire_un_courriel` cadre le
  texte et ajoute une consigne de non-obéissance que l'administration ne retire pas ; sa sortie
  se juge par `sortie_conforme` (aucun mot absent du courriel, aucune marque du cadre, pas plus
  long), sinon le texte nettoyé sans IA entre. Elle ne rend que du texte : ni envoi, ni
  diffusion, ni statut. Un usage neuf s'ajoute à `USAGES_QUI_LISENT_UN_COURRIEL`, un cas piégé à
  `ia_courriel_corpus.CORPUS`. 🔒 `test_ia_courriel.py`. Le **canari** (`utils/canari_ia`, 05:40)
  passe un cas du corpus par la porte de la relève (`reponse_courriel.lire_et_juger`) ; le
  contrôle de 06:00 dit modèle qui obéit, porte percée, ou INCONNU. 🔒 `test_canari_ia.py`.
- **Les jetons d'APPAREIL** (#2771, #3182) : UN mécanisme, trois portées — « avertissement » (le téléphone enregistré, `GET /appareils/avertissement` seul, #4053 : la ligne part avec son appareil, en base), « montre » (le compte, `GET /notifications`
  seul, émis par le téléphone connecté, `POST /montres`) et « tv » (le compte, ses LECTURES par `deps.lecteur_du_compte`,
  moins sa retenue — ni vote ni texte d'une personne, ni les notes d'un contrat ; la liste fait foi dans `Portee.retenues` par `deps.projeter_pour_l_appareil`, #3390 #3417
  —, appairée par RFC 8628 et confirmée depuis le profil, `POST /televisions`) ; montre et TV écrivent leur mesure
  d'audience, rattachée au compte (`deps.utilisateur_ou_anonyme`, #3195). La table des routes ouvertes vit dans
  `auth/jetons_appareil.PORTEES` ; `deps._appareil_autorise` est la seule porte qui lit `Authorization: Bearer` (schéma
  `JetonAppareil` du contrat) et la relit sur le chemin DEMANDÉ, défaut fermé (route ou portée inconnue → 403). Empreinte,
  échéance (fixe pour la montre, glissante pour la TV, seule dont la lecture se note), rotation et purge y sont communes. Une montre tombe
  avec l'empreinte du compte, `revoquer_sessions` et le compte ; une TV, par son retrait, `revoquer_sessions` et le
  compte, jamais à la déconnexion (`auth/jetons_tv`). L'écran de hall (#2770, portée « écran ») est COUPÉ (#3183) : lignes
  archivées, routes au contrat tant que la 1.2 circule, 401 par `deps.ecran_de_hall_coupe`. Ouvrir une route à un appareil
  = une ligne de la table. 🔒 `test_jetons_appareil.py` (toutes les routes × chaque portée, câblage, porte relue),
  `test_televisions.py` (reçu = téléphone moins la retenue, `CHAMPS_D_UNE_PERSONNE`), `test_retenues_appareil.py`,
  `test_television_sondage.py`, `test_jetons_montre.py`, `test_jeton_avertissement.py`, `test_ecrans.py`.
- **L'app qui se connecte par le navigateur** (#3905) : `auth/remise_app`, trois routes sous `/auth/app`. Le navigateur
  reçoit un CODE (60 s, un usage, stocké par son empreinte), jamais une session ; il ne s'échange qu'avec le secret dont le
  défi portait le condensé (`auth/pkce`). Un refus consomme ; un code présenté deux fois ferme la session qu'il a ouverte ;
  `revoquer_sessions` emporte ceux en attente. Vérifier une passkey : `passkeys.eprouver` seule. L'adresse de retour est une
  constante du serveur. 🔒 `test_connexion_app.py`, `test_connexion_app_code.py`, `e2e/connexion-app.spec.ts`.
- **La signature d'une INSTALLATION** (registre, #2953) : ni session ni jeton d'appareil — les
  envois qu'une installation signe (inscription, bail, rapport, notification ou signalement relayés) passent
  par `registre/gardes` : `lire_contrat` (taille, contrat, version) puis `exiger_signature`, dans
  l'ordre que chaque point spécifie. 🔒 `test_signature_registre_source_unique.py` (appelants de
  `signature.verifier` déclarés, chaque route de `app/registre/` atteint la porte).
- **Leurres** (#2365) : registre `utils/leurres` (`ROUTES_LEURRES`, `EVENEMENTS_LEURRES`) ;
  leurs VALEURS (`LEURRE_ADRESSE`, `LEURRE_CLE_MAINTENANCE`) ne vivent que dans le `.env` du
  nœud, jamais dans le dépôt. Une connexion leurre rend le refus ordinaire et journalise
  `connexion_leurre` / `cle_maintenance_leurre` (S6 → FAIL) ; Caddy sert un faux fichier sur les
  routes leurres. 🔒 `test_leurres.py` (`Caddyfile`, compose et `lib-audit-acces.sh` confrontés
  au registre).
- **La clé du bridge ne part que vers le bridge** (#2151) : `whatsapp_api_url` se lit par
  `whatsapp.adresse_du_bridge` (service Compose ou conteneur, un port), vérifiée à l'écriture ET
  à chaque usage. 🔒 `test_adresse_bridge.py`.
- **Conteneurs durcis** (#2368) : `<<: *conteneur_durci` dans `docker-compose.yml` — aucune
  capacité hors `cap_add` (chacune déclarée avec sa raison dans le compose ET dans
  `CONTENEURS_DURCIS` de `lib-audit-conteneurs.sh`), `no-new-privileges`, racine en lecture
  seule (on n'écrit que dans un volume ou un `tmpfs`). Un service neuf s'y range ou se déclare dans `CONTENEURS_NON_DURCIS` avec son ticket
  (vide depuis #2429). PostgreSQL tourne sous `postgres` (`user:`), sans capacité : sa configuration ne
  prend effet qu'à la recréation de la base (bascule de nuit, reconstruction), chaque chemin
  éprouvé sur le banc du standby avant de la changer. Caddy sert sous `caddy` (uid 10002), sans
  capacité, :80 par le sysctl de son espace réseau, sur des volumes NEUFS (`caddy_donnees`,
  `caddy_configuration`, `caddy_journal`, #2430) — rendre à `caddy` les volumes écrits par root
  casserait le retour à l'image d'avant. Une commande dans l'API prend `-u app` (`docker compose
  exec -u app api python …`), un `run --entrypoint` aussi (#2546) ; celle qui écrit chez qui
  lance le script prend son compte (`-u "$(id -u):$(id -g)"`). 🔒 autotest de S4
  (`--selftest`), `test_conteneurs_non_root.py` (`DESCENTE`, `EXCEPTIONS_COMPTE`).
- **Téléversement**, compléments au §3 : un type indéterminé (vide,
  `application/octet-stream`) se déduit de l'extension dans la famille, puis la signature
  tranche (`type_annonce`, #2389, 🔒 `test_televersement_type_indetermine.py`) ; s'il reçoit
  deux familles, un routeur laisse `famille_du_fichier` choisir. Un fichier reçu se lit par
  `lire_fichier_recu` (au plus le plafond + 1 octet, #2164) ; chaque famille a un appelant
  (#2156). Une pièce jointe ne cite que `photos.DOSSIERS_DES_PIECES_JOINTES`, et la
  conservation ne retire pas un fichier qu'un autre objet cite (#2157).
- **Aucune image ne se décode dans le process de l'API** (#2396) : Pillow et ses bibliothèques C ne vivent que dans
  `utils/images_moteur`, exécuté dans un enfant `spawn` par `utils/process_isole` ; la porte, `utils/images`, le nomme
  sans l'importer. Une image versée comme document ne garde que ce qui l'affiche (`images.sans_metadonnees`, 🔒
  `test_images_metadonnees.py`) ; celles d'avant se comptent (`commentaires_photos`) et se nettoient à blanc par
  défaut (`nettoyage_images`), sur l'accord écrit de l'administrateur. La relève des courriels n'ouvre aucune image avant d'avoir autorisé l'expéditeur
  (`courriel_pieces_jointes.retenir`). 🔒 `test_images_hors_process.py`, `test_courriel_pieces_jointes.py`.
- **Un fichier servi (`/uploads/*`) se lit par son PORTEUR** (#2154) :
  `utils/visibility/fichiers.exiger_fichier_lisible`, appelée par `/auth/verifier-acces`
  (`forward_auth` de Caddy) et par la route de l'installation commune. Le fichier se lit si
  l'un des objets qui le citent (`PORTEURS`) se lit par son prédicat ; sans porteur, par son
  auteur seul (`FichierRecu`) ; avatars, résidence et logo par toute session (`TOUTE_SESSION`) ;
  un dossier hors de `DOSSIERS_SERVIS` (la racine comprise) : refusé à tous (claude-config#637).
  Une colonne qui cite un fichier se nomme dans `photos.COLONNES_DE_FICHIERS` et a son porteur.
  🔒 `test_acces_fichiers_porteur.py`.
- **Un fichier se situe par `utils/stockage`** (#1748) : `stockage()` — `chemin(clé)`,
  `fichier_de_url("/uploads/…")`, `url(clé)`. Le fichier d'une ligne se lit par `cle_de(ligne)`,
  `fichier_de(ligne)`, `supprimer_de(ligne)` et s'écrit par `**colonnes(clé)` : la ligne garde
  sa CLÉ (`fichier_cle`, `pdf_cle`), jamais un chemin (#1816). L'écriture du stockage n'est
  appelée que par `enregistrer_fichier_recu` et les fichiers produits déclarés
  (`ECRIVAINS_DU_STOCKAGE`). Le service reste à Caddy. 🔒 `test_cle_des_fichiers.py`,
  `test_stockage_source_unique.py`, `test_televersement_source_unique.py`.
- **Un compte que le client désigne** (#2861) : une route ouverte aux résidents qui le lit pose une question de visibilité (`masquage.auteur_lu_par`) ou se déclare ; sinon, la réponse d'un compte absent. 🔒 `test_compte_designe_par_le_client.py`.
- **Le locataire d'un bail** (claude-config#656) : `creer-multi` et `PATCH /baux/{id}` n'acceptent qu'un compte que la recherche ouverte au bailleur rendrait — `auth/appartenance.est_locataire_designable` (et sa clause, `clause_locataire_designable`, que la recherche et ses suggestions lisent) ; hors de ce périmètre, la réponse d'un compte absent. Le locataire déjà porté par le bail reste admis à la correction. Limite : `LIMITE_RECHERCHE_DE_PERSONNES`. 🔒 `test_bail_lot_du_bailleur.py`, `test_compte_designe_par_le_client.py`, `test_limites_debit_auth.py`.

#### Les dépendances d'auth : ce qui n'est pas fondu, et pourquoi
Les règles d'appartenance d'`auth/appartenance.py` ne sont pas réunies en une fonction : le
bail d'un bailleur refuse en 403 et admet le CS ; l'accès d'un porteur refuse en 404 sans
l'admettre ; l'aidant d'une délégation refuse en 403 sans l'admettre. Trois combinaisons pour
trois règles ; ce qu'elles gagnent est un lieu. 🔒 `test_appartenance_source_unique.py`. La
délégation est en lecture seule depuis #1534 (`utils/delegations_actives`) ; `get_acting_user`
n'avait jamais été prise par une route. 🔒 `test_autorisation.py` refuse une dépendance qu'aucune
route ne prend ; `npm run lint:en-tetes-lus`, un en-tête posé par le front qu'aucune route ne lit.

#### La portée : les routes MONTÉES, trois dispenses (#2911, #2942)
`test_autorisation.py` lit les routes MONTÉES et les dépendances que FastAPI leur résout, reconnues
par l'objet de `deps.py` — pas le texte d'`app/routers/`, où douze routes lui échappaient. Une route
sans dépendance est publique (`_PUBLICS_ASSUMES`), à clé partagée (`_AUTHENTIFIES_PAR_CLE`) ou signée
par une installation (`_AUTHENTIFIES_PAR_SIGNATURE`), chaque dispense justifiée et vérifiée dans les
deux sens. Le REFUS « réservé au conseil » s'écrit `deps.exiger_moderateur(user, motif)` ou
`require_cs_or_admin` ; toute autre fonction qui lève 401/403 hors d'`auth/` et d'`utils/visibility/`
se déclare dans `REFUS_DECLARES` avec la règle centrale qu'elle appelle (🔒
`test_autorisation_regles_locales.py`). Le droit passe avant la requête : un corps illisible cède au
refus des dépendances de la route, jamais 422 avant 401/403 (#3559, 🔒 `test_externes_routes_reservees.py`).
Les renvois d'`auth/` et de ces tests mènent à du code qui existe (🔒 `test_renvois_securite.py`).

## Rapport d'audit

Pour chaque finding, reporter :

| Champ | Description |
|-------|-------------|
| **Sévérité** | CRITICAL / HIGH / MEDIUM / LOW / INFO |
| **Catégorie OWASP** | A01-A10 |
| **Fichier** | Chemin du fichier affecté |
| **Ligne** | Numéro de ligne |
| **Description** | Ce qui a été trouvé |
| **Fix** | Code correctif proposé |

## Sévérités

| Niveau | Critères |
|--------|----------|
| CRITICAL | Exploitation directe, accès données, RCE |
| HIGH | Contournement auth, injection, path traversal |
| MEDIUM | CORS mal configuré, headers manquants, rate limit absent |
| LOW | Bonnes pratiques non respectées, info disclosure |
| INFO | Recommandation d'amélioration |
