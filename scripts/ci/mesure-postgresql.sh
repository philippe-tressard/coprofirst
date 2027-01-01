#!/bin/bash
# =============================================================================
#  mesure-postgresql.sh — La suite pytest sur PostgreSQL (#1747)
#
#  Lancé dans `api/`, avec `TESTS_BASE_URL`, par les deux jobs qui jouent la
#  suite — « Tests Python (pytest) » (`ci.yml`, vers `dev`) et « Suite pytest sur
#  PostgreSQL » (`postgresql.yml`, vers `main`) — et par le rejeu du poste. Il
#  rejoue TOUTE la suite, en parallèle, et écrit le bilan au résumé du run —
#  tests verts, en échec, en erreur, et les fichiers qui échouent. Un test qui
#  échoue bloque la fusion.
#
#  Code de sortie (fonction PURE `issue_suite`, testée par --selftest) :
#    pytest à 0 → 0 ; un test en échec (1) → 1 ;
#    toute autre fin (interrompu, erreur interne, usage, rien collecté) → ce
#    code, parce qu'alors la suite n'a PAS tourné — INCONNU, jamais un vert.
#  En CI (`CI` à 1/true/yes), un test SAUTÉ échoue aussi (`issue_sauts`, #2952) :
#  le compte attendu y est zéro. Au poste, un saut d'environnement est légitime.
#
#  Parallèle par pytest-xdist (#2223), et non plus par tranches de fichiers : une
#  tranche lente fixait la durée de toute l'étape, et la répartition changeait à
#  chaque fichier ajouté — c'est ainsi qu'une dépendance à l'ordre est sortie
#  sur le lot d'un autre (24/10/2026). Les workers se répartissent les tests au
#  fil de l'eau ; chacun a son schéma d'application (`tests/conftest.py`), et
#  chaque test le sien (`tests/aides_base`).
#
#  Workers : `PYTEST_WORKERS`, sinon `workers_suite` (PURE) — les cœurs du poste,
#  bornés par ce que le serveur admet de connexions et par sa table de verrous.
#  Ordre : ALÉATOIRE (pytest-randomly), graine affichée et écrite au résumé ;
#  `PYTEST_GRAINE=<n>` rejoue le même ordre.
#
#  Tranche (#4063) : `PYTEST_TRANCHE=2/5` ne joue que celle-là et relève ce qu'elle a
#  joué dans `RAPPORT_TRANCHE` (`tests/aides_tranche`) ; absente — le poste —, la suite
#  entière. Les relevés s'additionnent dans `compte_tranches.py`.
#
#  Horloge avancée (#4464) : `PYTEST_AVANCE_JOURS=730` joue la suite deux ans plus tard
#  (`tests/aides_avance`), balayages compris : leur pas ne les a jugés qu'au jour réel.
#
#  Test : bash scripts/ci/mesure-postgresql.sh --selftest
# =============================================================================
set -uo pipefail

#: Connexions qu'un worker tient en même temps : trois au plus relevées (#2223 —
#: 35 pour 11 workers, 48 pour 16), une de marge.
CONNEXIONS_PAR_WORKER=4
#: Laissées aux autres : le rejeu d'une autre session, un psql, la supervision.
CONNEXIONS_RESERVEES=30
#: Verrous qu'un worker peut tenir en même temps, dans UNE instruction : 234 au pire pour
#: le retrait d'un schéma (lots de dix tables), 629 pour un `TRUNCATE` des 94 tables — qui
#: n'arrive pas chez tous les workers au même instant (#2279). Avant les lots, un schéma
#: retiré d'un bloc en tenait 1 655 et `create_all` 1 465 : quatre workers épuisaient la
#: table partagée du serveur (« increase max_locks_per_transaction »).
VERROUS_PAR_WORKER=400
#: Au-delà, un worker de plus ne fait plus gagner de temps : 401 s à 11 workers,
#: 431 s à 16 sur le poste de 28 cœurs — la base y sature (#2223).
WORKERS_PLAFOND=12
#: Un test resté bloqué plus longtemps écrit la pile de tous ses fils dans le journal (secondes).
#: Il n'échoue pas : c'est la trace qui manquait aux gels du 28/10/2026 (#2270).
DELAI_PILE_S=300

