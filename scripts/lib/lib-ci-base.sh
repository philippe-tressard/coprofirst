#!/bin/bash
# =============================================================================
#  lib-ci-base.sh — La base PostgreSQL des TESTS, vue par le rejeu de la CI
#
#  Module SOURCÉ par `lib-ci-replay.sh`, jamais exécuté (pas de bit x). Ses cas
#  d'autotest (`ci_base_cas`) tournent dans `rejouer-ci.sh --selftest`, avec le
#  `t` de `ci_replay_selftest`.
#
#  La suite pytest exige un serveur PostgreSQL (`TESTS_BASE_URL`,
#  `tests/aides_base`) : la CI GitHub l'obtient d'un conteneur de service, le
#  poste d'un PostgreSQL 17 natif (base `essai`, rôle `essai`). Le rejeu pose
#  l'adresse du poste quand personne ne l'a posée, et SONDE le serveur avant
#  l'étape : un serveur arrêté ferait échouer chaque test sur une connexion
#  refusée — un FAIL qui ne dit rien du lot. Il rend alors INCONNU, avec la
#  commande qui répare, jamais OK.
#  Fonctions pures : texte en entrée, texte en sortie.
# =============================================================================

#: L'adresse de la base des tests sur le poste — celle de la CI, à l'hôte près.
CI_BASE_TESTS_DEFAUT="postgresql+psycopg://essai:essai@127.0.0.1:5432/essai"

#: Ce qui répare le cas le plus courant : le service Windows arrêté.
CI_BASE_TESTS_REPARER="net start postgresql-17 (invite en administrateur) — base « essai », rôle « essai »"

#  Une étape LANCE-t-elle pytest ? `pytest …` ou `python -m pytest …` en tête
#  de commande ; jamais un commentaire, jamais l'installation (`pip install
#  pytest`, qui n'est d'ailleurs jamais rejouée). (PURE) Corps sur stdin → oui | non
ci_lance_pytest() {
  #  …ou par son lanceur, `mesure-postgresql.sh` (#2223) : la commande de ci.yml
  #  depuis le 24/10, que ce motif ne voyait plus (#2270).
  #  Son `--selftest` ne lance rien : retiré avant de juger (#4029).
  local _corps; _corps=$(grep -v '^[[:space:]]*#' \
    | sed -E 's#/mesure-postgresql\.sh[[:space:]]+--selftest([[:space:];&|)]|$)#/\1#g' || true)
  grep -Eq '(^|[;&|(]|then|do)[[:space:]]*((python[0-9.]*[[:space:]]+-m[[:space:]]+)?pytest([[:space:]]|$)|bash[[:space:]]+[^[:space:]]*/mesure-postgresql\.sh)' <<<"$_corps" \
    && echo oui || echo non
}

#  Ce que la sonde a répondu → "" (mesurable) | motif d'INCONNU. (PURE)
#    ok · « injoignable : <raison> » · « psycopg absent » · vide (python muet)
ci_base_tests_etat() {
  case "${1:-}" in
    ok)             echo "" ;;
    injoignable*)   echo "base des tests ${1} · réparer : $CI_BASE_TESTS_REPARER" ;;
    "psycopg absent") echo "base des tests non sondée : psycopg absent du poste (pip install -r api/requirements-dev.txt)" ;;
    *)              echo "base des tests non sondée : python muet" ;;
  esac
}

#  La sonde : une connexion réelle à `TESTS_BASE_URL`, bornée à 5 s. Sa sortie
#  est la seule entrée de `ci_base_tests_etat`. Python est un binaire Windows
#  sur le poste : le retour chariot de sa sortie est retiré.
ci_sonder_base_tests() {
  python - "${TESTS_BASE_URL:-}" 2>/dev/null <<'PYTHON' | tr -d '\r' | tail -1
import sys
try:
    import psycopg
except ImportError:
    print("psycopg absent")
    sys.exit(0)
url = sys.argv[1].replace("postgresql+psycopg://", "postgresql://", 1)
try:
    psycopg.connect(url, connect_timeout=5).close()
except Exception as erreur:
    raison = (str(erreur).strip().splitlines() or ["sans message"])[0][:160]
    print("injoignable : " + raison)
    sys.exit(0)
print("ok")
PYTHON
}

