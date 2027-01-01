#!/usr/bin/env bash
# =============================================================================
#  lib-precheck-exception.sh — l'exception DATÉE d'un point du pré-check (#2631)
#
#  POURQUOI. Le point 9 sortait FAIL depuis le 04/11/2026 pour 26 courriels d'un
#  incident clos (#2528) : le pré-check concluait « MEP non autorisée », n'écrivait
#  pas sa trace, et chaque MEP refaisait la même vérification à la main — aucun
#  échec plus récent — avant de la déclarer dans la PR. Un écart connu qu'on
#  redéclare à la main finit par couvrir le suivant, qu'on ne regarde plus.
#
#  CE QU'ELLE EST. Une ligne du fichier `exceptions-precheck` du répertoire git
#  COMMUN (le poste entier, tous les worktrees — `dossier_git_commun`) :
#
#      # point|ticket|borne : aucun fait après|échéance|motif
#      9|#2528|2026-11-04 21:30 +0100|2026-11-11 21:00 +0100|26 courriels de l'incident clos
#
#  Le point la VÉRIFIE lui-même, avec le fait le plus récent qu'il mesure (pour le
#  point 9 : `dernier`, rendu par la route des échecs) :
#    - point FAIL, échéance non passée, aucun fait après la borne → OK « déclaré » ;
#    - échéance passée, ou un fait PLUS RÉCENT que la borne → FAIL : l'exception ne
#      couvre que ce qu'elle a nommé, et seulement jusqu'à sa date ;
#    - borne ou échéance d'une autre forme que `AAAA-MM-JJ HH:MM ±HHMM`, ou borne à venir →
#      FAIL : GNU date lit `02/01/2027` le 1er février et accepte `tomorrow`, et une borne
#      à venir couvrirait tout fait (#4474) ;
#    - échéance à plus de DUREE_MAX_EXCEPTION_J jours d'aujourd'hui → FAIL : une année mal
#      tapée excuserait le point pendant des décennies (#4477) ;
#    - fait illisible → INCONNU : une exception qu'on ne peut pas vérifier n'excuse rien ;
#    - point OK et exception encore là → ÉCART « sans objet, à retirer » — elle ne
#      sert plus, et une exception qui ne sert plus couvrirait le prochain défaut.
#
#  Lancer : bash scripts/lib/lib-precheck-exception.sh --selftest   (job `test-scripts`)
# =============================================================================

# Ce qu'une exception peut couvrir au plus, tous points confondus : la plus longue déclarée
#  avant cette borne valait sept jours. Un incident qui dure se redéclare, donc se relit.
DUREE_MAX_EXCEPTION_J=7

# ligne_exception fichier point → « ticket|borne|échéance|motif » (la dernière déclarée), vide
#  sinon. Une ligne réduite à son numéro rend « | » : présente, et mal écrite.
ligne_exception() {
  [ -f "${1:-}" ] || return 0
  tr -d '\r' < "$1" | grep -vE '^[[:space:]]*(#|$)' | awk -F'|' -v p="${2:-}" \
    '$1 == p { l = substr($0, length($1) + 2); if (l == "") l = "|" } END { if (l != "") print l }'
}

# epoch_de « date lisible par GNU date » → secondes, vide si illisible. La route de
# l'API rend un instant UTC NAÏF (`2026-11-04T20:31:12.345`) : sans fuseau, il est lu en UTC.
epoch_de() {
  local d="${1:-}"
  [ -n "$d" ] && [ "$d" != null ] || { echo ""; return; }
  case "$d" in
    *[+-][0-9][0-9][0-9][0-9]|*[+-][0-9][0-9]:[0-9][0-9]|*Z|*UTC) date -d "$d" +%s 2>/dev/null ;;
    *) date -u -d "${d/T/ } UTC" +%s 2>/dev/null ;;
  esac
}

