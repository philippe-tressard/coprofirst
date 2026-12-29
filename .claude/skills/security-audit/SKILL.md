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
**Aperçu fidèle** : un HTML complet montré tel qu'il partira (aperçu d'un courriel, d'une affiche) ne passe pas par `{@html}` mais par un `<iframe srcdoc>` au bac à sable **VIDE** (`sandbox=""`) — sans `allow-scripts` ni `allow-same-origin` : le cadre n'exécute rien et ne lit rien de l'application, ce qui rend tenable de ne pas l'assainir (l'aperçu doit rester fidèle). 🔒 `npm run lint:html` (`check-bac-a-sable.mjs`) refuse un cadre sans `sandbox` vide — absent, ouvert par un jeton ou calculé (#2945).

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

#### Un mot de passe qu'on essaie en premier est refusé (26/12/2026)

`utils/mots_de_passe.verifier_robustesse`, seule porte, refuse aussi ce que `mots_de_passe_courants`
reconnaît : la RACINE (`P@ssw0rd2026!` → `password`), comparée à une liste écrite à la main — aucun
appel extérieur. À la pose seulement, jamais à la connexion. 🔒 `test_mots_de_passe_courants.py`.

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

🔒 **Un traitement lourd attend son tour** (29/12/2026, #4233) — `utils/tours`, une file par
sorte (PDF, image, classeur, archive), pour toute l'API : places, part de chacun, attente
bornée, refus 429 qui dit quoi faire. Un moteur neuf passe par `process_isole.executer_isole`,
qui exige sa file ; sinon `with tours.tour(…)`, jamais un verrou à soi, jamais depuis une
coroutine. Ce qui accompagne un geste déjà enregistré ne se refuse pas : `tours.sans_refus()`.
Un traitement de fond demandé deux fois ne part qu'une fois : `utils/demandes_uniques`. Une
route qui rend un PDF porte `LIMITE_RENDU_PDF`. Les autres bornes vivent à côté de ce qu'elles
bornent, avec la mesure qui les fixe : pixels (`images.PIXELS_MAX`), classeur décompressé,
lignes et colonnes (`import_xlsx`), signatures d'un courriel (`courriel_bornes`).

🔒 **Ce qu'un même compte peut faire** (29/12/2026, #4233) — `limiter.compter_par_compte`, en plus
de la limite de la route : courriels qu'une demande anonyme lui envoie, partages, demandes de
badge, dépôts du jour (`utils/depots`, dans la porte du téléversement). Un visiteur IPv6 est son
réseau (`utils/reseau`). **Jamais un verrou commun** : les mots de passe ratés se comptent par
adresse ET par réseau (`auth/essais_connexion`), pour qu'un inconnu ne ferme rien à la personne
visée ; au-delà d'un plafond de table, la plus ancienne demande laisse sa place
(`appairage_ecran`). 🔒 `test_essais_connexion.py`, `test_bornes_par_compte.py`.
🔒 `test_tours.py`, `test_limite_rendu_pdf.py`, `test_demandes_uniques.py`,
`test_images_pixels.py`, `test_classeur_demesure.py`, `test_courriel_bornes.py`.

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
   Un jeton fermé par une déconnexion ou un mot de passe posé ne déclenche rien, ni celui
   d'une session qui n'est plus ouverte. Échange et fermeture prennent d'abord la ligne du
   compte, et s'attendent (🔒 `test_fermeture_et_echange.py`).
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

#### Aucun secret dans le dépôt : le hook, puis la CI (26/12/2026)

`scripts/ci/secrets_versionnes.py`, une règle pour deux lieux : l'index avant le commit
(`.githooks/pre-commit`), le dépôt entier en CI (🔒 `test_secrets_versionnes.py`). Il n'affiche jamais
la valeur ; un faux positif se déclare dans `ADMIS`, par son empreinte et sa raison. **Un réglage secret
neuf** se déclare dans `reglages_environnement.json` et prend sa ligne dans `docs/remplacer-une-cle.md`
(même test) — la page à ouvrir quand une clé a fuité.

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

**Dans l'annexe [`PORTES-UNIQUES.md`](PORTES-UNIQUES.md)**, à ouvrir avant de toucher à l'une
d'elles : réglages, jetons, journal de sécurité, appareils, connexion de l'app, leurres, conteneurs,
fichiers servis, et la portée des routes que `test_autorisation.py` lit. La skill passait 500 lignes.

- **Un texte reçu a une longueur maximale** (26/12/2026) : tout schéma reçu hérite de `schemas_communs.CorpsRecu`
  (`TEXTE_MAX`, assez large pour le plus long texte réel ; `TexteCourt` pour une ligne) ; un `dict` reçu
  tel quel se type `CorpsLibre` ; un champ de formulaire s'écrit `Form(…, max_length=…)` — FastAPI y ignore
  la borne d'une annotation ; un champ `dict[str, Any]` (réponse d'une passkey) n'est borné que par les
  40 Mo de Caddy. Un schéma de LECTURE n'est jamais borné : un texte déjà en base rendrait 500.
  🔒 `test_textes_recus_bornes.py` (relevé sur l'OpenAPI, donc sur toute route neuve).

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
