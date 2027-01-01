# Pré-check — lire un point qui n'est pas OK

> Annexe de `SKILL.md` (#3189). Le détail point par point, sorti **mot pour mot** de
> « Lire le verdict » : ce que le point mesure, ce qu'il écarte, et la déclaration
> prévue quand son rouge est attendu. À ouvrir **dès qu'un point rend FAIL, ÉCART ou
> INCONNU, avant tout geste**. Les règles générales (FAIL, ÉCART, INCONNU) et le brief
> de PR (0f) restent dans `SKILL.md`.

- **19** → il compose les liens des modèles d'e-mail avec le `site_url` que la
  PRODUCTION sert, et refuse un 404. Ajouté le 11/09/2026 après un lien
  `https://5hostachy.fr//tickets/34` reçu par le syndic : aucun test de CI ne
  pouvait le voir, la valeur fautive étant **en base**. La CI vérifie le code,
  ce point vérifie la donnée — deux sondes indépendantes (`standards/04` §10).

  Une barre finale sur `site_url` rend **ÉCART** et non FAIL : le produit la
  neutralise à la lecture (`utils/liens.base_site`), donc bloquer une MEP dessus
  serait un faux rouge. Elle reste à nettoyer en administration — c'est la
  donnée sale dont onze lecteurs ont hérité.

- **ÉCART** (point 10) → toléré, mais à lire. Point 10 : le standby se
  aligne seul sous 5 minutes (`auto-deploy.sh`, #448 — depuis le 19/08/2026 ;
  avant, la bascule de 02:00 n'alignait que le nœud ENTRANT, donc le standby
  accumulait le retard après chaque déploiement). Un train **sans** bump rend OK aux
  points 0d et 0g : `conduire-mep.sh` pose la version après le pré-check (#4064).

- **0c** → il ne compte que les échecs de CI que ce lot **ne corrige pas**. Un
  échec est dépassé s'il est suivi d'un succès plus récent, **ou** si HEAD
  descend du commit fautif. Sans cette nuance, le push qui corrige une CI rouge
  était refusé par le contrôle même qui constatait le rouge — et la seule issue
  était `SKIP_PRECHECK=1`, donc désarmer tous les points pour en contourner un
  (#318, corrigé le 12/08/2026). Les **deux** conditions sont nécessaires : les
  PR étant fusionnées en squash puis `dev` réaligné, l'ascendance seule disparaît
  au premier réalignement. Une **troisième** depuis #2337 (30/10/2026) : le
  commit en échec a été **retiré** et déclaré dans `.git/reecriture-dev`, et 0a
  a validé la déclaration — le bump rejoué derrière un commit neuf n'est plus un
  ancêtre de HEAD, et son échec bloquait le lot qui le remplace. Une déclaration
  refusée par 0a ne dépasse rien (`ascendance_0c`, `lib-reecriture.sh`).

- **0c et 16 : quelle PR ?** (#3996) → la même pour les deux, cherchée une fois
  (`pr_du_lot`, `lib-pr-du-lot.sh`) : par le nom de la branche locale, puis par le SHA de
  `HEAD`. Par le SHA, seule compte une PR **ouverte** dont c'est la **tête** — dans une pile,
  GitHub rend aussi les PR du dessus. Aucune, plusieurs, ou GitHub muet : INCONNU, et le
  détail dit lequel des trois. Pour la tête de `dev` sans PR ouverte (un train), c'est la PR
  **fusionnée** dont elle est le commit de fusion, si sa tête a le même arbre
  (`pr_du_train`, #4064) ; sinon INCONNU, avec le geste — `SKILL.md`, « Le déroulé d'un TRAIN ».

- **6** → il compte les `ERROR`/`CRITICAL` de la dernière heure sur l'API de
  production. Depuis le 19/08/2026 (#502), un lot peut **déclarer la signature de
  l'erreur qu'il corrige**, dans `.git/erreur-corrigee` — même forme datée que le
  brief de PR :

  ```
  commit: 6055161
  auth/refresh
  ```

  Le point écarte alors les lignes qui correspondent, et **échoue si la signature
  ne correspond plus à rien** : la dérogation ne survit pas à son objet. Elle
  échoue aussi si le commit déclaré n'est pas HEAD (déclaration d'un lot
  précédent), ou si le motif n'ancre rien (`.*`, `ERROR` — on ne désarme pas le
  point en le déclarant). Le détail affiché dit toujours combien de lignes ont
  été écartées et par quel motif : un contrôle qui tait ce qu'il ignore ment par
  omission.

  ⚠️ **Sans déclaration, rien ne change** — le point reste intransigeant, et
  c'est le cas nominal. La déclaration est un geste explicite pour un lot qui
  répare, pas une commodité.

  Pourquoi ce mécanisme plutôt qu'une fenêtre glissante depuis le dernier
  déploiement, qui semblait plus simple : `docker compose up -d` ne recrée un
  conteneur que si son image a changé. Un lot qui touche `api/` purge donc déjà
  les logs, et un lot qui ne touche que `front/` aurait vu ses erreurs API
  réelles passer sous silence. La piste écartée échouait du côté dangereux.

- **0a en FAIL après avoir corrigé 0d** → c'est le cas prévu depuis le
  29/08/2026 (#616), et il a une déclaration, pas un contournement.

  Retirer un bump surnuméraire (ce que 0d prescrit) laisse sur `origin/dev` un
  commit que HEAD n'a plus : 0a le comptait comme un retard, et les deux points ne
  pouvaient pas être verts en même temps avant le push. La seule issue était
  `SKIP_PRECHECK=1` — désarmer vingt-quatre contrôles pour en contourner un
  (socle 04 §25, et deuxième occurrence après #318 sur le point 0c).

  Déclarer la réécriture dans `.git/reecriture-dev`, même forme datée que le
  brief de PR et que `.git/erreur-corrigee` :

  ```
  commit: 601477b
  137cab0
  ```

  La ligne `commit:` porte le sha de HEAD, court ou complet : 0a et 0f le
  comparent par PRÉFIXE (`lib-parite.memes_hachages`, 7 caractères au moins — en
  deçà, INCONNU), et 0a nomme la cause de son refus (#2967).

  🔴 **Déclarer ne suffit pas** — sinon ce serait une case à cocher pour écraser
  le travail d'une autre session. Le point vérifie que les commits déclarés sont
  **exactement** ceux qui manquent, et surtout que **chaque fichier qu'ils
  touchent a été réécrit par HEAD**. Un seul fichier non recouvert, et il refuse
  en le nommant : c'est ce recouvrement, et lui seul, qui prouve qu'aucun contenu
  n'est perdu.

  Comme les autres dérogations : elle est **datée par le commit** (une
  déclaration du lot précédent est refusée), et elle **ne survit pas à son
  objet** (déclarer un commit qui ne manque pas, ou en oublier un, refuse aussi).

- **0d en FAIL sur la branche d'un lot** → le lot porte un bump : le retirer, la
  version se pose par `conduire-mep.sh` à la MEP (#2631).

- **0d en FAIL sur `dev`** → « bump à moitié posé » : un seul des deux fichiers
  (`package.json`, `package-lock.json`) porte la nouvelle version, ou un commit
  `chore(version)` ne la change pas — le retirer, le conducteur la pose. Sinon, le train
  porte **deux bumps ou plus**. N'en garder qu'un, posé
  en dernier : `git reset --soft <avant le 1er bump>` puis recommit et
  `push --force-with-lease` — `dev` n'est pas protégée et le force-push y est
  déjà le geste normal après chaque squash. Ne **jamais** empiler un second bump
  quand le lot repart : la version intermédiaire n'atteindra jamais la
  production et l'historique annoncera un déploiement qui n'a pas eu lieu
  (PR #297, 11/08/2026 — v2.49.1 jamais servie).
  Un bump **déjà livré** que ramène un commit de fusion ne compte pas : son arbre est
  celui d'un commit de `main` (`lib-plage-train.sh`, train n° 34, #4064).

- **16** → il ne mesure rien lui-même : il **lit la trace** que `scripts/poste/rejouer-ci.sh`
  écrit dans `.git/rejeu-ci.ok`, et qui porte le commit couvert. Une trace d'un
  autre commit rend INCONNU — sinon un lot hériterait du vert du lot précédent. Elle porte aussi
  l'**arbre** git : un autre sha à arbre identique (reword, squash) reste valide, le détail le dit
  (« même arbre », #2245) ; une trace sans arbre, ou un contenu modifié, rend INCONNU.
  Il reprend aussi le nombre de tests **sautés** sur le poste (`SAUTS=`, #1734) :
  ceux-là — le rendu PDF, faute de WeasyPrint — seule la CI de la PR les joue.
  🔴 **Depuis #2571, le rejeu ordinaire s'arrête à la phase rapide** : les étapes lentes
  (pytest, tests de navigateur) sont **confiées à la CI de la PR**, et la trace le dit
  (`MODE=rapide`). Sur une telle trace, le point lit par `gh` les checks de la PR ouverte
  pour la branche : même arbre et tous verts → OK ; un check rouge → FAIL ; en cours, PR
  absente, check de `ci.yml` pas encore créé (l'exécution attend son tour, `CHECKS_ATTENDUS`, #4064), autre arbre ou `gh` muet → INCONNU. C'est pourquoi le pré-check vient **après**
  la CI de la PR (l'ordre : `CLAUDE.md`, « Ordre d'un lot »). `--complet` joue tout au poste.
  **Le seul point dont un INCONNU n'arrête pas la MEP** (#4475) : ce qu'il n'a pas pu lire,
  le conducteur l'exige ensuite — les checks de la PR, verts avant chaque fusion. Aucun autre
  point n'a ce second juge : son INCONNU refuse la trace (`inconnus_admis`,
  `scripts/lib/lib-precheck-conclusion.sh`).

  ```bash
  bash scripts/poste/rejouer-ci.sh
  ```

  Le script **extrait** les commandes de `.github/workflows/ci.yml` ; il n'en
  tient aucune liste, parce qu'une seconde liste divergerait au premier job
  ajouté — et c'est le job ajouté qu'on oublie de rejouer. Il commence par un
  **pré-vol** (dépendances, base des tests, Playwright, versions, venv) qui refuse
  en quelques secondes au lieu de finir INCONNU, puis joue les étapes **rapides**
  de tous les jobs, en couloirs parallèles — et, avec `--complet` seulement, les
  **lentes** (qui démarrent sur les créneaux libres) ; un rouge l'arrête à la fin
  de sa phase, sans trace (#2224). Après une correction :
  `bash scripts/poste/rejouer-ci.sh --reprendre` rejoue d'abord ce qui était rouge.
  Dépendances du poste en écart : `--venv` (venv aligné sur le lot, réutilisé).
  Où passe le temps des rejeux : `python scripts/poste/mesurer-rejeux.py`.
  Il rend compte de trois genres d'étapes : les **contrôles** (exécutés), les
  **installations** (affichées, jamais exécutées — elles écraseraient
  l'environnement du poste), et les **non rejouables** (INCONNU). Une étape dont
  l'outil manque sur le poste est requalifiée en INCONNU, jamais en échec.

  Pourquoi ce point existe : le 12/08/2026, pytest, svelte-check, le build, les
  six lints du front et les self-tests avaient tous été rejoués à la main — le
  seul job non lancé, Ruff, est le seul qui a échoué (#319). La consigne de tout
  rejouer existait déjà, avec sa commande d'extraction ; rien ne forçait à
  l'exécuter, rien ne constatait qu'on l'avait fait.

  Un seul job : `bash scripts/poste/rejouer-ci.sh build-frontend` — utile en cours de
  correction, mais **aucune trace n'est écrite** et le point 16 reste INCONNU.
  **Un seul rejeu à la fois, à son tour** (#2225) : sur un poste partagé,
  `REJEU_PROPRIETAIRE="<lot> #<ticket>" bash scripts/poste/rejouer-ci.sh --attendre`
  — sans `--attendre`, il est refusé tant qu'un rejeu tourne ou qu'un autre attend.
  Qui tient le verrou, à quelle étape, qui attend : `bash scripts/poste/etat-rejeu.sh`.
  Le lancer en tâche de fond de l'outil, jamais détaché : un rejeu dont le shell
  lanceur disparaît s'arrête de lui-même et libère le verrou.

- **Point 9 — un incident clos se DÉCLARE, daté** (#2631). Le point lit les échecs
  par le canal machine (`GET /admin/emails/echecs-recents`, total, codes et date du
  `dernier`) ; un échec connu et clos ne se redéclare plus à la main dans chaque PR :
  une ligne dans `exceptions-precheck`, au répertoire git **commun** (tous les
  worktrees du poste la lisent) —

      # point|ticket|borne : aucun fait après|échéance|motif
      9|#2528|2026-11-04 21:30 +0100|2026-11-11 21:00 +0100|26 courriels de l'incident clos

  Le point la vérifie lui-même : OK « déclaré » tant que le `dernier` échec n'est
  pas postérieur à la borne et que l'échéance n'est pas passée ; **FAIL** au premier
  échec plus récent ou passé l'échéance ; INCONNU si la date du `dernier` est illisible ;
  ÉCART « à retirer » quand le point est redevenu vert. Borne et échéance s'écrivent
  `AAAA-MM-JJ HH:MM ±HHMM`, fuseau compris, et la borne est déjà passée : toute autre
  ligne n'excuse rien (« illisible », FAIL ; ÉCART si le point est vert). De même une
  échéance à plus de **sept jours** du pré-check (`DUREE_MAX_EXCEPTION_J`), que le détail
  dit (#4477). Vaut aussi pour les points 5 et 22. Règle et cas : `juger_exception`
  (`scripts/lib/lib-precheck-exception.sh`, `--selftest`) — tout point qui mesure un
  fait daté peut l'appeler : le 9, le 5 (#3230) et le 22 (#4474).

- **Point 5 — une déconnexion qui dure se déclare de même** (#3230). Seule la
  fermeture (« Connection closed ») se déclare ; un conteneur arrêté ou un hôte muet
  gardent leur verdict. Le fait est la dernière **connexion** du conteneur actif
  (`docker logs -t`) : une reconnexion après la borne suivie d'une fermeture est un
  autre incident, FAIL. Aucune connexion dans un journal **lu** (`fait_lu`, marque
  `lu|`) vaut « rien depuis la borne » ; un journal illisible, INCONNU. Redevenu vert,
  le point dit l'exception « à retirer » (ÉCART), comme le 9.

- **Point 22 — un actif resté sans réplique se déclare de même** (#4474), et **seulement
  sur l'accord écrit de l'utilisateur** : c'est mettre en ligne sans nœud de secours capable
  de reprendre. Si l'actif tombe, le site reste coupé. Le remède est
  `reconstruire-replique.sh --oui` sur le standby ; l'exception n'attend que lui.

      22|#4468|<après la reprise>|<fin de la mise en ligne, post-check compris>|réplique à refaire

  Un seul état est couvert : actif primaire lisible, aucune réplique branchée, aucune base
  en marche sur le standby. Tout autre, **illisible compris**, est FAIL dès qu'une exception
  est déclarée. Le fait est le plus récent de deux : l'écriture de `.active` sur l'actif
  (changement de rôle, ou redémarrage du nœud) et l'arrêt de la base du standby (réplique
  refaite puis reperdue). Postérieur à la borne : FAIL. L'un des deux **non daté** — illisible,
  conteneur de la base supprimé ou jamais démarré — : FAIL « non vérifiable », une réplique
  refaite puis reperdue ayant pu emporter sa trace (aux points 5 et 9, le fait illisible
  reste INCONNU : il refuse la trace, mais le post-check en tolère un, #4475).
  `--post-mep` rejoue le point : une échéance trop courte arrête le conducteur sur un
  « post-check en échec » alors que la version est en ligne. Règle et cas :
  `scripts/lib/lib-precheck-replication.sh --selftest`.
