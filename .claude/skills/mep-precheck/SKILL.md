---
name: mep-precheck
description: "MEP 5Hostachy — l'ordre d'un lot (rejeu `bash scripts/poste/rejouer-ci.sh`, push de la branche, PR vers `dev`, CI verte, pré-check `bash scripts/poste/precheck-mep.sh`, puis `bash scripts/poste/conduire-mep.sh`), lecture des verdicts du pré-check (tous les points s'exécutent), version et images publiées, post-check P1-P12 (dont la clôture des tickets après vérification en production, puis le retrait de la copie de travail du lot), retour arrière. À charger : avant d'ouvrir la PR d'un lot, avant le pré-check et `conduire-mep.sh`, après une fusion vers `main`, pour diagnostiquer un déploiement qui n'a pas eu lieu ou vérifier qu'un correctif est réellement servi. L'histoire des incidents qui ont fait naître chaque contrôle est dans HISTORIQUE.md, à ouvrir seulement pour diagnostiquer."
argument-hint: "Décrire le lot à déployer ou le point à vérifier (ex. « pré-check avant MEP v2.31.3 », « post-check après merge »)"
---

# Git & MEP — pré-check, post-check et surveillance continue

Instanciation 5Hostachy de `standards/09-livraison-et-mep.md` et
`standards/04-fiabilite-des-controles.md`. **Charger cette skill avant toute MEP** :
les trois règles ci-dessous priment sur la liste des contrôles.

> 📖 **Le générique n'est pas recopié ici** — l'ouvrir en parallèle :
> `standards/09-livraison-et-mep.md` §2 (les trois exigences de même rang que la
> sécurité), §3 (grille de pré-check générique), §4 (post-check et les trois pièges
> de vérification), §6 (rollback), §7 (rétrospective) ·
> `standards/04-fiabilite-des-controles.md` — dont trois seulement sont reprises
> ci-dessous · `standards/08-git-et-versioning.md` §2–3 (étape 0) ·
> skill globale **`avant-commit`** pour les six contrôles de deux minutes.
>
> 📜 **`HISTORIQUE.md`, à côté de ce fichier** : pourquoi chaque contrôle existe,
> quel incident l'a fait naître, quels faux verts il a déjà produits. À ouvrir
> **pour diagnostiquer**, jamais pour agir — c'est ce qui permet à cette
> procédure-ci de tenir en une page.

## ⚠️ Se resynchroniser AVANT de committer (obligatoire)

La commande, le hook `pre-commit` qui le refuse, son armement par clone et la frontière de
`main` : `CLAUDE.md` → « Git & MEP — l'essentiel », déjà en contexte. Le pourquoi :
`standards/08` §2–3.

## Trois règles qui priment sur la liste des contrôles — ce qu'elles valent ici

Les règles s'énoncent dans `CLAUDE.md` (« Git & MEP ») et le socle (`standards/04`
§1-2, `standards/09`), seules écritures (#2972). Voici leur instanciation : ce que
l'incident du 26/07/2026 a montré sur ce dépôt (cf. « Rétrospective » en fin de
section). Un contrôle mal conçu est plus dangereux qu'un contrôle absent, parce
qu'il produit de la confiance.

1. **Un contrôle qui ne peut pas s'exécuter renvoie INCONNU, jamais OK.**
   `sudo` en SSH non interactif échoue en demandant un mot de passe ; `… | grep -c`
   sur cette sortie vide affiche `0`, c'est-à-dire « aucun problème ». Le 26/07 j'ai
   annoncé un tel « 0 » : c'était un faux vert. Toute commande
   du pré-check doit soit fonctionner sans `sudo`, soit signaler explicitement son
   échec. **Ne jamais déduire un vert d'une sortie vide.**
2. **Ce qui est critique en continu ne doit pas être vérifié seulement en MEP.**
   Le pré-check est ponctuel ; les invariants de redondance sont permanents. Le
   26/07, `.active` était incohérent depuis 02:00 et personne ne l'a su avant un
   pré-check à 09:00 — entre-temps le site est resté HS ~50 min sans failover. Voir
   « À automatiser » ci-dessous.
3. **Vérifier le fait, pas le symptôme attendu.** Avant de déclarer une anomalie,
   confirmer qu'elle en est une (le 26/07 l'image API paraissait périmée : le commit
   ne touchait que `front/`). Et avant de déclarer un vert, confirmer que le
   contrôle mesure bien ce qu'on croit.

