# api-scaffold — §9 — tests de l'API : ce que la suite pytest tient

Annexe de `SKILL.md`, chargée à la demande (#2910) : le sommaire est dans `SKILL.md`.
Les titres et numéros de section sont ceux de toujours : un renvoi se lit au sommaire.

## 9. Tests de l'API — ce que la suite tient

> 📖 `standards/05-tests-et-garde-fous.md`. Lancer : `cd api && pytest tests/ -q -n 8`, ou
> toute la suite comme la CI : `bash ../scripts/ci/mesure-postgresql.sh`.

- **Gabarits de courriel** : `test_email_templates.py` verrouille les variables Jinja2
  (`EXPECTED_VARS`, dans `tests/aides_contrats_email.py`). Changer les variables d'un gabarit
  (`seed.EMAIL_TEMPLATES`) = mettre à jour `EXPECTED_VARS` ET vérifier que le
  `send_email(code=...)` les fournit — sinon échec silencieux à l'envoi.
  `test_courriels_sans_jinja_residuel.py` rend chaque modèle (français et anglais) avec un
  contexte qui ouvre chaque boucle et chaque `{% if %}`, et refuse tout `{{`, `}}`, `{%`
  laissé dans le courriel : une f-string coupée dans le seed en écrivait (#3324). Une
  migration de corps déclare `REMPLACEMENTS_CORPS`, que `test_email_templates.py` compare au
  seed ; un `AVANT`/`APRES` local lui échappe.
- **Migrations** : `test_migrations.py` (head unique, base unique, révisions uniques).
- **Test d'une migration de données** : il s'écrit avec son lot (`charger_migration`,
  `jouer_pas`) et se retire au train suivant sa MEP — la migration ne se rejoue plus en
  production. 🔒 `test_migrations_livrees_sans_test.py` refuse un chargement d'une migration que
  l'avant-dernière étiquette `v*` porte ; un appel non résolu se déclare dans `EXCEPTIONS` (#3439).
  Le point 0i du pré-check joue la même règle sur la dernière, avant de publier (#3983).
- **Licences tierces** (#1542, #1543) : `scripts/ci/licences_tierces.py` juge chaque
  dépendance de `front/`, `whatsapp-bridge/` et `api/` contre une liste blanche. Une licence
  hors liste = une exception NOMMÉE avec son motif dans `scripts/ci/licences_politique.py`
  (une exception qui ne sert plus fait échouer) ; `--ecrire` régénère
  `docs/licences-tierces.md`. Un contenu repris d'un tiers se déclare dans `CONTENUS_TIERS` et
  `REUSE.toml` (`contenus_tiers.py`). Ce que pip ne voit pas (paquet Debian d'une image, roue
  qui embarque un binaire interdit — `pillow-heif` porte x265, GPLv2, #2389) :
  `BIBLIOTHEQUES_SYSTEME`, `INTERDITS_DANS_LES_IMAGES`, `ROUES_A_COMPILER`, confrontés aux
  Dockerfile par `licences_image.py` ; l'image construite : `api/scripts/verifier_heif.py`.
- **Un test qui lit le dépôt est un balayage** (#3172) : le conftest le marque `balayage`
  d'après ce qu'il MENTIONNE, de proche en proche entre les modules des tests (`aides_balayages`,
  #4003) — `ast.parse`, `glob`, la lecture d'un chemin ancré à `__file__` ou `racine_depot()` —,
  et `scripts/ci/balayages.sh` le joue SANS base, au poste, dans la phase rapide du rejeu. Une
  aide neuve n'a rien à déclarer. La base se déduit de même : dans un fichier dont un test la
  prend, seuls ceux qui lisent le dépôt sans elle sont joués là. Ce que la déduction ne voit pas
  (le pas échoue en le disant) : `@pytest.mark.avec_base` sur le test (🔒 `test_balayages.py`).
  Au poste, ce pas joue AUSSI les tests que rien ne mène à la base (`aides_sans_base`, #4214) :
  une règle pure écrite sans moteur est jugée avant l'envoi. Rien à déclarer — un test qui
  demande la base par un détour est rendu à la suite, et une mesure de durée reste à la CI.
  Joué par ce seul pas en CI : la suite du même job l'exclut (`BALAYAGES_DEJA_JOUES`), et sa
  base n'est pas remise à neuf pour lui (#3461, 🔒 `test_suite_postgresql_une_fois.py`).
  Un balayage qui descend dans tout un arbre (consignes, documents, scripts) lit la portée de
  git, `conftest.fichiers_versionnes` — jamais un `rglob` qui part de la racine ou de
  `.claude/` : au poste, `.claude/worktrees/` porte les copies des autres sessions (#2939,
  #3241). Le dépôt d'essai qui le prouve : `conftest.depot_avec_une_copie_de_session`.
  `git ls-files` ne s'écrit que dans `conftest` (`fichiers_versionnes`, `index_versionne` pour
  le mode suivi) : écrit dans un test, il échappait au marqueur, et le rejeu ne le jouait pas
  (#3284, 🔒 « portée de git lue à la main », `test_aides_de_tests_source_unique.py`). Les
  outils de `scripts/ci` ont leur propre porte, `scans_fichiers.fichiers_versionnes` (#3287).
- **Le code de test ne se recopie pas** (#1495) : les aides et ce qu'elles remplacent dans
  `MOTIFS` de `test_aides_de_tests_source_unique.py`. Une aide partagée vit dans un
  `tests/aides_*.py`, jamais dans un fichier de tests ; seuls `test_*.py`, `aides_*.py` et
  `conftest` vivent dans `tests/` (`test_nommage_modules_de_tests.py`). Un balayage de `app/`
  ou d'un sous-dossier — `rglob` ou `glob`, motif nu ou à préfixe — passe par
  `aides_sources.modules_app(sous_dossier, minimum=, motif=, recursif=)`, qui porte le cas zéro
  (#3438). Une
  `Session(moteur_de_test())` jamais fermée, un patrimoine vidé à la main sont refusés.
  Au-delà des motifs, deux fonctions ou classes de niveau module au corps identique dans deux
  fichiers de `tests/` échouent — empreinte d'AST aux noms locaux près (`aides_empreintes`),
  docstring retirée, dès trois instructions, deux pour une fixture ou une classe
  (`COPIES_ADMISES`, liste qui ne fait que baisser, #2950, #3440). Une fixture partagée vit dans
  l'aide de son domaine et s'importe par son nom (`from tests.aides_http import moteur_fixture  #
  noqa: F401`) ; le faux client httpx et sa réponse : `aides_httpx` (#3441).
- **Une donnée d'essai au hasard ne porte aucun chiffre** (#4206) : adresse, numéro, titre
  prennent `aides_hasard.marque_unique(n)` (des consonnes), jamais `uuid4().hex[:n]` — un
  `resident-41290245@…` contenait le « 902 » qu'un test exigeait absent du document
  (🔒 motif de `test_aides_de_tests_source_unique.py`).
- **Un corps ne se lit pas sans son statut** (#3313) : `len(c.get(…).json())`, `assert
  c.get(…).json()`, `not in` et `!=` sur un corps passent sur un refus (un dict non vide).
  Garder la réponse, exiger `status_code`, puis lire le corps (🔒
  `test_corps_lu_avec_son_statut.py`).
- **Aucun état mutable de module de plus** (#1743) : `test_etat_module_par_copropriete.py`
  (conteneur modifié depuis une fonction, `global`, `@lru_cache`) ; un état neuf va en base,
  ou dans `DU_PROCESSUS` avec sa raison ; un état de copropriété passe par `contexte.etat(nom)`,
  la seule porte (`PAR_COPROPRIETE`).
- **La suite passe sur PostgreSQL** (#1747, check requis) : un schéma neuf par test sur le
  PostgreSQL de `TESTS_BASE_URL` (`tests/aides_base`). En parallèle et dans un ordre tiré au
  sort (#2223) : `pytest -n` (`--dist load`, `scripts/ci/mesure-postgresql.sh` ; workers
  `PYTEST_WORKERS` sinon `workers_suite`) et pytest-randomly, dont la graine se rejoue
  (`PYTEST_GRAINE=<n>`). En `load`, les tests d'un même fichier se répartissent entre
  workers : rejouer un ordre demande la même graine ET le même nombre de workers — et, pour
  un rouge de la CI, la même tranche (`PYTEST_TRANCHE=2/5`, écrite au résumé du job). La CI
  coupe la suite en tranches, par fichier pesé à sa durée (`tests/aides_tranche`, #4063 ; coûts refaits
  par `scripts/ci/durees_tranches.py` quand le verdict le demande) ; le job au nom requis
  les juge et refuse un test absent ou joué deux fois (🔒 `test_tranches_pytest.py`). Chaque
  worker pose son schéma (`tests/aides_processus`), chaque fichier le trouve neuf
  (`aides_purge.remettre_a_neuf`), tables posées : aucun `create_all(engine)` dans un test ni une
  fixture (#3442). Les schémas jetables portent heure et créateur ; la suite
  retire ceux d'un créateur mort ou de plus de 6 h (`dialecte.schemas_jetables_a_retirer`,
  #2399). Base injoignable : `SERVEUR_INJOIGNABLE`.
- **Verrous** (#2279) : aucune transaction de la suite ne tient plus de verrous qu'un worker
  n'en a. Pose des tables en AUTOCOMMIT (`aides_base.creer_les_tables`), retrait par lots de
  `dialecte.TABLES_PAR_LOT` (`instructions_de_retrait`) — jamais `create_all` sur un schéma
  jetable ni `DROP SCHEMA` en direct. 🔒 `test_verrous_par_transaction.py`.
- **La langue du moteur vit dans `app/dialecte.py`** (intégrité, compactage, `dialecte.jour`,
  `dialecte.mois`, base jetable). Une base neuve reçoit le schéma courant d'un coup, marqué à
  la tête (`utils/schema_initial`, appelé par `start.sh`).
- `test_routeurs_nommes_par_un_test.py` : un routeur qu'aucun test ne nomme est refusé (#1569).
  « Nommé » veut dire l'import du module, son chemin `routers/…` ou l'une de ses URL montées
  écrite comme chaîne — jamais le seul nom de fichier, qu'un homonyme couvrait (#2914). Portée :
  les modules qui portent une route montée.
- **Un module s'importe seul** (#2241) : `test_imports_sans_cycle.py` ; un cycle se coupe par
  un import dans la fonction qui s'en sert.
- **La base hors de la boucle d'événements** (#3481) : `aides_boucle.sql_sur_la_boucle()`
  relève les instructions émises dans le fil de la boucle (tous les moteurs), `exiger_aucune`
  les refuse, `jouer_hors_boucle(coroutine)` joue une coroutine et refuse de même. Une
  coroutine neuve qui attend et touche la base s'éprouve ainsi — `test_base_hors_boucle.py`,
  ou le fichier de son domaine. Un contrôle qui suit les appels d'une fonction suit aussi
  `run_in_threadpool(f, …)` (`aides_ast.cible_deleguee`).
- **Aucune requête ne touche la base dans le fil de la boucle** (#3897) :
  `aides_boucle.rien_sur_la_boucle`, fixture de TOUTE la suite (importée par le conftest),
  fait échouer le test dont une requête servie a, dans ce fil, pris une connexion, émis
  une instruction ou consulté une valeur de `cache_relu` — que le cache soit frais ou non,
  le pool libre ou non : le défaut du 22/12/2026 ne lisait la base qu'une fois toutes les
  trente secondes. Le message nomme les appels fautifs. Un test qui PROVOQUE la faute (le
  témoin du garde-fou, les portes elles-mêmes) la reçoit par `fautes_attendues()`, ou
  joue son geste par `au_fil_de_la_boucle(geste)`. `test_rien_sur_la_boucle.py` (le
  garde-fou voit le défaut remis, vingt requêtes d'un coup sur le vrai pool),
  `test_reserve_bornee.py`, `test_cache_relu.py`.
- **Un hôte ne se cherche pas dans une chaîne** (#4118) : `assert "hote.exemple.test" in texte` lève
  l'alerte CodeQL `py/incomplete-url-substring-sanitization`, et « CodeQL avant dev » refuse la PR,
  même dans un test. Comparer à l'adresse entière, construite depuis la constante du code, ou à
  l'hôte lu par `urlsplit`.
- **Une durée ne se compare pas à quelques secondes** (#4091) : le ramasse-miettes d'une suite
  entière arrête le processus près d'une seconde, davantage sur un runner. `tests/aides_durees`
  porte les deux mesures qui n'accusent pas la machine : `boucle_ecoutee()` (l'arrêt NET de la
  boucle, un fil témoin battant à côté) et `exiger_lineaire(geste, n)` (la croissance du coût,
  en temps de calcul, par fenêtres de même durée : un geste court tient dans un répit où le long
  ne tient pas, #4282). Attendre un fait — un `Event`, une ligne de journal — vaut mieux encore.
  🔒 `test_durees_absolues.py` refuse un maximum de moins de cinq secondes, ou illisible.
- **Clones** (#1564) : `scripts/ci/clones_python.py` (jscpd épinglé) échoue dans les
  deux sens — un clone ajouté, ou un retiré sans baisser son plafond (`PLAFONDS`, un par
  dossier, lu dans son langage : `api/app`, `api/tests` depuis #3462 — une mise en place
  recopiée va dans une aide `aides_<domaine>` —, `front/scripts` et `front/e2e` depuis #3450). La version de jscpd change le compte (5.4.4 en voit plus que 5.4.3 sur le même arbre, #3820) : le plafond est celui de la version épinglée, et une montée de l'outil le recale dans son propre lot, après avoir factorisé ce qu'elle révèle. Sous jscpd,
  `test_copies_de_code_api.py` (#2949) : une phrase de plus de 25 caractères écrite dans deux
  modules de `app/` est une règle recopiée — une constante au module de la notion, sa porte dans
  `MESSAGES` de `test_messages_source_unique.py` —, sinon une homonymie déclarée avec sa raison
  (`HOMONYMES`, qui ne fait que baisser) ; deux fonctions au corps identique aux noms locaux
  près (`aides_empreintes.empreinte_normalisee`), même dans un seul module, dès trois
  instructions ou `NOEUDS_MIN` nœuds, échouent — un jumeau voulu se déclare dans
  `COPIES_ADMISES` avec sa raison (#3435). Côté front, `npm run lint:fonctions-jumelles` en fait
  autant sur `front/src`, toute variable renommée, dès `SEUIL` nœuds, sous un `PLAFOND` qui
  échoue dans les deux sens ; un groupe voulu se déclare dans `EXCEPTIONS` (#3588).
- **Une clé étrangère filtrée porte un index** (#3430) : `test_index_cles_etrangeres.py` — `INDEXEES`
  aux modèles, `PLAFOND` décroissant des clés sans index, et une base d'avant 0362 migrée reçoit
  exactement les index des modèles (deux sens).
- **Juger un fichier servi coûte un nombre fixe de requêtes** (#3429) : `test_requetes_fichier_servi.py`
  — le même compte quand `PORTEURS` triple, sous `PLAFOND` ; les citations de toutes les tables en
  une requête (`visibility/fichiers._citations`), la première ligne lisible arrête.
- **`config_site` se lit par ses clés** (#3436) : `test_config_site_lue_par_cles.py` refuse
  `select(ConfigSite)` sans `.where` hors `ENTIERES`, et compare `GET /config` à une lecture de la
  table entière.
- **Une liste ne lit pas une table par élément** (#1838, #3431) : `test_requetes_listes_affaires.py`
  (`/tickets`, `/flux` selon les affaires) et `test_requetes_listes_communaute.py` (`LISTES` :
  idées, annonces, fil selon sondages, idées et annonces, commandes de badges) exigent le même
  compte de requêtes pour 5 et 40 éléments. Le compteur : `aides_requetes`.
- **Une requête qui dit une notion s'écrit une fois** (#3432) : `test_requetes_recopiees.py`
  efface noms locaux et littéraux de chaque `select(Modele)…where(…)` d'`app/` ; une forme écrite
  trois fois dans deux modules échoue — une fonction la porte, rangée avec son modèle ou son
  utilitaire (`evolutions.fil_de`, `lots_rattaches.lien_compte_lot`, `comptes.comptes_ouverts`,
  `config_site.lire_cles`…) —, sinon elle se déclare dans `REQUETES_ADMISES`, avec sa raison.
- **Un nom que rien n'appelle se retire** (#3434) : `test_noms_morts.py` refuse un nom de module
  d'`app/` référencé nulle part (ni `app/`, ni tests, ni scripts), et une FONCTION que seuls les
  tests appellent — sa règle se branche là où elle est réécrite, ou se retire avec son test ;
  une exception se déclare avec sa raison (`MORTS_ADMIS`, `LUS_PAR_LES_TESTS`), vérifiée dans
  les deux sens.
- Un contrôle front « une notion, une source » s'écrit sur `front/scripts/lib-source-unique.mjs`
  (cas zéro, témoin, exceptions déclarées, une racine vide = INCONNU) (#779, #3449).
- Tout `check-*.mjs` du front (`npm run lint:ci`, #3448 #3452) : lancé par une étape vivante de
  `ci.yml` (`npm run <nom>`) ; son `--selftest`, sur `lib-autotest.mjs`, prouve un refus et
  une acceptation, et s'enchaîne dans le script npm — sauf s'il rejoue sa table de cas à
  chaque passe (`EPREUVE_A_CHAQUE_PASSE`, `check-ci-complete.regles.mjs`). Un
  contrôle lit ses fichiers par `fichiersSources` (`lib-source-unique.mjs`), jamais par un parcours
  à lui (`readdirSync`, `globSync`, `opendirSync`) hors des `lib-*.mjs` : `npm run lint:parcours-maison` le refuse et nomme
  les parcours restants (`PARCOURS_A_MIGRER`, une liste qui ne fait que baisser, #3450). Il a
  un plancher (`plancherAtteint`) : `npm run lint:sources-vides` le rejoue sur un `src/` vide
  et refuse qu'il conclue (#3449).
- Un test sauté sur le poste (`@besoin_weasyprint`) est NOMMÉ par le rejeu (#1734) : seule la
  CI de la PR le joue.