# ── PURE : le code de sortie de pytest → le code de sortie de la suite ───────
#  Le plus grand l'emporte : une fin interrompue (≥ 2) dit que la suite n'a pas
#  tourné, plus grave qu'un échec (1). Un code illisible compte pour 3, et
#  aucun code aussi — rien n'a tourné.
issue_suite() {
    [ $# -gt 0 ] || { echo 3; return; }
    local pire=0 rc
    for rc in "$@"; do
        case "$rc" in ''|*[!0-9]*) rc=3 ;; esac
        [ "$rc" -gt "$pire" ] && pire=$rc
    done
    echo "$pire"
}

# ── PURE : le bilan de pytest et la CI → le code de sortie des sauts (#2952) ──
#  Un test sauté est un test qui n'a rien mesuré : en CI, où tout est installé
#  (WeasyPrint, bash, le front), aucun saut n'est légitime — le seul saut
#  d'environnement que la CI tolérait déjà en échec, `exiger_weasyprint_en_ci`,
#  en est le modèle. Le bilan seul est lu : un « N skipped » ; le compte de
#  pytest fait foi, pas la liste des raisons. Hors CI → 0.
#    $1 = ligne de bilan de pytest, $2 = valeur de `CI`
issue_sauts() {
    case "${2:-}" in 1|true|TRUE|True|yes) ;; *) echo 0; return ;; esac
    local n
    n=$(printf '%s' "${1:-}" | grep -oE '[0-9]+ skipped' | grep -oE '^[0-9]+')
    [ "${n:-0}" -gt 0 ] && echo 1 || echo 0
}

# ── PURE : cœurs, connexions, table des verrous → nombre de workers ─────────
#  Le plus petit de : les cœurs, ce que le serveur admet une fois la réserve
#  ôtée, ce que sa table PARTAGÉE de verrous porte (`max_locks_per_transaction` ×
#  (`max_connections` + `max_prepared_transactions`), divisée par ce qu'un worker
#  y tient), le plafond mesuré. Jamais moins d'un. Une donnée illisible compte pour
#  un cœur, pour le défaut de PostgreSQL (100 connexions), ou pour la table par
#  défaut (64 × 100) — jamais pour « sans limite ».
#    $1 = cœurs, $2 = max_connections, $3 = capacité en verrous (déjà multipliée)
workers_suite() {
    local coeurs=${1:-1} connexions=${2:-100} verrous=${3:-6400} n par_connexions par_verrous
    case "$coeurs" in ''|*[!0-9]*) coeurs=1 ;; esac
    case "$connexions" in ''|*[!0-9]*) connexions=100 ;; esac
    case "$verrous" in ''|*[!0-9]*) verrous=6400 ;; esac
    n=$coeurs
    par_connexions=$(( (connexions - CONNEXIONS_RESERVEES) / CONNEXIONS_PAR_WORKER ))
    [ "$par_connexions" -lt "$n" ] && n=$par_connexions
    par_verrous=$(( verrous / VERROUS_PAR_WORKER ))
    [ "$par_verrous" -lt "$n" ] && n=$par_verrous
    [ "$WORKERS_PLAFOND" -lt "$n" ] && n=$WORKERS_PLAFOND
    [ "$n" -lt 1 ] && n=1
    echo "$n"
}

# ── PURE : le journal de pytest → ce qui explique un échec ───────────────────
#  Les sections « FAILURES » et « ERRORS » : l'assertion et la trace de chaque test (`--tb=short`).
#  Le rejeu ne gardait que le nom du test (#2242) : `test_l_archive_porte_l_export…` est tombé une
#  fois sous charge, et le rejeu repris est resté vert sans que rien n'explique le premier rouge.
#  Bornée (400 lignes) : une suite cassée de bout en bout ne noie pas le journal. Rien à dire sur
#  une suite verte — la sortie est vide, jamais un « aucun échec » qui se lirait comme une mesure.
LIGNES_ECHECS_MAX=400
sections_echecs() {         # stdin = journal de pytest → stdout
    awk -v max="$LIGNES_ECHECS_MAX" '
        /^=+ (FAILURES|ERRORS) =+$/ { dedans = 1 }
        /^=+ (warnings summary|short test summary info|[0-9]+ (passed|failed|error)).*=+$/ { dedans = 0 }
        dedans { if (n < max) print; else if (n == max) print "… (journal tronqué à " max " lignes)"; n++ }
    '
}