# ── Le CATALOGUE de la base des tests (#2399) ───────────────────────────────
#  Le 31/10/2026, deux suites pytest ont gelé au-delà de 45 min au lieu de 686 s :
#  les suites coupées avaient laissé 140 schémas jetables (52 000 relations), et
#  `pg_attribute` pesait 7,6 Go dont 31,9 M de tuples morts. Chaque DDL d'un worker
#  payait le catalogue : un DDL témoin prenait 396 ms, un `CREATE TABLE` sous
#  12 workers 5 à 6 s. Rien ne le disait — la CI GitHub, base neuve à chaque
#  passage, ne le voit jamais. Le pré-vol MESURE donc le catalogue après la purge
#  des schémas abandonnés, et le compacte d'office au-delà d'un seuil (le rôle des
#  tests est superutilisateur).
#
#  À CHAQUE rejeu qui joint la base, que pytest soit joué ici ou confié à la CI
#  (#4488) : réservé à pytest, l'entretien ne tournait plus, les suites lancées à la
#  main gonflaient le catalogue, et la base a rempli le disque (28 Go, 01/01/2027).
#  Seul un rejeu qui joue pytest en est REFUSÉ ; les autres le disent et continuent.

#: Les tables du catalogue que les schémas jetables gonflent — mesurées ET compactées :
#: ce que créer puis retirer un schéma y écrit (colonnes, types, clés, déclencheurs,
#: défauts, énumérations, séquences, dépendances — `pg_shdepend` est commun à l'instance).
CI_CATALOGUE_TABLES="pg_attribute pg_class pg_type pg_depend pg_index pg_constraint pg_trigger pg_attrdef pg_enum pg_sequence pg_shdepend pg_namespace"
#: Seuils. Sain le 31/10/2026 : témoin 3 à 16 ms, 22 000 relations, quelques centaines
#: d'octets par ligne vivante après compactage ; gonflé : 396 ms et 22 Ko par ligne.
CI_CATALOGUE_TEMOIN_MS=150        # DDL témoin, meilleur de trois essais
CI_CATALOGUE_MORTS_PCT=20         # tuples morts / (vivants + morts), statistiques du serveur
CI_CATALOGUE_OCTETS_LIGNE=2000    # place des tables (index compris) par ligne vivante : le
                                  # gonflement qu'un VACUUM ordinaire laisse, morts remis à 0
CI_CATALOGUE_RELATIONS=30000      # au-delà, après la purge : des schémas TENUS, que compacter ne retire pas

#: Ce qui répare à la main, hors de tout rejeu.
CI_CATALOGUE_REPARER="psql -h 127.0.0.1 -U essai -d essai -c \"VACUUM (FULL, ANALYZE) $(printf 'pg_catalog.%s, ' $CI_CATALOGUE_TABLES | sed 's/, $//')\""

