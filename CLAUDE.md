# CLAUDE.md — 5Hostachy

Ce fichier ne porte que ce qui doit être vrai **à chaque session**. Le détail vit dans
les skills du projet (`.claude/skills/`), chargées quand la tâche le demande — les ouvrir
*avant* d'agir. Les pratiques génériques sont dans le socle `~/.claude/standards/`
(routage : `~/.claude/CLAUDE.md` §1) ; ici, seulement leur instanciation.

**Avant toute implémentation, chercher le motif existant.** S'il existe deux fois ou
plus, l'appliquer à l'identique ; si une demande contredit un motif établi, le dire et
demander confirmation.

## Stack

- **Backend** : FastAPI + SQLModel + Alembic (`api/`) — **PostgreSQL 17**, seul moteur :
  production (répliquée vers le standby) et tests (CI et poste, `TESTS_BASE_URL`)
- **Documents imprimables** : HTML/CSS → PDF via WeasyPrint (libs système dans `api/Dockerfile`)
- **Frontend** : SvelteKit v3 + TypeScript strict + Vite 8 + PWA (`front/`)
- **Infra** : Docker Compose + Caddy + 2 Raspberry Pi 5
- **Langue** : français, langue source et par défaut, nommage des champs compris ; l'anglais est
  la seconde langue d'**interface** seule — catalogue aux clés françaises, `standards/11` §8,
  chantier #3291 —, choisie par chacun (`utils/langue`, réglage du Profil), ses termes de
  copropriété et les notions tranchées (gestionnaire du site, panne, signalement…) pris au
  glossaire unique (`utils/glossaire`, `GET /glossaire`) ; un texte
  juridique traduit n'est servi que relu par un juriste, le français faisant foi
  (`utils/textes_legaux/traductions`) ; côté front, `front/src/lib/i18n` (`$t`, `$tn`) et son
  catalogue `en/`, tenus par `npm run lint:catalogue`

## Skills du projet

| Tâche | Skill |
|---|---|
| MEP, rejeu, pré-check, post-check, retour arrière, version et images | `mep-precheck` |
| Infra, bascule, RPi, base, crons, WhatsApp, incident, scripts d'infra en CI | `infra-rpi` |
| Écran, composant, libellé, les quatre règles du front, checklist front avant commit | `ux-patterns` |
| Page ou composant SvelteKit, store, appel API côté front, tests Playwright | `svelte-patterns` |
| Code de l'API : portes uniques, dépendances d'auth, modèle, schéma, routeur, migration, utilitaire, tests pytest | `api-scaffold` |
| Auth, droits, secrets, téléversement, fichiers servis, exposition publique | `security-audit` |
| Documentation utilisateur — manuel **et** `README.md` | `user-manual` |

---

## Règle d'or des données (PostgreSQL)