## Étape 0 — poste de développement (avant d'écrire une ligne)

| # | Vérification | Commande | Attendu |
|---|---|---|---|
| 0a | Clone à jour | `git fetch origin && git merge --ff-only origin/dev` | Fast-forward propre (cf. section ci-dessus) |
| modes | Modes des fichiers exécutables versionnés | **Automatisé** : job CI `test-scripts` (étape « Bits d'exécution versionnés ») | `100755` sur tout ce qui doit s'exécuter, `100644` sur les modules sourcés `lib-*.sh` |

**Modes** (sans numéro : `0b` est la modularité, au script) — pourquoi un clone Windows avale `chmod +x` : `standards/08` §3.
Remédiation : `git update-index --chmod=+x <fichier>`.

## Étape 0 bis — exigences sans exception (avant le pré-check)

**Trois** exigences de même rang que la sécurité, à contrôler **avant** de dérouler le
pré-check technique — autant que le tableau ci-dessous en compte, et que `standards/09` §2
en énonce. Elles ne portent pas sur l'état des machines mais sur celui du code et de la
documentation livrée : un pré-check vert sur une base qui viole ces règles reste un mauvais
déploiement.

| # | Exigence | Vérification | Automatisé par |
|---|---|---|---|
| E1 | **Autorisation centralisée, aucun passe-droit** | Les dépendances d'auth dans `app/auth/deps.py`, les règles d'appartenance dans `app/auth/appartenance.py` (`CLAUDE.md`, « Dépendances d'auth ») · tout endpoint porte une dépendance · exceptions publiques énumérées et justifiées · `has_role(RoleUtilisateur.…)` jamais `user.role` ni chaîne · exposition publique en **liste blanche** | `api/tests/test_autorisation.py`, `api/tests/test_autorisation_regles_locales.py` (CI) |
| E2 | **Factorisation** | Aucun code spécifique ne réimplémente une bibliothèque partagée (dates, montants, alertes, thème PDF, destinataires) | `test_dates_fr.py` · `npm run lint:dates` · `npm run lint:notifications` — le reste par relecture |
| E3 | **Documentation à jour** | README (et ses badges) · manuel utilisateur · `specs/` reflètent l'état livré | `api/tests/test_documentation.py` pour la partie mécanique ; le fond reste à relire |

**Pourquoi E1 et E3 se tiennent par un test et non par une consigne** — les trois dérives
que l'audit du 26/07/2026 a trouvées installées, les badges du README : `HISTORIQUE.md`.

## Pré-check obligatoire avant MEP — il s'exécute

```bash
bash scripts/poste/precheck-mep.sh          # à la racine du dépôt
```

**Ne pas dérouler la grille à la main.** Elle l'a été trop souvent de mémoire, en
sous-ensemble : trois lots sont partis sans aucun pré-check les 07 et 08/08/2026,
et deux contrôles improvisés ont rendu des faux verts. Le script mesure, écrit sa
trace dans `.git/precheck-mep.ok`, et `.githooks/pre-push` refuse sans elle un push
À LA MAIN sur `dev` ou `main` — le chemin nominal n'en fait plus : `conduire-mep.sh`
pousse la version sous `SKIP_PRECHECK=1`.

**Fusionner vers `main` EST la mise en production** : `auto-deploy.sh` déploie
`origin/main` toutes les 5 minutes. Le pré-check se passe donc **avant
`conduire-mep.sh`**, jamais après la fusion — et après la CI verte de la PR du lot,
que le point 16 lit. L'ordre d'un lot s'écrit une fois, dans `CLAUDE.md` (« Ordre d'un
lot ») ; cette skill dit ce que chaque point y lit (#2908). `conduire-mep.sh` refuse
d'avancer sans cette trace pour la tête du lot (`origin/dev` pour `--lot -`) : un autre
commit au MÊME ARBRE est couvert, un pré-check d'une autre copie ne l'est pas.

**Le déroulé d'un TRAIN** (`--lot -` : des lots déjà fusionnés dans `dev`), dans l'ordre
réel — celui d'un lot ne lui va pas, `dev` n'ayant pas de PR à elle (#4064) :

1. toutes les PR du train sont dans `dev`, checks verts ; `git fetch origin`, et la copie d'où
   l'on conduit porte la tête d'`origin/dev`. Son nom de branche est libre : c'est cette tête
   qui fait dire « train » au pré-check (`mode_version_branche`) ;
2. **réécrire `pr-brief.md`** (0f) pour cette tête : celui du dernier lot est périmé ;
3. le rejeu de cet arbre (16) — déjà fait si la dernière PR avait le même ;
4. le pré-check. 0c et 16 lisent la CI de la PR qui a fait la tête de `dev`, si elle a jugé
   **le même arbre**. Sinon (`dev` avait bougé entre ses checks et sa fusion), ils rendent
   INCONNU et disent le geste : ouvrir d'abord la PR `dev → main`
   (`gh pr create --base main --head dev`), attendre ses checks, relancer. Le conducteur
   reprend cette PR et la retitre ;
5. `conduire-mep.sh --lot -`.

🔴 **Depuis le 28/08/2026, c'est Claude qui crée et fusionne la PR, et qui conduit
la MEP** — l'utilisateur n'intervient plus. Le pré-check ne s'allège pas pour
autant : il est désormais **le seul** filtre entre un lot et la production, là où
il n'était qu'un préalable à une relecture. La contrepartie demandée est un
**compte rendu après** : version servie et fonctionnalités apportées.

🔴 **En session cloud, la même chaîne s'enchaîne sans validation intermédiaire**
(25/09/2026) — pré-check INCONNU dit dans la PR, post-check laissé au poste, `dev`
recréée par l'API GitHub. La règle vit dans `CLAUDE.md`, « Session cloud » : elle
n'est pas recopiée ici.

Le déroulé complet, une fois le pré-check du lot vert, est **conduit par un script
versionné** (#2631) — jamais par des gestes enchaînés de mémoire, ni par un script
du dossier temporaire d'une session, qui disparaît avec elle :

```
bash scripts/poste/conduire-mep.sh --lot <n° de la PR vers dev | -> \
     --titre "<préfixe>: {version} — <ce que le train apporte>" --corps <fichier>
bash scripts/poste/conduire-mep.sh … --a-blanc    # tout est mesuré et décidé, rien n'est écrit
bash scripts/ci/relancer-annules.sh <n>           # un check requis ANNULÉ bloque sans un mot (#2225)
```

Il fusionne le lot (checks de `ci.yml` présents et verts **et** état `CLEAN` — jamais pendant `UNKNOWN`,
le défaut du 10/11), **pose la version** du train sur `dev`, ouvre ou retitre
l'unique PR `dev → main`, la fusionne **hors de la nuit** (`scripts/lib/lib-mep-nuit.sh`,
confrontée par son autotest à la crontab) — aucune fusion dans `main` de 00:45 à 04:30,
l'heure relue juste avant : elle se déploierait pendant la bascule (#4092) ;
`--urgence "<raison>"`, pour un correctif de sécurité ou une panne, lève la marge jusqu'à
01:30, jamais la fenêtre, et s'écrit au journal —, recrée `dev`, y
ramène les PR qui la visaient — reciblées, ou **rouvertes** si GitHub les a fermées
(un brouillon l'est, #2619 ; une PR fermée **à la main** reste fermée, nommée au
journal : `geste_pr_suivie`, #2688) —, attend `Déployé:` sur l'actif, joue `--post-mep`,
relance la veille et lance le robot du site de l'éditeur (ci-dessous). ⚠️ GitHub supprime `dev` **après** la fusion, de façon
asynchrone : lue une seconde après, elle est encore là — le conducteur attend le
fait (`attendre_dev_supprimee`, délai borné), relit chaque PR reciblée et s'arrête
en la nommant si elle n'est pas sur `dev` (#2676, vécu à la v3.86.0).
Les PR suivies se relèvent **juste avant la fusion**, et le retour ne conclut qu'après le
délai de réorientation de GitHub (`fin_des_passes`, `DELAI_REORIENTATION_S`) : deux PR
ouvertes pendant l'attente des checks, réorientées vers `main` après la deuxième passe,
lui avaient échappé (#3568, v3.151.9).
⚠️ GitHub peut ne lancer **aucun** workflow `pull_request` sur une PR (#3289, 07/12) :
restée sans check au-delà de `SEUIL_SANS_RUN_MIN`, et sans aucun run pour sa tête, la PR
est fermée puis rouverte **une** fois, journalisé et consigné dans l'état ; toujours sans
run ensuite, le conducteur s'arrête en le disant (`attendre_checks`, #3290). Une lecture
des runs en échec ne vaut jamais « zéro run ».
⚠️ L'attente lit l'**état** de la PR avec ses checks : une PR fusionnée par un autre geste
pendant l'attente garde `UNKNOWN` pour toujours — le conducteur la constate et poursuit,
sans la refusionner (`fusionner` relit le fait d'abord) ; fermée sans fusion, il s'arrête
en la nommant (`verdict_etat_pr`, `geste_fusion`, #3615).
**La version sur coprofirst.fr** (#3753) : après un post-check vert, il attend que la
release de la version livrée soit la dernière publiée — le robot écrit celle-là, et
« Déployé » ne l'attend pas — puis lance le robot du site avec le `gh` du poste ; la CI
n'a pas de jeton pour cet autre dépôt, exprès. Un échec se dit avec la commande à rejouer
et n'arrête pas la MEP. « Lancé » n'est pas « servi » : ce qui reste est à P3e
(`POSTCHECK.md`). Avec `--sans-noeud`, le robot se lance au poste. Règles :
`scripts/lib/lib-mep-robot-site.sh`.
**Tué, il se relance avec les mêmes arguments** : son état
(`conduite-mep.etat`) et son verrou vivent dans le répertoire git commun, et chaque
étape vérifie son fait avant d'agir. Ses décisions sont des fonctions pures de
`scripts/lib/lib-mep-conduite.sh` et de ses modules voisins `lib-mep-*.sh`
(`--selftest`, job `test-scripts`).

🔴 **La version se pose À LA MEP, plus dans le lot** (#2631) : `conduire-mep.sh` la
calcule de `main` et des préfixes des commits du train (`feat` → mineure, `!` →
majeure, sinon correctif — `rang_attendu`, la lecture de 0g ; sujets et pied
`BREAKING CHANGE` seulement, jamais un corps cité : `declarations`, #2896) et la commit sur `dev`
par `npm version`, dans une copie jetable. Un lot n'emporte plus de
`chore(version)` : 0d le refuse sur la branche d'un lot ; sur `dev`, 0d et 0g
jugent le train. Le titre porte la marque `{version}`, et son préfixe doit annoncer
le rang du train — c'est lui qui devient le commit de `main`. Trois collisions de
numéro le 10/11 (3.79.0, deux fois 3.81.0) venaient de la version posée lot par lot.

`--sans-noeud` conduit la même MEP sans SSH : c'est le chemin du robot des signalements
(#3735, `specs/architecture/remontee-bugs.md` §5), jamais celui d'un poste. Son pré-check,
`precheck-sans-noeud.sh`, mesure ce qui se voit sans nœud et nomme le reste : **un point
ajouté à `precheck-mep.sh` s'y range**, sinon son autotest échoue. Il part **seul** ; code 3 :
reporté. Après un train du robot, `--post-mep` reste à jouer au poste.

⚠️ **Quatre pièges — les trois premiers rencontrés le 28/08, le quatrième le 25/09 ;
les trois premiers sont tenus par `conduire-mep.sh`, qui ne touche à aucune copie
de travail :**

1. `--delete-branch` supprime aussi la branche **locale** et bascule sur `main`.
   Committer ensuite sans regarder `git branch --show-current` met le lot suivant
   sur `main`, où le push est refusé. Recréer `dev` **avant** de committer.
2. `origin/dev` **n'existe plus** après la fusion — et ce n'est **pas**
   `--delete-branch` : le dépôt a `delete_branch_on_merge = true`, qui supprime
   la branche source de toute PR fusionnée (mesuré le 22/09 en fusionnant sans
   l'option, #1140). Un `git fetch` sans `--prune` laisse une ref fantôme, et
   `--force-with-lease` échoue alors en « stale info » sur ce qui n'est en
   réalité qu'une **création** de branche. La recréer par un push simple, sous
   `SKIP_PRECHECK=1` : le sha de squash n'a jamais été pré-checké, et le hook
   refuserait un commit que la CI de la PR vient de valider.
3. **La fusion n'est pas le déploiement** (`CLAUDE.md`, « Git & MEP »).
   `auto-deploy.sh` met le code à jour **puis** tire les images de la CI (il ne
   construit qu'en secours) : entre les deux, les points **12** et **18** échouent
   légitimement — le code est à jour, l'image ne l'est pas encore. Attendre la
   ligne `Déployé: <sha>` dans `/var/log/hostachy-deploy.log` sur l'**actif**.
   Le `git log` du nœud passe au vert **avant** que l'image soit bâtie : s'y fier
   fait annoncer une MEP qui n'a pas eu lieu.
4. **Un commit mécanique se perd dans le squash.** Un reformatage (`ruff format`,
   Prettier sur tout un dossier) ne se saute dans `git blame` que par son SHA
   dans `.git-blame-ignore-revs` — et ce SHA doit être celui d'un commit de
   `main` qui ne contient **que** lui. Fusionné sur `dev` avec d'autres lots, il
   est absorbé dans le squash de la MEP, puis `dev` est réaligné : son SHA
   n'existe plus nulle part. Vécu avec `ruff format` sur `api/` (#1261), fondu
   dans v2.49.0 avec #1186, #1263, #1266… — ignorer ce squash aurait caché la
   paternité de vrais changements. **Un reformatage part donc dans une MEP
   dédiée**, et c'est le SHA de son squash sur `main` qui entre dans le fichier.
   `test_documentation.py` refuse un SHA absent de l'historique.
   Et il se **prouve** sans effet : `node scripts/comparer-rendu.mjs <réf. d'avant>`
   (depuis `front/`) compile chaque composant avant et après et liste ceux dont le
   rendu change — la PR explique chacun. Une coupure `{a}`/`{b}` sur deux lignes
   garde l'écran, pas le texte du DOM (#2900).

🔴 **Après la MEP : `bash scripts/poste/precheck-mep.sh --post-mep`** (#1282,
25/09/2026). Il ne lance pas les points du LOT (0a à 0h, 15, 16), qui échouent
par construction une fois le lot fusionné — version inchangée, brief d'un commit
déjà parti, trace d'un autre commit — et il ajoute **P1** (la ligne `Déployé:` de
l'actif porte le commit de `origin/main` — ou, pour un actif démarré par la
bascule, qui n'écrit pas cette ligne : son marqueur d'images porte le commit et
son conteneur API tourne sur le manifeste de l'image étiquetée — le fait du
point 12, plus deux dates depuis #1684) et **P3** (la version servie est
celle de `origin/main`). Il rejoue aussi **0i** sur ce qui vient d'être mis en ligne : ÉCART
nomme les tests de migration à retirer **avant** le train suivant (#4064). Il conclut « MEP VÉRIFIÉE » ou « MEP NON VÉRIFIÉE », et
n'écrit **jamais** la trace qui autorise un push.

### Ce que le script couvre

| # | Contrôle | Verdict possible |
|---|---|---|
| 0a | Clone à jour sur `origin/dev` | OK · FAIL |
| 0b | Modularité — ce que la CI vérifiera | OK · FAIL |
| 0c | **CI de la branche**, hors échecs que ce lot corrige ; pour un train, celle de la PR qui a fait `dev`, au même arbre | OK · FAIL · INCONNU |
| 0d | **Version** : aucun bump sur la branche d'un lot ; un seul sur `dev` (le train) | OK · ÉCART · FAIL |
| 0g | **Rang du bump conforme** à ce que le train apporte (lu dans les préfixes de commit) ; sur un lot, le rang annoncé | OK · ÉCART · FAIL |
| 0f | **Titre et descriptif de PR préparés** (`.git/pr-brief.md`) | OK · FAIL · INCONNU |
| 0h | **Migrations de texte légal : prise sur le texte servi** — chaque migration du lot qui nomme un texte légal, jouée en mémoire sur `/api/config/legal` ; un passage ni pris ni déjà servi = FAIL (#2571, le cas de la 0329). Joué aussi au pré-vol du rejeu, qui refuse sur un FAIL (#4064) | OK · FAIL · INCONNU |
| 0i | **Aucun test d'une migration déjà livrée** — la dernière étiquette deviendra l'avant-dernière à la publication, et `main` rougirait : retirer le fichier nommé dans le train (#3983) | OK · FAIL · INCONNU |
| 15 | Aucun endpoint orphelin | OK · FAIL |
| 16 | **Suite de la CI verte sur cet arbre** : phase rapide au poste (`scripts/poste/rejouer-ci.sh`), pytest et e2e sur la CI de la PR | OK · FAIL · INCONNU |
| 1 | Site public répond | OK · FAIL · INCONNU |
| 2 | Rôle actif cohérent **et conforme au réel** | OK · FAIL |
| 3 | Standby sans conteneur (pas de split-brain) | OK · FAIL |
| 4 | Le `.env` de l'actif désigne PostgreSQL (`base_configuree`) — la santé de la base est le point 22 | OK · FAIL · INCONNU |
| 5 | Bridge WhatsApp connecté | OK · FAIL |
| 6 | Aucune ERROR/CRITICAL (1 h), **hors celle que ce lot corrige** | OK · FAIL · INCONNU |
| 7 | Scripts cron exécutables | OK · FAIL |
| 8 | Battement d'auto-deploy sur le standby | OK · FAIL |
| 9 | **E-mails en échec** (7 j), **exception datée** d'un incident clos comprise | OK · ÉCART · FAIL · INCONNU |
| 10 | Parité de code entre les 2 nœuds | OK · ÉCART |
| 11 | Auto-deploy de l'actif vivant | OK · FAIL |
| 12 | **Chaque conteneur sert l'image bâtie sur SON commit** (api, front, bridge, Caddy) — deux faits par service, jamais une date : les images contiennent-elles le dernier commit de son répertoire, et le conteneur tourne-t-il sur le manifeste de l'image étiquetée ? Le détail donne la commande de recréation ; pourquoi pas l'ID d'image : `lib-images-servies.sh` (#1675) | OK · FAIL · INCONNU |
| 13 | **Canal d'alerte non muet** — un échec de `check-reliability` que l'actif devait annoncer, sans alerte dans son passage ni depuis, rend FAIL ; un échec que le pair annonce ne compte pas. Lu par passage, jamais par la tête d'une ligne `[FAIL]` : elle n'est pas datée (`lib-precheck-alerte.sh`, #4470) | OK · FAIL · INCONNU |
| 14 | Hygiène disque sur les **2** nœuds | OK · FAIL |
| 17 | **Points d'entrée conformes au dépôt** (crons, unité systemd ; sur le poste, le lien du Bureau vers le lanceur de la copie hors site, #2708) | OK · FAIL · INCONNU |
| 18 | **Images du standby bâties sur son code** — le point 10 compare deux HEAD, pas ce qu'un failover démarre (#511) | OK · FAIL · INCONNU |
| 19 | **Liens des courriels servis par la production** | OK · ÉCART · FAIL · INCONNU |
| 20 | **Ordre du menu servi** (`pages_order`) — un fantôme rend ÉCART, une répétition FAIL (#1114) | OK · ÉCART · FAIL · INCONNU |
| 21 | **Textes légaux servis complets** — un « À RENSEIGNER » dans la page publique rend ÉCART : à compléter dans Admin › Légal (#1585) | OK · ÉCART · INCONNU |
| 22 | **Réplication PostgreSQL** — un primaire sur l'actif, une réplique qui reçoit le journal sur le standby ; deux primaires ou une réplique déconnectée rendent FAIL. Décision partagée avec C37 (`lib-replication.sh`, #1781) ; un actif **sans réplique** admet une exception datée, sur accord écrit de l'utilisateur (#4474, `VERDICTS.md`) | OK · ÉCART · FAIL · INCONNU |
| 23 | **Aucune PR ouverte vers `main` hors de `dev`** — chaque MEP supprime `dev`, et GitHub réoriente vers `main` les PR qui la visaient (Dependabot compris). Une PR réorientée rend ÉCART ; la reprendre : `python scripts/poste/reprendre-dependabot.py` (relevé et montées), puis `--fermer` (qui emporte la branche distante : `--delete-branch`, #2978), et ses montées dans un lot sur `dev`. Joué aussi en `--post-mep`, premier moment où elles apparaissent (#1870) | OK · ÉCART · INCONNU |
| 24 | **Aucune alerte Dependabot haute ou critique ouverte** — deux alertes hautes (`follow-redirects`, bridge) ont dormi deux jours sans PR ni ticket (#2148). FAIL qui nomme l'alerte, son manifeste et la version corrigée ; ÉCART si le lot modifie ce manifeste (le lot correctif ne se bloque pas lui-même). Joué aussi en `--post-mep` : l'alerte se ferme à la ré-analyse de `main`, quelques minutes après la fusion. Décision : `reprendre-dependabot.py --alertes` | OK · ÉCART · FAIL · INCONNU |
| 25 | **Dérogations des règles partagées portées par un ticket ouvert** — neuf règles que le front calcule encore étaient portées par deux tickets fermés (#2633) : la dette n'avait plus de porteur. FAIL qui nomme le porteur fermé et ses règles — repointer sur un ticket ouvert ou migrer. Joué aussi en `--post-mep`. Décision : `check-regles-partagees.mjs --tickets` (`verdictPorteurs`, autotesté) | OK · FAIL · INCONNU |
| 26 | **Pages de coprofirst.fr vraies après ce lot** — le contrôle du site (`verifier-faits-produit.py`) joué sur l'arbre du LOT, `main` des deux apps et `main` du site, avant la mise en ligne et non derrière elle (#4219). ÉCART cite la phrase démentie : préparer la page dans coprofirst-site, y jouer le contrôle avec l'arbre du lot (`--racine`), la fusionner avant la MEP. Le job « comptes » de cette PR est alors ROUGE, attendu et non requis (seul « depot » l'est) : il compare au `main` d'avant ; il repasse vert après la mise en ligne, à constater ; un texte juridique servi garde l'accord de Philippe, au mot près. Copie locale absente ou GitHub muet : INCONNU. Décision : `lib-precheck-site.sh`, autotestée | OK · ÉCART · INCONNU |

### Lire le verdict

- **FAIL** → MEP non autorisée. Diagnostiquer, corriger, **relancer le script**.
- **ÉCART** → toléré, mais à lire.
- **INCONNU** → le contrôle n'a **pas pu** mesurer. Ce n'est jamais un vert. Le
  script sort en 2, sans trace, dès qu'un point **non admis** est INCONNU, même seul
  (#4475). Le seul admis est le 16 : le conducteur exige les checks de la PR verts avant
  chaque fusion. La liste : `inconnus_admis` (`lib-precheck-conclusion.sh`). Un pré-check
  refusé retire la trace d'un passage précédent. Le post-check, qui n'en écrit pas, tolère
  encore un INCONNU et le nomme.
- **0f** → le lot doit porter son titre et son descriptif de PR dans
  `.git/pr-brief.md`, rédigés avant d'ouvrir la PR : première ligne `commit: <sha de HEAD>` (court ou complet), deuxième
  ligne le titre en `# …`, puis le corps (5 lignes minimum). Un brief rédigé pour
  un autre commit **échoue** — sinon il décrirait le lot précédent. Ajouté le
  11/08/2026 après deux oublis dans la même journée, le second juste après
  s'être fait reprendre sur le premier : la consigne de la skill `avant-commit`
  ne tenait pas seule.

🔴 **Un point qui n'est pas OK se lit dans [`VERDICTS.md`](VERDICTS.md) avant tout geste** :
ce que le point mesure, ce qu'il écarte, et la **déclaration** prévue quand son rouge est
attendu — `.git/erreur-corrigee` (6), `.git/reecriture-dev` (0a, 0c), `exceptions-precheck`
(5, 9, 22). Une déclaration se vérifie : elle est datée — par le commit, ou par une borne et une
échéance — et ne survit pas à son objet.

**Les gestes du rejeu se lisent au point 16 de la même annexe**, avant même un verdict :
`--reprendre` après une correction, un seul job en cours de correction (sans trace), la
file `--attendre`, et le lancement en tâche de fond, jamais détaché.

### Avant même le script — l'étape 0 bis

Les exigences E1 à E3, hors machines, sont au tableau de l'**étape 0 bis** plus haut, et
nulle part ailleurs.

**Protocole si anomalie** : diagnostiquer → proposer un plan → corriger après
validation → relancer le script → livrer seulement si tout est vert.

## Sommaire — les annexes

Cette skill passait 800 lignes (#2910). L'ordre, l'étape 0 et le pré-check restent ici ; le post-check, le rejeu et la version sont en annexe, chargée à la demande. L'histoire des contrôles : HISTORIQUE.md.

| Annexe | Ce qu'elle porte |
|---|---|
| `VERDICTS.md` | Lire un point qui n'est pas OK : ce que mesurent 0a, 0c, 0d, 6, 9, 10, 16 et 19, leurs déclarations (`.git/erreur-corrigee`, `.git/reecriture-dev`, `exceptions-precheck`) |
| `POSTCHECK.md` | Post-check P1 à P12 après la MEP : déploiement constaté, version servie, clôture des tickets, retour arrière |
| `REJEU-ET-VERSION.md` | Le rejeu de la CI en détail, version, images publiées, réplique et bail |