#  Le verdict, de la sonde. (PURE)
#    $1 = sonde : « relations=N jetables=N morts=P octets=N temoin=N » | « illisible : … » | vide
#    $2 = oui si le catalogue vient d'être compacté
#    → "" (sain) | "COMPACTER <motifs>" | "REFUS <motif>"
ci_catalogue_verdict() {
  local s="${1:-}" cle val r="" j="" m="" o="" t="" motifs=""
  case "$s" in
    relations=*) ;;
    illisible*) echo "REFUS catalogue de la base des tests ${s} — INCONNU, jamais OK"; return ;;
    *) echo "REFUS catalogue de la base des tests non mesuré (sonde muette) — INCONNU, jamais OK"; return ;;
  esac
  for cle in $s; do
    val=${cle#*=}
    case "$val" in ''|*[!0-9]*) echo "REFUS catalogue de la base des tests illisible ($s) — INCONNU, jamais OK"; return ;; esac
    case "${cle%%=*}" in relations) r=$val ;; jetables) j=$val ;; morts) m=$val ;; octets) o=$val ;; temoin) t=$val ;; esac
  done
  [ -n "$r" ] && [ -n "$j" ] && [ -n "$m" ] && [ -n "$o" ] && [ -n "$t" ] \
    || { echo "REFUS catalogue de la base des tests incomplet ($s) — INCONNU, jamais OK"; return; }
  if [ "$r" -ge "$CI_CATALOGUE_RELATIONS" ]; then
    echo "REFUS $r relations au catalogue (seuil $CI_CATALOGUE_RELATIONS), $j schémas jetables gardés par la purge (créateur vivant ou connexion ouverte) · attendre la fin de leur suite, ou l'arrêter — puis relancer"
    return
  fi
  [ "$t" -ge "$CI_CATALOGUE_TEMOIN_MS" ] && motifs+=", DDL témoin ${t} ms (seuil $CI_CATALOGUE_TEMOIN_MS)"
  [ "$m" -ge "$CI_CATALOGUE_MORTS_PCT" ] && motifs+=", ${m} % de tuples morts (seuil $CI_CATALOGUE_MORTS_PCT)"
  [ "$o" -ge "$CI_CATALOGUE_OCTETS_LIGNE" ] && motifs+=", ${o} octets par ligne vivante (seuil $CI_CATALOGUE_OCTETS_LIGNE)"
  if [ -z "$motifs" ]; then echo ""
  elif [ "${2:-non}" = oui ]; then
    echo "REFUS catalogue encore gonflé après compactage (${motifs#, }) · réparer, hors de tout rejeu : $CI_CATALOGUE_REPARER"
  else
    echo "COMPACTER ${motifs#, }"
  fi
}

#  La sonde : nombre de relations et de schémas jetables, part de tuples morts et
#  place par ligne vivante des tables du catalogue, DDL témoin (meilleur de trois,
#  dans une transaction ANNULÉE : interrompu, il ne laisse rien). Lecture seule — sauf, sur une
#  base neuve sans statistiques, l'ANALYZE du catalogue qui les pose (#2419).
ci_sonder_catalogue() {
  # shellcheck disable=SC2086  # la liste des tables, mot par mot
  python - "${TESTS_BASE_URL:-}" $CI_CATALOGUE_TABLES 2>/dev/null <<'PYTHON' | tr -d '\r' | tail -1
import sys, time
try:
    import psycopg
    url = sys.argv[1].replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url, connect_timeout=5, autocommit=True) as c:
        c.execute("SET statement_timeout = '60s'")
        relations, jetables = c.execute(
            "SELECT (SELECT count(*) FROM pg_class),"
            " (SELECT count(*) FROM pg_namespace WHERE nspname ~ '^t_[0-9]{14}_[0-9a-f]{12}$')"
        ).fetchone()
        stats = (
            "SELECT sum(n_live_tup), sum(n_dead_tup), sum(pg_total_relation_size(relid)), count(*)"
            " FROM pg_stat_sys_tables WHERE schemaname = 'pg_catalog' AND relname = ANY(%s)"
        )
        vivants, morts, octets, lues = c.execute(stats, (sys.argv[2:],)).fetchone()
        if lues == len(sys.argv[2:]) and not vivants:
            # Base neuve (poste neuf, #2419) : aucune statistique encore, rien de mesuré.
            # ANALYZE ne pose que les statistiques ; les noms viennent de CI_CATALOGUE_TABLES.
            c.execute("ANALYZE " + ", ".join(f"pg_catalog.{t}" for t in sys.argv[2:]))
            vivants, morts, octets, lues = c.execute(stats, (sys.argv[2:],)).fetchone()
        if lues != len(sys.argv[2:]) or not vivants:
            raise RuntimeError(f"statistiques du catalogue incomplètes ({lues} table(s) lue(s))")
        essais = []
        for _ in range(3):
            debut = time.perf_counter()
            with c.transaction(force_rollback=True):
                c.execute("CREATE SCHEMA prevol_temoin")
                c.execute("CREATE TABLE prevol_temoin.t (id int PRIMARY KEY, x text)")
                c.execute("DROP SCHEMA prevol_temoin CASCADE")
            essais.append(time.perf_counter() - debut)
    print(f"relations={relations} jetables={jetables} morts={100 * morts // (vivants + morts)}"
          f" octets={octets // vivants} temoin={round(min(essais) * 1000)}")