La base est un PostgreSQL par nœud : un **primaire** sur l'actif, une **réplique** en
flux sur le standby (DI-7b, #1781). La lire depuis un autre processus est permis
(`docker exec hostachy_postgres psql`, C37, la sauvegarde). Les gestes qui détruisent
sont interdits :

- **Jamais deux primaires.** Un ancien primaire ne se relance jamais tel quel après une
  promotion : il s'isole, puis se reconstruit en réplique
  (`sudo bash scripts/exploitation/reconstruire-replique.sh --oui`, sur le standby, en root).
- **Jamais une base absente démarrée sur un nœud qui prend la main** : l'image
  l'initialiserait en primaire VIDE. Un `docker compose up -d` complet sur un standby sans
  réplique fait exactement cela — passer par `lib-promotion.sh` (`decider_prise_de_main`),
  comme la bascule, le failover et la garde au démarrage.
- **Jamais `docker compose up|stop|down` sans liste de services** : sur le standby il
  arrêterait la réplique, sur un nœud rétrogradé il relancerait un primaire (#1997). Les
  listes : `$SERVICES_APPLICATIFS`, `$SERVICE_BASE`, `$SERVICES_DU_NOEUD`
  (`lib-applicatifs.sh`). 🔒 `test_applicatifs_source_unique.py` (scripts, consignes **et**
  documents versionnés `*.md`, lus par `git ls-files` ; un démarrage complet gardé se déclare
  dans `DOCUMENTS_SANS_LISTE`, #2706 #2939).
- **Un nœud ne sert que sur un rôle relu à l'instant** : `servir_images` (`lib-servir.sh`,
  auto-deploy et `MaJ-Hostachy.sh`) relit `.active` avant chaque démarrage, et le failover
  isole l'ancien actif sous son verrou de déploiement, `.active` réécrit dans le même appel
  (`lib-failover.sh`, #1997 #2000).
- **Jamais `docker volume rm 5hostachy_pg_data`**, ni une écriture sur la réplique.

C37 (`lib-replication.sh`) et le point 22 du pré-check disent deux primaires, une réplique
absente, déconnectée ou en retard. Conduite à tenir : `infra-rpi`.

**Exporter la base** (#1749) : sur la production à deux nœuds, par l'administration —
`POST /admin/export-copropriete` (archive complète) et `…/verifier` (réimport dans une base
jetable), dans le processus de l'API, en une transaction. La commande
`python -m app.utils.export_copropriete` a trois gestes : `importer` une archive dans une
base CIBLE neuve (la restauration des nœuds, `lib-restauration.sh`) ; `exporter` et
`verifier`, que seule la mise à jour d'une installation standard emploie
(`deploiement/standard/mise-a-jour.sh`), **l'API arrêtée** — jamais sur une base qui sert.
Un état multi-fichiers qu'un processus tient ouvert ne se copie pas à chaud (`standards/06`
§1 ; l'état d'authentification WhatsApp, `infra-rpi`). 🔒 `lint:consignes` lit les gestes
dans `_ARITE`.

---

## Front — les quatre règles

Elles vivent dans `ux-patterns`, « Les quatre règles du front », que le hook charge avant
toute écriture sous `front/src/` (#3191) : 1. XSS, 2. dates, montants, nombres,
3. accessibilité, 4. icônes de contexte. Les arbitrages d'interface sont numérotés dans
`.claude/skills/ux-patterns/ARBITRAGES.md` (exemple : arbitrage n° 21, ✨ ne se dit que de l'IA).

---

## Backend — les portes uniques

Chaque notion a **une** porte, et un test refuse la copie. La liste courte vit dans
`api-scaffold` §0, que le hook charge avant toute écriture sous `api/app/` ou `api/alembic*/`
(#3191) ; le détail, les pièges et les exceptions, §8–9.
Une règle d'affichage que le site et l'app montrent se calcule dans l'API.

### Migrations Alembic

Rangées dans `api-scaffold` §3 (#3191).

### Dépendances d'auth

La table, les prédicats et les règles d'appartenance : `api-scaffold` §0.2 (#3191).

---

## Sécurité — les portes uniques

Les portes du code : `api-scaffold` §0.3, que le hook charge avant d'écrire sous `api/app/`
(#3191) ; le détail de chacune : `security-audit` §11. Ce qui vaut partout :

- **Conteneurs durcis** : `<<: *conteneur_durci` dans `docker-compose.yml` ; une commande
  dans l'API prend `-u app` (🔒 `test_conteneurs_non_root.py`, autotest de S4).
- **Le dépôt est PUBLIC : aucun nom de personne réelle** — ni test, ni commentaire, ni
  commit, ni ticket ; un nom inventé de même forme (🔒 `test_identites_fictives.py`).
  Exception assumée (#1581) : l'identifiant SSH d'exploitation et les IP du LAN restent dans
  les scripts, crontabs et documents, jamais dans l'application (🔒
  `test_hygiene_depot.py`, `security-audit` §8).
- **Un hôte fictif est un nom réservé** — `exemple.test`, `example.com`, `.example`,
  `.invalid` —, jamais un nom inventé sous un vrai suffixe (« exemple » en `.fr` existe et
  répond en DNS) ; un vrai domaine se déclare dans
  `REELS` (🔒 `test_hotes_fictifs.py`, `standards/03` §8 quater, #2767).

---

## Tests et CI — l'essentiel

- La CI (`.github/workflows/ci.yml`) joue à chaque PR : pytest sur PostgreSQL, lints du
  front et du backend, Playwright (bureau et mobile, Chromium et WebKit), self-tests des
  scripts d'infra. Les checks requis se lisent dans la protection de `main`. En CI, un test
  SAUTÉ fait échouer la suite (`scripts/ci/mesure-postgresql.sh`, `issue_sauts`, #2952). Un test qui ne vaut qu'au poste
  (il lit l'outillage de `~/.claude`) se marque `@pytest.mark.poste` : la CI le retire de la collecte
  (`api/tests/aides_poste.py`, #3877).
- **Rejouer la CI en local** : `REJEU_PROPRIETAIRE="<lot> #<ticket>" bash
  scripts/poste/rejouer-ci.sh --attendre` (sur le Mac, `--venv` et `TESTS_BASE_URL`). Le
  rejeu s'arrête à la phase rapide ; pytest et Playwright sont confiés à la CI de la PR
  (#2571), sauf les **balayages du dépôt** (marqueur `balayage`, sans base,
  `scripts/ci/balayages.sh`, #3172). Un seul rejeu à la fois ; son verrou ne s'efface
  jamais à la main. Détail :
  `mep-precheck`.
- Pendant le développement : `cd api && pytest tests/<fichier> -q`, `cd front && npx
  playwright test e2e/<spec>`.
- Un correctif s'accompagne du garde-fou qui refuse la récidive, branché dans la CI
  (`standards/05`). Où vivent les garde-fous : pytest → `api-scaffold` §9 ; Playwright →
  `svelte-patterns` ; scripts d'infra → `infra-rpi` ; CI elle-même → `mep-precheck`.

---

## Infrastructure — l'essentiel

Production **HA sur 2 Raspberry Pi** : rpi1 `192.168.1.222` (PhT-RB5), rpi2
`192.168.1.223` (PhT-RB5i2). Les conteneurs de l'application ne tournent que sur le **RPi
actif** (`cat /opt/5hostachy/.active`) ; le standby ne porte que la réplique de la base.
Des conteneurs applicatifs sur les deux = **split-brain**, à traiter avant toute autre
chose.

**Site HS** : SSH sur l'actif, relire `.active` (il doit nommer ce nœud) et vérifier que sa
base est là. Rôle douteux ou base absente → ne rien démarrer : `decider_prise_de_main`
(`lib-promotion.sh`), ou la reprise en main `sudo bash scripts/exploitation/MaJ-Hostachy.sh`.
Sinon :
`cd /opt/5hostachy && . scripts/lib/lib-env-role.sh && . scripts/lib/lib-applicatifs.sh && env_role_appliquer .env actif && docker compose up -d --no-recreate $SERVICE_BASE && docker compose up -d $SERVICES_APPLICATIFS`.

`env_role_appliquer` n'est pas décoratif : `ORIGIN` (nom public pour l'actif, IP locale pour
le standby) dit quel nom l'API sert (sinon **421** au public, #1751), et `COOKIE_SECURE` est
absent chez l'actif (`false` chez le standby). La règle vit dans `scripts/lib/lib-env-role.sh`
seulement (#1077). Bascule manuelle (test), depuis l'actif :
`sudo bash /opt/5hostachy/scripts/exploitation/bascule.sh`.

**Avant de suspecter un nœud** : depuis l'autre RPi, `curl http://<actif>/api/health`. S'il
répond 200, la panne est sur le chemin public (box, DNS, Cloudflare) — ne pas basculer, ne
pas redémarrer la stack (`standards/04` §10 : deux sondes indépendantes avant toute décision
destructive).

Les crons root (`bascule.sh`, `maintenance.sh`, `health-watch.sh`, `check-reliability.sh`) et
le cron utilisateur `auto-deploy.sh` sont versionnés dans `infra/points-entree/` ; le point
17 du pré-check compare l'installé au dépôt. Toute intervention infra commence par charger
`infra-rpi`.

---

## Git & MEP — l'essentiel

**Premier réflexe de toute session, avant le moindre commit** :

```bash
git fetch origin && git merge --ff-only origin/dev
```

`.githooks/pre-commit` refuse un commit en retard sur `origin/dev` (le script partagé de claude-config,
`retard-amont.sh`, appelé et jamais recopié, #3877) ; il s'arme une fois par
clone : `git config core.hooksPath .githooks && git config pull.ff only && git config
blame.ignoreRevsFile .git-blame-ignore-revs`. Contournement d'urgence : `ALLOW_STALE=1 git
commit …`. Avant de réécrire un fichier partagé : `git worktree list` (`standards/13` §10).

- `main` = production, protégée (checks requis, `enforce_admins`, ni push direct ni
  `--force`) : tout passe par une PR depuis `dev`.
- Préfixes de commit : `feat:` `fix:` `docs:` `refactor:` `test:` `chore:` `perf:`.
- **Claude crée et fusionne la PR du lot, puis conduit la MEP**, sans validation préalable ;
  la contrepartie est un **compte rendu après** : la version et les fonctionnalités
  apportées. Le pré-check remplace la relecture. Aucune MEP sans avoir chargé
  `mep-precheck`.
- **Ordre d'un lot** : rejeu → pousser la branche → PR vers `dev` → CI verte → pré-check
  (`bash scripts/poste/precheck-mep.sh`) → MEP par `bash scripts/poste/conduire-mep.sh`, qui
  refuse un lot dont la tête n'est pas couverte par un pré-check de moins de 2 h passé dans la
  copie d'où l'on conduit (`lib-depot.verdict_trace_precheck`, lue aussi par le hook
  `pre-push`, #2908) (fusion sur checks verts et état `CLEAN`, version du train, PR `dev → main`, fenêtre de
  bascule, `dev` recréée, `Déployé:` sur l'actif, `--post-mep`). Après lui, une copie restée
  sur `dev` se réaligne (`checkout -B dev origin/main`).
- **La fusion n'est pas la MEP** : `auto-deploy.sh` tire les images de la CI puis
  redémarre ; attendre `Déployé: <sha>` dans `/var/log/hostachy-deploy.log` **sur l'actif**,
  puis post-check. Reprise en main : `sudo bash scripts/exploitation/MaJ-Hostachy.sh`, sur
  l'actif seulement.
- **Trois règles qui priment sur les contrôles** : un contrôle qui ne peut pas s'exécuter
  renvoie INCONNU, jamais OK ; ce qui est critique en continu ne se vérifie pas seulement en
  MEP ; vérifier le fait et le comportement, jamais le symptôme attendu ni l'artefact
  (`standards/04`, `standards/09`).
- **Session cloud** (claude.ai/code) : aucun SSH vers les RPi. La MEP s'y enchaîne **sans
  validation intermédiaire** (arbitré le 25/09/2026) : PR du lot vers `dev` → fusion dès les
  checks requis verts → PR `dev → main` → fusion → `dev` recréée depuis `main`, comme
  `conduire-mep.sh` (qui s'arrête faute de SSH à la lecture de l'actif). Le pré-check est
  INCONNU et la PR le dit ; le post-check P1–P9 reste au poste, et le compte rendu le
  demande. Les tickets se ferment à la fusion dans `main`, avec l'observation en production
  restant à faire. **Exception : un lot qui retire une colonne ou une table ne se fusionne
  pas depuis le cloud** — sa preuve sans perte se lit sur la production (`standards/06` §3) :
  la session donne la requête à jouer au poste, et `PREUVES_SANS_PERTE`
  (`tests/aides_contractions.py`) refuse le retrait sans elle (#2937). Environnement :
  `.claude/cloud/LISEZMOI.md`.
- `.env` non versionné · `SECRET_KEY` ≥ 32 caractères · `ENABLE_API_DOCS=false` en prod.

## Versioning

- La version vit dans `front/package.json` et `front/package-lock.json` (`npm run
  lint:lock`) ; elle s'affiche au pied de page (P3).
- **Elle se pose à la MEP, jamais dans un lot** (#2631) : `conduire-mep.sh` la calcule des
  préfixes des commits du train et la commit sur `dev` ; un lot qui porte un bump est refusé
  par le point 0d.
- Chaque commit de `main` publie ses images (`ghcr.io`, `sha-<commit>`) ; une version reçoit
  le tag `vX.Y.Z` par `scripts/ci/tag-version.sh`, jamais à la main.
- **Je ne choisis jamais la version d'une réplique** : c'est son bail, que l'opérateur règle
  (ci-dessous). La branche `replica` et la promotion sont retirées (#3009). Images, réplique
  et mise à jour des installations : `mep-precheck`.