# epoch_de_ligne « AAAA-MM-JJ HH:MM ±HHMM » → secondes, vide pour toute autre forme.
#  `epoch_de` reste large : il lit aussi l'API et Docker.
epoch_de_ligne() {
  [[ "${1:-}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}\ [0-9]{2}:[0-9]{2}\ [+-][0-9]{4}$ ]] && epoch_de "$1"
}

# verdict_exception brut fait borne echeance maintenant (epochs) → « VERDICT raison », pour une
#  ligne DÉCLARÉE : son absence se juge avant, sur la ligne (`juger_exception`).
verdict_exception() {
  local brut="${1:-}" fait="${2:-}" borne="${3:-}" ech="${4:-}" now="${5:-}"
  #  Chacun des trois : collés, une échéance VIDE se cachait derrière la borne, et
  #  l'exception valait sans limite (#4474).
  local n mal=""
  for n in "$borne" "$ech" "$now"; do
    case "$n" in ""|*[!0-9]*) mal=1 ;; esac
  done
  if [ -n "$mal" ] || [ "$borne" -gt "$now" ]; then
    [ "$brut" = OK ] && echo "ECART illisible" || echo "$brut illisible"
    return
  fi
  if [ $((ech - now)) -gt $((DUREE_MAX_EXCEPTION_J * 86400)) ]; then
    [ "$brut" = OK ] && echo "ECART trop_longue" || echo "$brut trop_longue"
    return
  fi
  case "$brut" in
    OK)   [ "$now" -gt "$ech" ] && echo "ECART echue" || echo "ECART sans_objet" ;;
    FAIL) if [ "$now" -gt "$ech" ]; then echo "FAIL echue"
          else case "$fait" in ""|*[!0-9]*) echo "INCONNU fait_illisible" ;;
                 *) [ "$fait" -gt "$borne" ] && echo "FAIL posterieur" || echo "OK declaree" ;;
               esac; fi ;;
    *)    echo "$brut mesure" ;;
  esac
}

# fait_lu lecture borne → le fait daté qu'une lecture DISTANTE a rendu, sous la forme
#  « lu|<instant> » : l'instant ; « lu| » sans instant — la lecture a réussi et n'a
#  trouvé aucun fait — → la borne : rien depuis elle ; toute autre sortie (hôte muet,
#  commande en échec, sortie vide) → vide, que `verdict_exception` rend INCONNU. Une
#  absence ne se lit jamais comme « rien depuis » sans la preuve que la lecture a eu
#  lieu (point 5, #3230).
fait_lu() {
  case "${1:-}" in
    "lu|") echo "${2:-}" ;;
    lu\|*) echo "${1#lu|}" ;;
    *)     echo "" ;;
  esac
}