except Exception as erreur:
    print("illisible : " + (str(erreur).strip().splitlines() or ["sans message"])[0][:160])
PYTHON
}

#  Qui d'autre est connecté ? Toute l'instance : `pg_shdepend` y est commun. Lecture seule.
#    → « libre » | « occupée <N> connexion(s) … » | « illisible : … »
ci_sonder_connexions() {
  python - "${TESTS_BASE_URL:-}" 2>/dev/null <<'PYTHON' | tr -d '\r' | tail -1
import sys
try:
    import psycopg
    url = sys.argv[1].replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url, connect_timeout=5) as c:
        nombre, noms = c.execute(
            "SELECT count(*), string_agg(DISTINCT datname || ':' || application_name, ', ')"
            " FROM pg_stat_activity WHERE backend_type = 'client backend'"
            " AND pid <> pg_backend_pid()"
        ).fetchone()
    print(f"occupée {nombre} connexion(s) d'autrui ({(noms or '')[:120]})" if nombre else "libre")
except Exception as erreur:
    print("illisible : " + (str(erreur).strip().splitlines() or ["sans message"])[0][:160])
PYTHON
}

#  Ce que la sonde a répondu → "" (on peut toucher à la base) | motif qui l'interdit. (PURE)
ci_connexions_etat() {
  case "${1:-}" in
    libre)       echo "" ;;
    occupée*)    echo "une autre suite est connectée : ${1#occupée }" ;;
    illisible*)  echo "connexions non lues (INCONNU) ${1}" ;;
    *)           echo "connexions non lues (INCONNU), sonde muette" ;;
  esac
}

#  Le geste : compacter les tables du catalogue, UNE à UNE, de la plus petite à la plus
#  grosse — chacune rend sa place au disque avant la suivante, qui en a besoin pour se
#  réécrire (#4488). Superutilisateur ; verrou exclusif sur la table le temps de son
#  compactage. Borné : 30 s d'attente de verrou, 5 min en tout.
#    → « ok » | « échec : <raison> »
ci_compacter_catalogue() {
  # shellcheck disable=SC2086  # la liste des tables, mot par mot
  timeout 300 python - "${TESTS_BASE_URL:-}" $CI_CATALOGUE_TABLES 2>/dev/null <<'PYTHON' | tr -d '\r' | tail -1
import re, sys
try:
    import psycopg
    tables = [t for t in sys.argv[2:] if re.fullmatch(r"pg_[a-z_]+", t)]
    url = sys.argv[1].replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url, connect_timeout=5, autocommit=True) as c:
        c.execute("SET lock_timeout = '30s'")
        tailles = c.execute(
            "SELECT t, pg_total_relation_size(('pg_catalog.' || t)::regclass)"
            " FROM unnest(%s::text[]) AS t",
            (tables,),
        ).fetchall()
        for table, _ in sorted(tailles, key=lambda ligne: ligne[1]):
            c.execute(f"VACUUM (FULL, ANALYZE) pg_catalog.{table}")
    print("ok")
except Exception as erreur:
    print("échec : " + (str(erreur).strip().splitlines() or ["sans message"])[0][:160])