# ── PURE : le marqueur que la suite exclut (#3461) ──────────────────────────
#  Le pas « Balayages du dépôt » (`balayages.sh`) les joue sans base, avant la suite, dans le
#  job de `ci.yml` : les rejouer ici prenait 125 s de plus sur le chemin critique d'une PR de
#  lot. Seul l'appelant sait que ce pas a tourné, et il le DÉCLARE (`BALAYAGES_DEJA_JOUES=oui`).
#  Sans déclaration — `postgresql.yml`, le poste —, la suite joue tout : dans le doute, on joue.
#  Le complément est exact : le marqueur est posé d'après le seul contenu du fichier
#  (`tests/aides_balayages.est_un_balayage`), jamais d'après l'environnement.
#  🔒 `test_suite_postgresql_une_fois.py` : un balayage n'est joué que par un pas.
#    $1 = la déclaration, $2 = les jours d'avance : à une autre date, tout se rejoue (#4464)
selection_suite() {
    [ "${1:-}" = oui ] && [ -z "${2:-}" ] && echo "not balayage"
    return 0
}

if [ "${1:-}" = "--selftest" ]; then
    fail=0
    t() { if [ "$2" = "$3" ]; then echo "PASS  $1 → $2"; else echo "FAIL  $1 → $2 (attendu $3)"; fail=1; fi; }
    for cas in "0:0" "1:1" "2:2" "4:4" "5:5" "x:3" ":3" "0 1:1"; do
        entree=${cas%%:*}; voulu=${cas##*:}
        # shellcheck disable=SC2086 # découpage voulu : un code par mot
        t "codes [$entree]" "$(issue_suite $entree)" "$voulu"
    done
    t "4 cœurs (exécuteur GitHub), 100 connexions"     "$(workers_suite 4 100)"   4
    t "28 cœurs, 100 connexions : le plafond borne"    "$(workers_suite 28 100)"  12
    t "28 cœurs, 60 connexions : le serveur borne"     "$(workers_suite 28 60)"   7
    t "1 cœur"                                          "$(workers_suite 1 100)"   1
    t "serveur saturé : jamais moins d'un worker"       "$(workers_suite 28 20)"   1
    t "cœurs illisibles, serveur muet : un worker"      "$(workers_suite "" "")"   1
    t "données illisibles : un cœur"                    "$(workers_suite x y z)"   1
    #  #2279 : la table partagée des verrous borne aussi (6 400 par défaut → 16 workers).
    t "28 cœurs, table par défaut : le plafond borne"  "$(workers_suite 28 100 6400)" 12
    t "table réduite (32 × 100) : 8 workers"           "$(workers_suite 28 100 3200)" 8
    t "table minuscule : jamais moins d'un worker"     "$(workers_suite 28 100 100)"  1
    t "table illisible : la valeur par défaut"         "$(workers_suite 28 100 x)"    12
    t "table absente : la valeur par défaut"           "$(workers_suite 28 100)"      12
    #  #2952 : en CI, le compte attendu de tests sautés est ZÉRO.
    t "CI, aucun saut"                   "$(issue_sauts "7545 passed, 735 warnings in 401.2s" true)" 0
    t "CI, un saut : échec"              "$(issue_sauts "7544 passed, 1 skipped in 400s" true)" 1
    t "CI, sauts et échecs"              "$(issue_sauts "3 failed, 7540 passed, 2 skipped" 1)" 1
    t "poste : un saut d'environnement"  "$(issue_sauts "7540 passed, 5 skipped in 400s" "")" 0
    t "CI, bilan illisible : rien conclu" "$(issue_sauts "" yes)" 0
    #  #3461 : les balayages déjà joués par le pas dédié du même job ne repassent pas ;
    #  sans la déclaration de l'appelant, la suite joue tout (dans le doute, on joue).
    t "balayages déjà joués : exclus"      "$(selection_suite oui)"  "not balayage"
    t "sans déclaration : tout est joué"   "$(selection_suite "")"   ""
    t "déclaration inconnue : tout"        "$(selection_suite non)"  ""
    t "horloge avancée : tout"             "$(selection_suite oui 730)" ""
    #  #2242 : l'assertion et la trace d'un test en échec sont gardées, pas son seul nom.
    rouge=$'.F.
=========== FAILURES ===========
___ test_archive ___
tests/t.py:12: in test_archive
    assert n == 3
E   assert 2 == 3
=========== warnings summary ===========
ignoré
=========== short test summary info ===========
FAILED tests/t.py::test_archive
=========== 1 failed, 2 passed in 3.2s ==========='
    garde=$(printf '%s
' "$rouge" | sections_echecs)
    t "échec : l'assertion est gardée"        "$(printf '%s
' "$garde" | grep -c 'E   assert 2 == 3')" 1
    t "échec : la trace est gardée"           "$(printf '%s
' "$garde" | grep -c 'tests/t.py:12')" 1
    t "échec : l'avertissement est écarté"    "$(printf '%s
' "$garde" | grep -c 'ignoré')" 0
    t "échec : le résumé n'est pas répété"    "$(printf '%s
' "$garde" | grep -c '^FAILED')" 0
    t "suite verte : rien à dire"             "$(printf '.....
=========== 5 passed in 1s ===========
' | sections_echecs | wc -l | tr -d ' ')" 0
    erreur=$'=========== ERRORS ===========
___ ERROR collecting tests/t.py ___
E   ImportError: x
=========== short test summary info ==========='
    t "erreur de collecte : gardée"           "$(printf '%s
' "$erreur" | sections_echecs | grep -c 'ImportError')" 1
    LIGNES_ECHECS_MAX=3
    t "journal borné"                         "$( (echo '=========== FAILURES ==========='; seq 1 50) | sections_echecs | wc -l | tr -d ' ')" 4
    LIGNES_ECHECS_MAX=400
    exit "$fail"
fi

[ -n "${TESTS_BASE_URL:-}" ] || { echo "::error::TESTS_BASE_URL absent : la suite ne peut pas tourner."; exit 3; }

#  `max_connections` du serveur des tests et la capacité de sa table de verrous
#  (`max_locks_per_transaction` × (connexions + transactions préparées)) ; vides s'il ne
#  répond pas — la suite le dira alors elle-même, test par test.
reglages=$(python - <<'EOF' 2>/dev/null
import os
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
moteur = create_engine(os.environ["TESTS_BASE_URL"], poolclass=NullPool)
with moteur.connect() as c:
    lu = {k: int(c.execute(text(f"SHOW {k}")).scalar()) for k in (
        "max_connections", "max_locks_per_transaction", "max_prepared_transactions")}
    print(lu["max_connections"], lu["max_locks_per_transaction"] * (lu["max_connections"] + lu["max_prepared_transactions"]))
EOF
)
read -r connexions verrous <<< "$reglages"
WORKERS=${PYTEST_WORKERS:-$(workers_suite "$(nproc 2>/dev/null)" "$connexions" "$verrous")}
GRAINE=${PYTEST_GRAINE:-$(( (RANDOM << 15) | RANDOM ))}
echo "Suite : $WORKERS worker(s) ; ordre aléatoire, graine $GRAINE — rejouer cet ordre : PYTEST_GRAINE=$GRAINE"

dossier=$(mktemp -d)
journal="$dossier/suite.log"
#  Annoncé AVANT de lancer pytest : un rejeu qui arrête l'étape figée y lit la pile des tests
#  bloqués (`faulthandler_timeout`) — le journal ne s'imprime sinon qu'à la fin (#2270).
echo "Journal pytest : $journal"
#  `--randomly-dont-reset-seed` : l'ordre change, pas le hasard des tests —
#  `random` réamorcé à chaque test rendrait le même numéro d'affaire à tous.
avance="${PYTEST_AVANCE_JOURS:-}"
selection=$(selection_suite "${BALAYAGES_DEJA_JOUES:-}" "$avance")
[ -n "$selection" ] && echo "Sélection : -m \"$selection\" — le pas « Balayages du dépôt » les a joués (#3461)"
tranche="${PYTEST_TRANCHE:-}"
if [ -n "$tranche" ]; then
    export RAPPORT_TRANCHE="${RAPPORT_TRANCHE:-$dossier/tranche}"
    echo "Tranche $tranche de la suite — relevé : $RAPPORT_TRANCHE"
fi
#  `--durations=25` : les tests les plus lents, publiés au résumé du job (#3461).
[ -n "$avance" ] && echo "Horloge de l'application avancée de $avance jours (#4464)"
# shellcheck disable=SC2086 # `-p` et le greffon : deux mots, voulu
python -m pytest tests ${tranche:+-p tests.aides_tranche} ${avance:+-p tests.aides_avance} ${selection:+-m "$selection"} -n "$WORKERS" --dist load \
    --randomly-seed="$GRAINE" --randomly-dont-reset-seed --durations=25 \
    -q -p no:cacheprovider --tb=short -rfEs -o faulthandler_timeout="$DELAI_PILE_S" > "$journal" 2>&1
code=$?

bilan=$(grep -hE "^[0-9]+ (passed|failed)|[0-9]+ (passed|failed|error)" "$journal" | tail -1)
echo "$bilan"

issue=$(issue_suite "$code")
sauts=$(issue_sauts "$bilan" "${CI:-}")
issue=$(issue_suite "$issue" "$sauts")
resume="${GITHUB_STEP_SUMMARY:-/dev/null}"
{
    echo "## La suite pytest sur PostgreSQL (#1747)"
    echo
    echo "${tranche:+**Tranche** : $tranche — }${avance:+**Horloge** : +$avance jours — }**Workers** : $WORKERS — **graine** de l'ordre : \`$GRAINE\` (\`PYTEST_GRAINE=$GRAINE\` le rejoue) — code pytest $code → issue $issue"
    echo
    echo "- $bilan${selection:+ — sélection \`-m \"$selection\"\` (#3461)}"
    echo
    echo "### Les 25 tests les plus lents"
    echo
    echo '```'
    grep -A 26 -E "slowest 25 durations" "$journal" | grep -vE "slowest 25 durations|^=+" | head -25
    echo '```'
    echo
    echo "### Les fichiers qui échouent"
    echo
    echo "| Échecs | Fichier |"
    echo "|---|---|"
    grep -E "^(FAILED|ERROR) " "$journal" | sed -E 's/^(FAILED|ERROR) ([^:]+)::.*/\2/' \
        | sort | uniq -c | sort -rn | head -40 | awk '{printf "| %s | `%s` |\n", $1, $2}'
} >> "$resume"

#  L'explication AVANT les noms : le rejeu garde cette sortie dans `rejeu-ci-echecs/` (#2242).
[ "$code" -ne 0 ] && sections_echecs < "$journal"
grep -E "^(FAILED|ERROR) " "$journal" | head -60
#  Leurs noms à l'alerte d'échec, dont le silence vaut pour une cause (coprofirst-ios#841).
[ "$code" -ne 0 ] && { python "$(dirname "$0")/signaler_echec_ci.py" --retenir < "$journal" || true; }
#  `-rfEs` : chaque saut dit sa raison. En CI ils font échouer — les nommer.
[ "$sauts" -ne 0 ] && { echo "Tests SAUTÉS en CI (#2952) — le compte attendu est zéro :"; grep -E "^SKIPPED " "$journal" | head -40; }
#  Une suite qui n'a pas tourné montre sa fin : l'erreur de collecte ou
#  d'interruption y est, et nulle part ailleurs.
[ "$issue" -ge 2 ] && tail -40 "$journal"
exit "$issue"
