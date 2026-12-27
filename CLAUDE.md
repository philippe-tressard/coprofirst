# CLAUDE.md — 5Hostachy

Ce fichier ne porte que ce qui doit être vrai **à chaque session**. Le détail vit dans les
skills du projet (`.claude/skills/`) : les ouvrir *avant* d'agir. Le générique est dans le
socle `~/.claude/standards/` (routage : `~/.claude/CLAUDE.md` §1) ; ici, seulement son
instanciation.

**Avant toute implémentation, chercher le motif existant.** S'il existe deux fois ou
plus, l'appliquer à l'identique ; si une demande contredit un motif établi, le dire et
demander confirmation.

## Stack

- **Backend** : FastAPI + SQLModel + Alembic (`api/`) — **PostgreSQL 17**, seul moteur :
  production (répliquée vers le standby) et tests (CI et poste, `TESTS_BASE_URL`)
- **Documents imprimables** : HTML/CSS → PDF via WeasyPrint
- **Frontend** : SvelteKit v3 + TypeScript strict + Vite 8 + PWA (`front/`)
- **Infra** : Docker Compose + Caddy + 2 Raspberry Pi 5
- **Langue** : le français est la langue source et par défaut, nommage des champs compris ;
  l'anglais est la seconde langue d'**interface** seule, choisie par chacun (`utils/langue`,
  `standards/11` §8, #3291). Catalogue aux clés françaises : `front/src/lib/i18n` (`$t`,
  `$tn`), tenu par `npm run lint:catalogue` ; termes de copropriété et notions tranchées :
  glossaire unique (`utils/glossaire`, `GET /glossaire`). Un texte juridique traduit n'est
  servi que relu par un juriste, le français faisant foi (`utils/textes_legaux/traductions`)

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