PYTHON
}

#  Mesurer, compacter d'office si rien ne l'interdit, remesurer. Un motif de refus
#  s'écrit dans $4, un catalogue sain dans le fichier des faits.
#    $1 = rép · $2 = fichier `env` · $3 = motif qui interdit le geste, ou vide
ci_catalogue_prevol() {        # … · $4 = refus · $5 = faits
  local rep="$1" env="$2" interdit="$3" mesure verdict geste t0 compacte=""
  mesure=$(ci_dans_etape "$rep" "$env" ci_sonder_catalogue)
  verdict=$(ci_catalogue_verdict "$mesure" non)
  if [ -n "$interdit" ]; then
    case "$verdict" in
      COMPACTER*) verdict="catalogue gonflé (${verdict#COMPACTER }), non compacté : $interdit · attendre la fin, puis relancer" ;;
      REFUS*)     verdict="$verdict (rien purgé : $interdit)" ;;
    esac
  elif [ "${verdict%% *}" = COMPACTER ]; then
    echo "· catalogue de la base des tests : ${verdict#COMPACTER } — compactage d'office (#2399)"
    t0=$EPOCHSECONDS
    geste=$(ci_dans_etape "$rep" "$env" ci_compacter_catalogue)
    mesure=$(ci_dans_etape "$rep" "$env" ci_sonder_catalogue)
    verdict=$(ci_catalogue_verdict "$mesure" oui)
    #  Un compactage manqué ne refuse que si le catalogue reste gonflé — et le dit.
    [ "$geste" = ok ] || [ -z "$verdict" ] || verdict="$verdict · compactage : ${geste:-muet}"
    compacte=", compacté en $(( EPOCHSECONDS - t0 )) s"
  fi
  if [ -n "$verdict" ]; then echo "${verdict#REFUS }" >> "$4"
  else echo "catalogue sain (${mesure// /, }$compacte)" >> "$5"; fi
}

#  L'ENTRETIEN de la base au pré-vol : purge des schémas abandonnés puis catalogue, et
#  ni l'un ni l'autre tant qu'une autre suite est connectée.
#    $1 = rép · $2 = fichier `env` · $3 = verdict de `ci_base_tests_etat` · $4 = refus · $5 = faits
ci_base_entretenir() {
  if [ -n "$3" ]; then echo "ni purge ni compactage (INCONNU) : $3" >> "$4"; return; fi
  local interdit
  interdit=$(ci_connexions_etat "$(ci_dans_etape "$1" "$2" ci_sonder_connexions)")
  if [ -n "$interdit" ]; then echo "· base des tests : ni purge ni compactage — $interdit"
  else ci_gel_schemas_purger "$RACINE"; fi
  ci_catalogue_prevol "$1" "$2" "$interdit" "$4" "$5"
}