# juger_exception fichier point brut fait_lisible → pose EXC_V (verdict) et EXC_D (à ajouter au détail)
#  L'instant présent s'injecte (`MAINTENANT_EPOCH`) : un autotest ne lit pas l'horloge (#2261).
juger_exception() {
  local l ticket borne ech motif r
  l=$(ligne_exception "$1" "$2")
  [ -n "$l" ] || { EXC_V=$3; EXC_D=""; return; }
  IFS='|' read -r ticket borne ech motif <<<"$l"
  r=$(verdict_exception "$3" "$(epoch_de "${4:-}")" "$(epoch_de_ligne "$borne")" "$(epoch_de_ligne "$ech")" "${MAINTENANT_EPOCH:-$(date +%s)}")
  EXC_V=${r%% *}
  case "${r#* }" in
    declaree)       EXC_D=" — déclaré : $ticket, aucun fait après $borne (dernier : ${4:-?}), jusqu'au $ech — $motif" ;;
    echue)          EXC_D=" — exception $ticket ÉCHUE le $ech : la retirer ($1)" ;;
    sans_objet)     EXC_D=" — exception $ticket sans objet (le point est vert) : la retirer ($1)" ;;
    posterieur)     EXC_D=" — fait du ${4:-?} POSTÉRIEUR à la borne de $ticket ($borne) : un nouvel échec" ;;
    fait_illisible) EXC_D=" — exception $ticket non vérifiable : fait le plus récent illisible" ;;
    illisible)      EXC_D=" — exception du point $2 illisible dans $1 : borne et échéance s'écrivent AAAA-MM-JJ HH:MM ±HHMM, la borne déjà passée" ;;
    trop_longue)    EXC_D=" — exception $ticket trop longue : échéance au $ech, $DUREE_MAX_EXCEPTION_J jours au plus à partir d'aujourd'hui ($1)" ;;
    *)              EXC_D="" ;;
  esac
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  echecs=0
  t() {
    local libelle="$1" att="$2" obtenu; shift 2
    obtenu=$("$@")
    if [ "$obtenu" = "$att" ]; then echo "PASS  $libelle → $obtenu"
    else echo "FAIL  $libelle — attendu « $att », obtenu « $obtenu »"; echecs=$((echecs + 1)); fi
  }
  #  Instants fixes : borne 1000, échéance 2000.
  t "incident déclaré, rien après la borne"     "OK declaree"          verdict_exception FAIL 900 1000 2000 1500
  t "fait exactement à la borne"                "OK declaree"          verdict_exception FAIL 1000 1000 2000 1500
  t "🔴 un nouvel échec après la borne"          "FAIL posterieur"      verdict_exception FAIL 1001 1000 2000 1500
  t "🔴 échéance passée"                         "FAIL echue"           verdict_exception FAIL 900 1000 2000 2001
  t "🔴 échéance seule illisible"                "FAIL illisible"       verdict_exception FAIL 900 1000 "" 1500
  t "🔴 borne seule illisible"                   "FAIL illisible"       verdict_exception FAIL 900 "" 2000 1500
  t "🔴 borne à venir : elle couvrirait tout fait" "FAIL illisible"      verdict_exception FAIL 900 1501 2000 1500
  t "borne à l'instant présent"                 "OK declaree"          verdict_exception FAIL 900 1500 2000 1500
  t "🔴 point vert, ligne mal écrite : à retirer" "ECART illisible"      verdict_exception OK 900 1000 "" 1500
  t "fait illisible : rien n'est excusé"        "INCONNU fait_illisible" verdict_exception FAIL "" 1000 2000 1500
  t "exception mal écrite : FAIL reste FAIL"    "FAIL illisible"       verdict_exception FAIL 900 "x" 2000 1500
  #  L'échéance n'est jamais à plus de DUREE_MAX_EXCEPTION_J jours d'aujourd'hui (#4477).
  LIMITE=$((1500 + DUREE_MAX_EXCEPTION_J * 86400))
  t "échéance à la limite exacte"               "OK declaree"          verdict_exception FAIL 900 1000 "$LIMITE" 1500
  t "🔴 une minute au-delà"                      "FAIL trop_longue"     verdict_exception FAIL 900 1000 "$((LIMITE + 60))" 1500
  t "🔴 point vert, échéance trop lointaine"     "ECART trop_longue"    verdict_exception OK 900 1000 "$((LIMITE + 60))" 1500
  t "point non mesuré, échéance trop lointaine" "INCONNU trop_longue"  verdict_exception INCONNU 900 1000 "$((LIMITE + 60))" 1500
  t "point vert, exception encore là"           "ECART sans_objet"     verdict_exception OK 900 1000 2000 1500
  t "point vert, exception échue"               "ECART echue"          verdict_exception OK 900 1000 2000 2001
  t "point non mesuré : INCONNU reste INCONNU"  "INCONNU mesure"       verdict_exception INCONNU 900 1000 2000 1500
  TMPX=$(mktemp -d); trap 'rm -rf "$TMPX"' EXIT
  printf '# point|ticket|borne|échéance|motif\r\n9|#1|2026-11-01 10:00 +0100|2026-11-02 10:00 +0100|ancien\r\n9|#2528|2026-11-04 21:30 +0100|2026-11-11 21:00 +0100|incident clos\r\n\r\n12|#9|a|b|c\r\n' > "$TMPX/exc"
  t "la DERNIÈRE ligne du point, CRLF retiré"   "#2528|2026-11-04 21:30 +0100|2026-11-11 21:00 +0100|incident clos" ligne_exception "$TMPX/exc" 9
  t "point sans ligne"                          ""                     ligne_exception "$TMPX/exc" 6
  t "fichier absent"                            ""                     ligne_exception "$TMPX/absent" 9
  t "instant naïf de l'API lu en UTC"           1793824272             epoch_de "2026-11-04T20:31:12.345678"
  t "instant avec fuseau"                       1793824272             epoch_de "2026-11-04 21:31:12 +0100"
  t "null de l'API"                             ""                     epoch_de null
  t "date illisible"                            ""                     epoch_de "pas une date"
  MAINTENANT_EPOCH=$(epoch_de "2026-11-08 12:00 +0100")
  juger_exception "$TMPX/exc" 9 FAIL "2026-11-04T20:00:00"
  t "bout à bout : courriel d'avant la borne, dans l'échéance" OK echo "$EXC_V"
  juger_exception "$TMPX/exc" 9 FAIL "2026-11-05T08:00:00"
  t "bout à bout : un courriel du lendemain"    FAIL                   echo "$EXC_V"
  MAINTENANT_EPOCH=$(epoch_de "2026-11-12 08:00 +0100")
  juger_exception "$TMPX/exc" 9 FAIL "2026-11-04T20:00:00"
  t "bout à bout : échéance passée"             FAIL                   echo "$EXC_V"
  juger_exception "$TMPX/exc" 6 FAIL "2026-11-04T20:00:00"
  t "bout à bout : point sans exception"        "FAIL|"                echo "$EXC_V|$EXC_D"
  #  Une ligne PRÉSENTE ne se lit jamais comme une absence de ligne, et ses dates n'ont qu'une forme (#4474).
  MAINTENANT_EPOCH=$(epoch_de "2027-01-01 12:00 +0100")
  ligne() { printf '%s\n' "$2" > "$TMPX/l"; juger_exception "$TMPX/l" 9 "$1" "2027-01-01T05:00:00Z"
            case "$EXC_D" in *illisible*) echo "$EXC_V illisible" ;; *) echo "$EXC_V ${EXC_D:-muet}" ;; esac; }
  B="2027-01-01 07:00 +0100" E="2027-01-02 12:00 +0100"
  t "témoin : la même ligne, bien écrite"       OK                     eval 'ligne FAIL "9|#1|$B|$E|m" | cut -d" " -f1'
  for mal in "02/01/2027 07:00 +0100" tomorrow now "2027-01-02" "2027-01-02 12:00" "2027-01-02T12:00:00Z" \
             "2027-01-02 12:00 +01:00" "2027-02-30 12:00 +0100" " $E" "" ; do
    t "🔴 échéance « $mal »"                     "FAIL illisible"       ligne FAIL "9|#1|$B|$mal|m"
  done
  for mal in "01/01/2027 07:00 +0100" yesterday now "2027-01-01 07:00" "2030-01-01 07:00 +0100" ""; do
    t "🔴 borne « $mal »"                        "FAIL illisible"       ligne FAIL "9|#1|$mal|$E|m"
  done
  t "🔴 les deux dates illisibles"               "FAIL illisible"       ligne FAIL "9|#1|x|y|m"
  t "🔴 une ligne réduite à son numéro"          "FAIL illisible"       ligne FAIL "9|"
  t "point vert, les deux dates illisibles"     "ECART illisible"      ligne OK "9|#1|x|y|m"
  t "point non mesuré, ligne mal écrite"        "INCONNU illisible"    ligne INCONNU "9|#1|x|y|m"
  printf '9|#1|%s|2072-01-02 12:00 +0100|m\n' "$B" > "$TMPX/l"
  juger_exception "$TMPX/l" 9 FAIL "2027-01-01T05:00:00Z"
  t "🔴 une année mal tapée, et la durée admise se lit" "FAIL 7 jours" \
    eval 'echo "$EXC_V $(grep -oE "[0-9]+ jours" <<<"$EXC_D")"'
  #  Point 5 (#3230) : le fait est la dernière CONNEXION du bridge ; « lu| » sans instant
  #  = aucune connexion dans le journal lu, donc aucune depuis la borne.
  t "lecture : une connexion datée"             "2026-12-01T00:14:03Z" fait_lu "lu|2026-12-01T00:14:03Z" "B"
  t "lecture réussie, aucune connexion : la borne" "2026-12-01 12:58 +0100" fait_lu "lu|" "2026-12-01 12:58 +0100"
  t "🔴 hôte muet : rien n'est lu comme « rien depuis »" "" fait_lu "" "2026-12-01 12:58 +0100"
  t "🔴 sortie sans la marque de lecture"        ""                     fait_lu "2026-12-01T00:14:03Z" "B"
  printf '5|#3230|2026-12-01 12:58 +0100|2026-12-02 12:00 +0100|bridge déconnecté\n' > "$TMPX/exc5"
  MAINTENANT_EPOCH=$(epoch_de "2026-12-01 15:00 +0100")
  juger_exception "$TMPX/exc5" 5 FAIL "$(fait_lu "lu|" "2026-12-01 12:58 +0100")"
  t "point 5 : jamais reconnecté depuis la borne" OK                    echo "$EXC_V"
  juger_exception "$TMPX/exc5" 5 FAIL "$(fait_lu "lu|2026-12-01T00:14:03.123456789Z" "2026-12-01 12:58 +0100")"
  t "point 5 : dernière connexion avant la borne (docker -t)" OK        echo "$EXC_V"
  juger_exception "$TMPX/exc5" 5 FAIL "$(fait_lu "lu|2026-12-01T13:30:00.5Z" "2026-12-01 12:58 +0100")"
  t "🔴 point 5 : reconnecté après la borne, puis refermé" FAIL          echo "$EXC_V"
  juger_exception "$TMPX/exc5" 5 FAIL "$(fait_lu "" "2026-12-01 12:58 +0100")"
  t "🔴 point 5 : journal illisible"             INCONNU                echo "$EXC_V"
  juger_exception "$TMPX/exc5" 5 OK ""
  t "point 5 reconnecté, exception encore là : à retirer" ECART         echo "$EXC_V"
  MAINTENANT_EPOCH=$(epoch_de "2026-12-02 12:01 +0100")
  juger_exception "$TMPX/exc5" 5 FAIL "$(fait_lu "lu|" "2026-12-01 12:58 +0100")"
  t "🔴 point 5 : échéance passée"               FAIL                   echo "$EXC_V"
  if [ "$echecs" -eq 0 ]; then
    echo "✓ exception datée : déclarée, échue, dépassée, sans objet, et les cas zéro."
    exit 0
  fi
  echo "✗ $echecs cas de l'exception datée en défaut."
  exit 1
fi