Un PostgreSQL par nœud : un **primaire** sur l'actif, une **réplique** en flux sur le
standby (#1781). La lire depuis un autre processus est permis (`docker exec
hostachy_postgres psql`, C37, la sauvegarde). Les gestes qui détruisent sont interdits :

- **Jamais deux primaires.** Un ancien primaire ne se relance jamais tel quel après une
  promotion : il s'isole, puis se reconstruit en réplique
  (`sudo bash scripts/exploitation/reconstruire-replique.sh --oui`, sur le standby, en root).
- **Jamais une base absente démarrée sur un nœud qui prend la main** : l'image
  l'initialiserait en primaire VIDE. Passer par `decider_prise_de_main`
  (`lib-promotion.sh`), comme la bascule, le failover et la garde au démarrage.
- **Jamais `docker compose up|stop|down` sans liste de services** : il arrêterait la
  réplique du standby, y créerait un primaire vide si elle manque, ou relancerait un
  primaire sur un nœud rétrogradé (#1997). Les listes : `$SERVICES_APPLICATIFS`,
  `$SERVICE_BASE`, `$SERVICES_DU_NOEUD` (`lib-applicatifs.sh`).
  🔒 `test_applicatifs_source_unique.py` (scripts, consignes et documents `*.md` ; un
  démarrage complet gardé se déclare dans `DOCUMENTS_SANS_LISTE`).
- **Un nœud ne sert que sur un rôle relu à l'instant** : `servir_images` (`lib-servir.sh`)
  relit `.active` avant chaque démarrage, et le failover isole l'ancien actif sous son
  verrou de déploiement (`lib-failover.sh`, #1997 #2000).
- **Jamais `docker volume rm 5hostachy_pg_data`**, ni une écriture sur la réplique.

C37 et le point 22 du pré-check surveillent la réplication. Conduite à tenir, et **export de
la base** (par l'administration seulement, en production) : `infra-rpi`.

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

- La CI (`.github/workflows/ci.yml`) joue à chaque PR pytest sur PostgreSQL (en tranches,
  additionnées par `scripts/ci/compte_tranches.py`, #4063), les lints,
  Playwright (bureau et mobile, Chromium et WebKit) et les self-tests des scripts d'infra.
  Les checks requis se lisent dans la protection de `main`. Un test SAUTÉ y fait échouer la
  suite (#2952) ; celui qui ne vaut qu'au poste se marque `@pytest.mark.poste`
  (`api/tests/aides_poste.py`).
- **Rejouer la CI en local** : `REJEU_PROPRIETAIRE="<lot> #<ticket>" bash
  scripts/poste/rejouer-ci.sh --attendre` (sur le Mac, `--venv` et `TESTS_BASE_URL`). Il
  joue ce qui a déjà rougi, la phase rapide, puis les **balayages du dépôt** et les tests sans
  base (`scripts/ci/balayages.sh`) ; le reste de pytest et Playwright vont à la CI de la PR
  (#2571). `.githooks/pre-push` refuse l'envoi d'un lot sans rejeu vert du même arbre (#4214). Un seul rejeu à la fois ; son verrou ne
  s'efface jamais à la main. Détail : `mep-precheck`.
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
chose. **Toute intervention commence par charger `infra-rpi`.**

**Site HS** : SSH sur l'actif, relire `.active` (il doit nommer ce nœud) et vérifier que sa
base est là. Rôle douteux ou base absente → ne rien démarrer : `decider_prise_de_main`
(`lib-promotion.sh`), ou la reprise en main `sudo bash scripts/exploitation/MaJ-Hostachy.sh`.
Sinon :
`cd /opt/5hostachy && . scripts/lib/lib-env-role.sh && . scripts/lib/lib-applicatifs.sh && env_role_appliquer .env actif && docker compose up -d --no-recreate $SERVICE_BASE && docker compose up -d $SERVICES_APPLICATIFS`.
Ne pas sauter `env_role_appliquer` : sur un `.env` resté en rôle standby, l'API répond
**421** au public (#1751) et le cookie perd `Secure`.

Bascule manuelle (test), depuis l'actif :
`sudo bash /opt/5hostachy/scripts/exploitation/bascule.sh`.

**Avant de suspecter un nœud** : depuis l'autre RPi, `curl http://<actif>/api/health`. S'il
répond 200, la panne est sur le chemin public (box, DNS, Cloudflare) — ne pas basculer, ne
pas redémarrer la stack (`standards/04` §10 : deux sondes indépendantes avant toute décision
destructive).

Crons et unité systemd sont versionnés dans `infra/points-entree/` ; le point 17 du
pré-check compare l'installé au dépôt.

---

## Git & MEP — l'essentiel

**Premier réflexe de toute session, avant le moindre commit** :

```bash
git fetch origin && git merge --ff-only origin/dev
```

`.githooks/pre-commit` refuse un commit en retard sur `origin/dev` ; il s'arme une fois par
clone : `git config core.hooksPath .githooks && git config pull.ff only && git config
blame.ignoreRevsFile .git-blame-ignore-revs`. Contournement d'urgence : `ALLOW_STALE=1 git
commit …`. Avant de réécrire un fichier partagé : `git worktree list` (`standards/13` §10).

- `main` = production, protégée (checks requis, `enforce_admins`, ni push direct ni
  `--force`) : tout passe par une PR depuis `dev`.
- Préfixes de commit : `feat:` `fix:` `docs:` `refactor:` `test:` `chore:` `perf:`.
- **Claude crée et fusionne la PR du lot, puis conduit la MEP**, sans validation préalable,
  et rend **compte après** : la version et les fonctionnalités apportées. Le pré-check
  remplace la relecture. Aucune MEP sans avoir chargé `mep-precheck`.
- **Ordre d'un lot** : rejeu → pousser la branche → PR vers `dev` → CI verte → pré-check
  (`bash scripts/poste/precheck-mep.sh`) → MEP par `bash scripts/poste/conduire-mep.sh`, de
  la fusion à `--post-mep`. Il refuse un lot dont la tête n'est pas couverte par un pré-check
  de moins de 2 h passé dans la copie d'où l'on conduit (#2908). Un **train** (`--lot -`) a son
  ordre : `mep-precheck`, « Le déroulé d'un TRAIN ». Après lui, une copie restée
  sur `dev` se réaligne (`checkout -B dev origin/main`).
- **La fusion n'est pas la MEP** : `auto-deploy.sh` tire les images de la CI puis redémarre ;
  attendre `Déployé: <sha>` dans `/var/log/hostachy-deploy.log` **sur l'actif**, puis
  post-check. Reprise en main : `sudo bash scripts/exploitation/MaJ-Hostachy.sh`, sur l'actif
  seulement.
- **Trois règles qui priment sur les contrôles** (`standards/04`, `standards/09`) : un
  contrôle qui ne peut pas s'exécuter renvoie INCONNU, jamais OK ; ce qui est critique en
  continu ne se vérifie pas seulement en MEP ; vérifier le fait et le comportement, jamais le
  symptôme attendu ni l'artefact.
- **Session cloud** (claude.ai/code, sans SSH vers les RPi) : la MEP s'y enchaîne **sans
  validation intermédiaire** : PR du lot vers `dev` → fusion dès les checks requis verts → PR
  `dev → main` → fusion → `dev` recréée depuis `main`, par ces gestes (`conduire-mep.sh`
  s'arrête à la lecture de l'actif). Le pré-check est INCONNU et la PR le dit ; le post-check
  P1–P9 reste au poste, et le compte rendu le demande. Les tickets se ferment à la fusion
  dans `main`, avec l'observation en production restant à faire. **Exception : un lot qui
  retire une colonne ou une table ne se fusionne pas depuis le cloud** — sa preuve sans perte
  se lit sur la production (`standards/06` §3) : la session donne la requête à jouer au poste,
  et `PREUVES_SANS_PERTE` (`tests/aides_contractions.py`) refuse le retrait sans elle.
  Environnement : `.claude/cloud/LISEZMOI.md`.
- `.env` non versionné · `SECRET_KEY` ≥ 32 caractères · `ENABLE_API_DOCS=false` en prod.

## Versioning

- La version vit dans `front/package.json` et `front/package-lock.json` (`npm run
  lint:lock`) ; elle s'affiche au pied de page (P3).
- **Elle se pose à la MEP, jamais dans un lot** (#2631) : `conduire-mep.sh` la calcule des
  préfixes des commits du train ; le point 0d refuse un lot qui porte un bump.
- Chaque commit de `main` publie ses images (`ghcr.io`, `sha-<commit>`) ; une version reçoit
  le tag `vX.Y.Z` par `scripts/ci/tag-version.sh`, jamais à la main.
- **Je ne choisis jamais la version d'une réplique** : c'est son bail, que l'opérateur règle.
  Images, réplique et mise à jour des installations : `mep-precheck`.