# ── L'entretien, éprouvé par le PRÉ-VOL entier (#4488) ──────────────────────
#  `ci_prevol` et les sondes réelles, sur un faux `psycopg` placé devant le vrai
#  (`PYTHONPATH`) : aucun serveur n'est joint, chaque geste s'écrit dans un journal.
#    $1 = genre de l'étape pytest (CONFIEE | CONTROLE) ; FAUX_PG_AUTRES (connexions
#    d'autrui), FAUX_PG_INJOIGNABLE → journal des gestes, sortie, puis « rc=N »
ci_entretien_essai() {
  local bac; bac=$(mktemp -d) || return 1
  mkdir -p "$bac/faux" "$bac/tmp" "$bac/e/0001"
  cat > "$bac/faux/psycopg.py" <<'PYTHON'
import contextlib, os

TABLES = os.environ["FAUX_PG_TABLES"].split()


def _journal():
    try:
        with open(os.environ["FAUX_PG_JOURNAL"], encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


class _Lignes(list):
    def fetchone(self):
        return self[0]

    def fetchall(self):
        return self


class _Connexion:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def close(self):
        pass

    def transaction(self, **_):
        return contextlib.nullcontext()

    def execute(self, requete, parametres=None):
        if requete.startswith("VACUUM"):
            with open(os.environ["FAUX_PG_JOURNAL"], "a", encoding="utf-8") as f:
                f.write(requete + "\n")
        elif "pg_stat_activity" in requete:
            autres = int(os.environ.get("FAUX_PG_AUTRES") or 0)
            return _Lignes([(autres, "essai:t_autre" if autres else None)])
        elif "pg_stat_sys_tables" in requete:
            octets = 300_000 if "VACUUM" in _journal() else 9_000_000
            return _Lignes([(1000, 0, octets, len(parametres[0]))])
        elif "pg_total_relation_size" in requete:
            # La première de la liste est la plus grosse : l'ordre attendu est l'inverse.
            return _Lignes([(t, len(TABLES) - TABLES.index(t)) for t in parametres[0]])
        elif "pg_namespace" in requete:
            return _Lignes([(6000, 0)])
        return _Lignes([])


def connect(url, **_):
    if os.environ.get("FAUX_PG_INJOIGNABLE"):
        raise OSError("connection refused")
    return _Connexion()
PYTHON
  printf 'test' > "$bac/e/0001/job"; echo "$1" > "$bac/e/0001/genre"; : > "$bac/e/0001/rep"; : > "$bac/e/0001/env"
  echo 'pytest tests/ -q' > "$bac/e/0001/corps"
  (
    # shellcheck source=lib-ci-execution.sh
    . "$(dirname "${BASH_SOURCE[0]}")/lib-ci-execution.sh"
    export PYTHONPATH="$bac/faux" FAUX_PG_JOURNAL="$bac/journal" FAUX_PG_TABLES="$CI_CATALOGUE_TABLES"
    export TESTS_BASE_URL="postgresql+psycopg://essai@base.invalid/essai"
    unset VIRTUAL_ENV
    TMP="$bac/tmp" RACINE="$bac" FILTRE=essai
    ci_orphelins_traiter() { :; }
    ci_gel_schemas_purger() { echo purge >> "$FAUX_PG_JOURNAL"; }
    ci_prevol "$bac/e" 2>&1; echo "rc=$?"
  ) > "$bac/sortie"
  sed -n 's/^VACUUM (FULL, ANALYZE) pg_catalog\./vacuum /p; /^purge$/p' "$bac/journal" 2>/dev/null
  cat "$bac/sortie"
  rm -rf "$bac"
}

ci_entretien_cas() {
  local s attendu
  gestes() { grep -E '^(purge$|vacuum )' <<<"$1" | paste -sd, -; }
  #  🔴 LE cas de #4488 : pytest confié à la CI, catalogue gonflé — il se compacte
  #  quand même, table par table, de la plus petite à la plus grosse.
  s=$(ci_entretien_essai CONFIEE)
  #  Le faux serveur pèse la liste à l'envers : l'ordre attendu est la liste retournée.
  attendu=$(tr ' ' '\n' <<<"$CI_CATALOGUE_TABLES" | sed '1!G;h;$!d' | sed 's/^/vacuum /' | paste -sd, -)
  t "entretien — pytest confié, catalogue gonflé : purgé puis compacté, petite d'abord" \
    "$(gestes "$s")" "purge,$attendu"
  t "entretien — pytest confié : le rejeu n'est pas refusé" "$(grep '^rc=' <<<"$s")" "rc=0"
  s=$(FAUX_PG_AUTRES=2 ci_entretien_essai CONFIEE)
  t "entretien — une autre suite connectée : ni purge ni compactage" "$(gestes "$s")" ""
  t "entretien — et c'est dit, sans refus" \
    "$(grep -q '2 connexion(s) d.autrui' <<<"$s" && grep '^rc=' <<<"$s")" "rc=0"
  s=$(FAUX_PG_AUTRES=2 ci_entretien_essai CONTROLE)
  t "entretien — pytest joué ici, autre suite, catalogue gonflé : rien touché, refus" \
    "$(gestes "$s")|$(grep -c '\[test\] catalogue gonflé.*non compacté' <<<"$s")|$(grep '^rc=' <<<"$s")" "|1|rc=2"
  s=$(FAUX_PG_INJOIGNABLE=1 ci_entretien_essai CONFIEE)
  t "entretien — base injoignable, pytest confié : aucun geste, pas de refus" \
    "$(gestes "$s")|$(grep '^rc=' <<<"$s")" "|rc=0"
  t "entretien — base injoignable : dite INCONNU" "$(grep -c 'INCONNU.*connection refused' <<<"$s")" "1"
  s=$(FAUX_PG_INJOIGNABLE=1 ci_entretien_essai CONTROLE)
  t "entretien — base injoignable, pytest joué ici : refus, comme avant" "$(grep '^rc=' <<<"$s")" "rc=2"
}

# ── Cas d'autotest — appelés par `ci_replay_selftest`, avec son `t` ─────────
ci_base_cas() {
  t "pytest — la commande de ci.yml"        "$(printf 'pytest tests/ -q\n' | ci_lance_pytest)" "oui"
  t "pytest — par python -m"                "$(printf 'python -m pytest tests/test_x.py -q\n' | ci_lance_pytest)" "oui"
  t "pytest — après un cd"                  "$(printf 'cd api && pytest -q\n' | ci_lance_pytest)" "oui"
  t "pytest — par son lanceur (#2223)"      "$(printf 'bash ../scripts/ci/mesure-postgresql.sh\n' | ci_lance_pytest)" "oui"
  #  🔴 L'autotest du lanceur ne lance pas la suite (#4029) : pris pour elle, il
  #  confiait à la CI tous les self-tests des scripts, et le rejeu restait vert.
  t "pytest — l'autotest de son lanceur n'en est pas" \
    "$(printf 'bash scripts/ci/mesure-postgresql.sh      --selftest\n' | ci_lance_pytest)" "non"
  t "pytest — une étape qui ne fait que des self-tests se joue au poste" \
    "$(printf 'python scripts/ci/x.py --selftest\nbash scripts/ci/mesure-postgresql.sh --selftest\nbash scripts/lib/y.sh --selftest\n' | ci_lance_pytest)" "non"
  t "pytest — l'autotest PUIS la suite : elle est lancée" \
    "$(printf 'bash scripts/ci/mesure-postgresql.sh --selftest && bash scripts/ci/mesure-postgresql.sh\n' | ci_lance_pytest)" "oui"
  t "pytest — l'installation n'en est pas"  "$(printf 'pip install pytest\n' | ci_lance_pytest)" "non"
  t "pytest — un commentaire n'en est pas"  "$(printf '# pytest tests/\nruff check .\n' | ci_lance_pytest)" "non"
  t "pytest — un mot voisin n'en est pas"   "$(printf 'bash scripts/ci/pytest-resume.sh\n' | ci_lance_pytest)" "non"
  t "base — serveur joint : mesurable"      "$(ci_base_tests_etat ok)" ""
  t "base — serveur arrêté : INCONNU, avec la réparation" \
    "$(ci_base_tests_etat 'injoignable : connection refused')" \
    "base des tests injoignable : connection refused · réparer : $CI_BASE_TESTS_REPARER"
  t "base — psycopg absent : INCONNU nommé" "$(ci_base_tests_etat 'psycopg absent')" \
    "base des tests non sondée : psycopg absent du poste (pip install -r api/requirements-dev.txt)"
  #  🔴 Le cas zéro : une sonde muette n'autorise pas l'étape.
  t "base — sonde muette : INCONNU, jamais OK" "$(ci_base_tests_etat '')" "base des tests non sondée : python muet"
  t "base — adresse par défaut : celle de la CI, à l'hôte près" \
    "${CI_BASE_TESTS_DEFAUT#*@}" "127.0.0.1:5432/essai"
  #  Le catalogue (#2399). Une sonde réaliste, puis chaque seuil seul.
  local sain="relations=21904 jetables=43 morts=0 octets=310 temoin=3"
  t "catalogue — sain : rien à faire"       "$(ci_catalogue_verdict "$sain" non)" ""
  t "catalogue — sain après compactage"     "$(ci_catalogue_verdict "$sain" oui)" ""
  #  Le 31/10/2026 : 52 000 relations, témoin 396 ms, pg_attribute à 7,6 Go.
  t "catalogue — trop de relations : refus, compacter n'y peut rien" \
    "$(ci_catalogue_verdict "relations=52570 jetables=139 morts=99 octets=22000 temoin=396" non | cut -c1-31)" \
    "REFUS 52570 relations au catalo"
  t "catalogue — témoin lent : compacter" \
    "$(ci_catalogue_verdict "relations=22000 jetables=48 morts=0 octets=300 temoin=396" non)" \
    "COMPACTER DDL témoin 396 ms (seuil $CI_CATALOGUE_TEMOIN_MS)"
  t "catalogue — tuples morts : compacter" \
    "$(ci_catalogue_verdict "relations=900 jetables=0 morts=98 octets=300 temoin=4" non)" \
    "COMPACTER 98 % de tuples morts (seuil $CI_CATALOGUE_MORTS_PCT)"
  t "catalogue — gonflé sans morts comptés (VACUUM ordinaire) : compacter" \
    "$(ci_catalogue_verdict "relations=21904 jetables=43 morts=0 octets=4932 temoin=3" non)" \
    "COMPACTER 4932 octets par ligne vivante (seuil $CI_CATALOGUE_OCTETS_LIGNE)"
  t "catalogue — encore gonflé après compactage : refus, avec la commande" \
    "$(ci_catalogue_verdict "relations=22000 jetables=48 morts=0 octets=300 temoin=396" oui)" \
    "REFUS catalogue encore gonflé après compactage (DDL témoin 396 ms (seuil $CI_CATALOGUE_TEMOIN_MS)) · réparer, hors de tout rejeu : $CI_CATALOGUE_REPARER"
  #  🔴 Le cas zéro : un catalogue qu'on ne lit pas n'est pas sain.
  t "catalogue — sonde muette : INCONNU, jamais OK" "$(ci_catalogue_verdict "" non | cut -c1-5)" "REFUS"
  t "catalogue — illisible : INCONNU, la raison dite" \
    "$(ci_catalogue_verdict "illisible : permission denied" non)" \
    "REFUS catalogue de la base des tests illisible : permission denied — INCONNU, jamais OK"
  t "catalogue — valeur non numérique : INCONNU" \
    "$(ci_catalogue_verdict "relations=22000 jetables=x morts=0 octets=300 temoin=3" non | cut -c1-5)" "REFUS"
  t "catalogue — mesure incomplète : INCONNU" \
    "$(ci_catalogue_verdict "relations=22000 temoin=3" non | cut -c1-5)" "REFUS"
  t "catalogue — la réparation compacte toutes les tables de la liste" \
    "$(grep -o 'pg_catalog\.pg_[a-z]*' <<<"$CI_CATALOGUE_REPARER" | wc -l | tr -d ' ')" \
    "$(wc -w <<<"$CI_CATALOGUE_TABLES" | tr -d ' ')"
  t "connexions — seul : on peut toucher"      "$(ci_connexions_etat libre)" ""
  t "connexions — illisibles : rien, INCONNU"  "$(ci_connexions_etat 'illisible : refus' | grep -c INCONNU)" "1"
  t "connexions — sonde muette : rien, INCONNU" "$(ci_connexions_etat '' | grep -c INCONNU)" "1"
  ci_entretien_cas
}
