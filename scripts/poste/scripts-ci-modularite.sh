#!/usr/bin/env bash
# =============================================================================
#  Modularité (rang 1) — AUCUN fichier au-dessus de son plafond.
#
#  🔴 PLAFOND ABSOLU depuis le 02/10/2026 (#779). Jusque-là, ce contrôle ne
#  refusait qu'un fichier NEUF trop long ou un fichier déjà trop long qui
#  GROSSISSAIT : le dépôt en comptait 26 au départ (07/08/2026), un plafond
#  absolu aurait échoué en permanence et aurait été désarmé dans la semaine. La
#  règle était donc « l'existant se découpe au fil de l'eau », et le ticket #779
#  en tenait la carte.
#
#  La carte est VIDE depuis la v2.91.1 : plus un seul fichier au-dessus de son
#  plafond. La tolérance n'a plus rien à tolérer — et la garder laisserait la
#  carte se remplir de nouveau sans un mot : un fichier à 480 lignes qui passait
#  à 520 par un simple reformatage était accepté (« volume inchangé »), et ne
#  repassait plus jamais sous la barre puisque seule sa CROISSANCE était jugée.
#
#  Ce que la version précédente savait, et qui ne sert plus :
#    - la mesure en VOLUME (caractères hors blancs, #419) distinguait un
#      reformatage d'un ajout, le jour où Prettier a été posé sur un front dont
#      treize fichiers dépassaient. Prettier et Ruff sont désormais imposés en CI
#      (`prettier --check`, `ruff format --check`) : un formatage ne peut plus
#      ajouter de lignes en douce. Une montée de version qui ferait déborder un
#      fichier est un vrai débordement, et il se découpe ;
#    - la comparaison à une base git, et la détection des renommages qui allait
#      avec : un plafond absolu juge l'arbre tel qu'il est, d'où qu'il vienne.
#
#  Deux plafonds, selon la NATURE du fichier (`plafond_de`) :
#    - le code (.py .ts .js .mjs .svelte .sh) : 500 lignes, la règle du socle ;
#    - les feuilles de style (.css) : 1 500 (#499, 19/08/2026). Les feuilles
#      partagées sont le SEUL endroit où un style se met en commun : chaque
#      extraction de composant y pousse du contenu. Les mesurer à 500 ferait de
#      chaque factorisation réussie une violation.
#
#  Les WORKFLOWS (`.github/workflows/*.yml`) sont du code — du bash en ligne que
#  `rejouer-ci.sh` extrait et exécute — et se mesurent comme lui (#1547). L'un d'eux
#  dépasse : `ci.yml`, qui déclare le pipeline entier (plus de 2 000 lignes de `run:`).
#  Le découper en `scripts/ci/*.sh` changerait la mécanique de `rejouer-ci.sh`, de
#  `lint:ci` et de `check-ci-complete.mjs`, qui le lisent tous trois : c'est un
#  chantier, pas un reflet de la règle. Il est donc EXCLU PAR UNE DÉCISION ÉCRITE
#  (`EXCEPTIONS_PLAFOND`, arbitrage du 04/10/2026), et non par un angle mort :
#    - l'exception est NOMINATIVE, avec sa raison ;
#    - elle ÉCHOUE quand elle ne sert plus (fichier revenu sous le plafond, ou
#      disparu) : une exception qu'on ne nettoie pas finit par tout autoriser ;
#    - tout AUTRE workflow reste soumis au plafond de 500 lignes.
#
#  🔴 LES FICHIERS SATURÉS (#3459, 13/12/2026). Un plafond absolu ne voit pas le
#  fichier qui y colle : `FormulaireTicket.svelte` est resté à 500 lignes pile sur
#  ses six derniers commits (+8/−8, +20/−20…), chaque ajout payé par un retrait.
#  Rien n'y refusait la saturation, et rien ne disait qu'elle s'étendait. Au-dessus
#  de SEUIL_SATURE (480 lignes, la marge d'un ajout ordinaire), un fichier de code
#  est SATURÉ ; leur nombre est tenu par PLAFOND_SATURES, qui ne fait que baisser :
#  il refuse qu'un fichier de plus y entre, et il échoue aussi quand le compte passe
#  dessous — le plafond se baisse alors dans le même lot (même règle que
#  `lint:styles-en-ligne`). La portée est celle du plafond de 500 lignes : les
#  feuilles de style ont le leur (1 500, #499), et l'exception nominative comme les
#  plafonds déclarés jugent déjà leurs fichiers.
#
#  Usage : bash scripts-ci-modularite.sh
#          bash scripts-ci-modularite.sh --selftest
# =============================================================================
set -uo pipefail
# shellcheck source=../lib/lib-poste-gnu.sh
. "$(dirname "$0")/../lib/lib-poste-gnu.sh"
poste_gnu_poser "$@"   # macOS : les outils GNU en tête du PATH, comme Git Bash et la CI (#2419)
PLAFOND=500
PLAFOND_STYLE=1500
SEUIL_SATURE=480
PLAFOND_SATURES=57   # #3459 : 67 le 13/12/2026, 64 après le découpage de trois fichiers à 500 ; 61 avec #3499 (OngletUtilisateurs, RubriqueHistorique, TachesPlanifiees) ; 59 avec #3510 (ChampsCommuns, tickets.ts) ; 57 avec #3500 (config.py, synthese_contrat.py)

#  Fichiers admis au-dessus de leur plafond : « chemin|raison ». Nominatif, daté,
#  et vérifié par `exceptions_inutiles` — jamais une extension entière.
EXCEPTIONS_PLAFOND=(
  ".github/workflows/ci.yml|déclare le pipeline entier ; le découper change rejouer-ci.sh, lint:ci et check-ci-complete.mjs (#1547, arbitrage du 04/10/2026)"
)

#  Les skills du projet (#2910) : un Markdown de skill se charge EN ENTIER dès qu'on
#  l'ouvre (socle `standards/02` §6, 22/10/2026), et six avaient passé 500 lignes en
#  grossissant encore — aucun contrôle ne mesurait un `.md`. Celles qui le dépassent
#  déjà ont un PLAFOND à leur longueur du jour : elles ne grossissent plus, et se
#  découpent au fil de l'eau en annexes (`ux-patterns` l'a été le 23/11/2026). Un
#  plafond ne se relève jamais : il se BAISSE quand le fichier raccourcit.
#  Format : `chemin|plafond|raison`.
PLAFONDS_DECLARES=(
  ".claude/skills/ux-patterns/ARBITRAGES.md|700|registre qui ne fait que s'allonger, lu par grep (son en-tête) ; à 700 lignes, il se scinde par tranche de numéros (#2910)"
)
plafond_declare_de() {
  local e reste
  for e in "${PLAFONDS_DECLARES[@]}"; do
    [ "${e%%|*}" = "$1" ] && { reste="${e#*|}"; echo "${reste%%|*}"; return 0; }
  done
  return 1
}

exception_de() {
  local e
  for e in "${EXCEPTIONS_PLAFOND[@]}"; do
    [ "${e%%|*}" = "$1" ] && { echo "${e#*|}"; return 0; }
  done
  return 1
}

#  Plafond d'un chemin selon sa nature ; RIEN pour une extension hors règle —
#  et la sortie le dit (« NON MESURÉ ») plutôt que de laisser croire à
#  l'exhaustivité (`standards/04`).
plafond_de() {
  case "$1" in
    *.py|*.ts|*.js|*.mjs|*.svelte|*.sh) echo "$PLAFOND" ;;
    .github/workflows/*.yml)            echo "$PLAFOND" ;;
    *.css)                              echo "$PLAFOND_STYLE" ;;
    .claude/skills/*.md)                echo "$PLAFOND" ;;
  esac
}

#  Lit des lignes « <lignes> <chemin> » (la sortie de `wc -l`) et rend celles
#  qui dépassent le plafond de leur nature. Fonction PURE : c'est elle que
#  l'auto-test exerce, sans dépôt ni fichier.
hors_plafond() {
  local n f p
  while read -r n f; do
    [ "$f" = "total" ] && continue        # ligne de cumul de `wc`
    p=$(plafond_de "$f")
    [ -n "$p" ] || continue
    exception_de "$f" >/dev/null && continue    # décision écrite, vérifiée par exceptions_inutiles
    p=$(plafond_declare_de "$f" || echo "$p")    # plafond déclaré : la longueur du jour (#2910)
    [ "$n" -gt "$p" ] && echo "  $f : $n lignes (plafond $p)"
  done
  return 0
}

#  Les exceptions qui ne servent plus : le fichier est revenu sous son plafond, ou
#  n'est plus mesuré. Même entrée que `hors_plafond` ; fonction PURE.
exceptions_inutiles() {
  local mesures e f p n
  mesures=$(cat)
  for e in "${EXCEPTIONS_PLAFOND[@]}"; do
    f="${e%%|*}"
    p=$(plafond_de "$f")
    n=$(printf '%s\n' "$mesures" | awk -v f="$f" '$2 == f { print $1 }')
    if [ -z "$n" ]; then
      echo "  $f : exception sur un fichier absent des mesures"
    elif [ -n "$p" ] && [ "$n" -le "$p" ]; then
      echo "  $f : $n lignes, sous le plafond $p — l'exception ne sert plus"
    fi
  done
  return 0
}
plafonds_inutiles() {
  local mesures e f n
  mesures=$(cat)
  for e in "${PLAFONDS_DECLARES[@]}"; do
    f="${e%%|*}"
    n=$(printf '%s\n' "$mesures" | awk -v f="$f" '$2 == f { print $1 }')
    if [ -z "$n" ]; then
      echo "  $f : plafond déclaré sur un fichier absent des mesures"
    elif [ "$n" -le "$PLAFOND" ]; then
      echo "  $f : $n lignes, sous le plafond $PLAFOND — le plafond déclaré ne sert plus"
    fi
  done
  return 0
}

#  Les fichiers SATURÉS (#3459) : même entrée que `hors_plafond`, fonction PURE.
#  Seuls ceux que juge le plafond de 500 lignes — ni les feuilles de style, ni
#  l'exception nominative, ni un plafond déclaré.
satures() {
  local n f
  while read -r n f; do
    [ "$f" = "total" ] && continue
    [ "$(plafond_de "$f")" = "$PLAFOND" ] || continue
    exception_de "$f" >/dev/null && continue
    plafond_declare_de "$f" >/dev/null && continue
    [ "$n" -gt "$SEUIL_SATURE" ] && echo "  $f : $n lignes"
  done
  return 0
}
#  Le verdict du plafond décroissant : `juger_satures <plafond>` sur la sortie de
#  `satures`. Rend 0 au plafond pile, 1 au-dessus comme au-dessous, et le dit.
juger_satures() {
  local liste nb
  liste=$(cat)
  nb=$(printf '%s\n' "$liste" | grep -c .)
  if [ "$nb" -gt "$1" ]; then
    printf "::error::Modularité — %s fichiers saturés (plus de %s lignes), plafond %s : un fichier de plus colle au plafond.\n%s\n" \
      "$nb" "$SEUIL_SATURE" "$1" "$liste"
    printf "Découper par notion le fichier qui vient d'y entrer, ou un autre de la liste (#3459).\n"
    return 1
  fi
  if [ "$nb" -lt "$1" ]; then
    printf "::error::Modularité — %s fichiers saturés, sous le plafond de %s : le baisser à %s dans ce lot (PLAFOND_SATURES).\n" \
      "$nb" "$1" "$nb"
    return 1
  fi
  echo "✓ Fichiers saturés (plus de $SEUIL_SATURE lignes) : $nb, au plafond — aucun ajouté."
}

if [ "${1:-}" = "--selftest" ]; then
  st=0
  t() { r=$(printf '%s\n' "$2" | hors_plafond); [ "$r" = "$3" ] && echo "PASS  $1" \
        || { echo "FAIL  $1  attendu=[$3] obtenu=[$r]"; st=1; }; }
  t "code pile au plafond"            "500 api/app/a.py"         ""
  t "code un cran au-dessus"          "501 api/app/a.py"         "  api/app/a.py : 501 lignes (plafond 500)"
  t "composant Svelte au-dessus"      "730 front/x/+page.svelte" "  front/x/+page.svelte : 730 lignes (plafond 500)"
  t "script shell au-dessus"          "565 scripts/c.sh"         "  scripts/c.sh : 565 lignes (plafond 500)"
  #  #499 — les styles ont LEUR plafond : 1 160 lignes passent, pas 1 501.
  t "feuille de style sous le sien"   "1160 front/src/app.css"   ""
  t "feuille de style au-dessus"      "1501 front/src/app.css"   "  front/src/app.css : 1501 lignes (plafond 1500)"
  t "extension hors règle ignorée"    "9000 docs/manuel.html"    ""
  t "ligne de cumul de wc ignorée"    "99999 total"              ""
  #  Un chemin à espace reste entier : `read` lui laisse tout le reste de la ligne.
  t "chemin avec une espace"          "600 front/a b.ts"         "  front/a b.ts : 600 lignes (plafond 500)"
  #  #1547 — un workflow se mesure ; `ci.yml` seul est admis, par décision écrite.
  t "ci.yml admis (exception)"        "2269 .github/workflows/ci.yml"    ""
  t "autre workflow au-dessus"        "600 .github/workflows/autre.yml"  "  .github/workflows/autre.yml : 600 lignes (plafond 500)"
  t "autre workflow sous le plafond"  "120 .github/workflows/autre.yml"  ""
  #  #2910 — une skill se mesure ; une skill déjà longue a son plafond du jour.
  t "skill au-dessus de 500"          "640 .claude/skills/x/SKILL.md"    "  .claude/skills/x/SKILL.md : 640 lignes (plafond 500)"
  t "annexe de skill sous 500"        "420 .claude/skills/x/CADRE.md"    ""
  t "skill longue à son plafond"      "700 .claude/skills/ux-patterns/ARBITRAGES.md" ""
  t "skill longue qui grossit"        "701 .claude/skills/ux-patterns/ARBITRAGES.md" "  .claude/skills/ux-patterns/ARBITRAGES.md : 701 lignes (plafond 700)"
  u() { r=$(printf '%s\n' "$2" | exceptions_inutiles); [ "$r" = "$3" ] && echo "PASS  $1" \
        || { echo "FAIL  $1  attendu=[$3] obtenu=[$r]"; st=1; }; }
  u "exception qui sert"              "2269 .github/workflows/ci.yml"    ""
  u "exception revenue sous le plafond" "400 .github/workflows/ci.yml"   "  .github/workflows/ci.yml : 400 lignes, sous le plafond 500 — l'exception ne sert plus"
  u "exception sur un fichier disparu"  "40 front/a.ts"                  "  .github/workflows/ci.yml : exception sur un fichier absent des mesures"
  v() { r=$(printf '%s\n' "$2" | plafonds_inutiles | grep -F "$3"); [ -n "$r" ] && echo "PASS  $1" \
        || { echo "FAIL  $1  attendu une ligne contenant [$3]"; st=1; }; }
  v "plafond d'une skill revenue sous 500" "480 .claude/skills/ux-patterns/ARBITRAGES.md" "ARBITRAGES.md : 480 lignes, sous le plafond 500"
  v "plafond d'une skill disparue"         "40 front/a.ts"                         "ARBITRAGES.md : plafond déclaré sur un fichier absent"
  #  #3459 — les fichiers saturés : au-dessus de 480 lignes, dans la portée du plafond de 500.
  s() { r=$(printf '%s\n' "$2" | satures); [ "$r" = "$3" ] && echo "PASS  $1" \
        || { echo "FAIL  $1  attendu=[$3] obtenu=[$r]"; st=1; }; }
  s "480 lignes : pas saturé"          "480 front/a.svelte"               ""
  s "481 lignes : saturé"              "481 front/a.svelte"               "  front/a.svelte : 481 lignes"
  s "skill à 490 : saturée"            "490 .claude/skills/x/SKILL.md"    "  .claude/skills/x/SKILL.md : 490 lignes"
  s "feuille de style hors compte"     "900 front/src/styles/x.css"       ""
  s "extension hors règle"             "490 docs/manuel.html"             ""
  s "ci.yml hors compte (exception)"   "3232 .github/workflows/ci.yml"    ""
  s "plafond déclaré hors compte"      "673 .claude/skills/ux-patterns/ARBITRAGES.md" ""
  j() { r=$(printf '%s' "$2" | juger_satures "$3"); c=$?
        if [ "$c" = "$4" ] && grep -qF -- "$5" <<<"$r"; then echo "PASS  $1"
        else echo "FAIL  $1  code=$c sortie=[$r]"; st=1; fi; }
  deux=$'  front/a.svelte : 481 lignes\n  api/b.py : 499 lignes'
  j "au plafond pile : vert"           "$deux" 2 0 "au plafond"
  j "un de plus : refusé, et nommé"    "$deux" 1 1 "api/b.py : 499 lignes"
  j "un de moins : baisser le plafond" "$deux" 3 1 "le baisser à 2"
  j "aucun saturé, plafond 0 : vert"   ""      0 0 "au plafond"
  [ $st -eq 0 ] && echo "== TOUS OK ==" || echo "== ÉCHECS =="
  exit $st
fi

#  ⚠️ L'ARBRE DE TRAVAIL, fichiers non suivis compris (hors .gitignore) : en
#  local, ce contrôle doit mesurer ce qu'on s'apprête à committer — un fichier
#  neuf pas encore ajouté resterait sinon invisible. Vécu le 08/08/2026 : un
#  contrôle qui ne lisait que les commits a rendu vert trois fois pendant que la
#  CI échouait.
#  Un seul `wc` pour tous les fichiers : un sous-processus par fichier prenait
#  plus de deux minutes sous Windows. Les extensions filtrées ici sont celles de
#  `plafond_de` ; une extension qu'il ignore serait de toute façon écartée par
#  `hors_plafond`, donc les deux listes ne peuvent pas se contredire.
if ! LISTE=$(git ls-files -z --cached --others --exclude-standard 2>&1 | tr '\0' '\n'); then
  echo "::error::Modularité INCONNUE — git ls-files a échoué : $LISTE"
  exit 2
fi
MESURES=$(printf '%s\n' "$LISTE" | grep -E '\.(py|ts|js|mjs|svelte|sh|css)$|^\.github/workflows/.*\.yml$|^\.claude/skills/.*\.md$' \
  | while IFS= read -r f; do [ -f "$f" ] && printf '%s\0' "$f"; done \
  | xargs -0 wc -l | grep -v ' total$')

#  🔴 CAS ZÉRO : une liste vide n'est pas un vert, c'est un contrôle qui n'a
#  rien regardé (`standards/04` §2). Le dépôt compte des centaines de fichiers
#  de code : en mesurer moins de cent, c'est que la lecture a échoué.
nb=$(printf '%s\n' "$MESURES" | grep -c .)
if [ "$nb" -lt 100 ]; then
  echo "::error::Modularité INCONNUE — seulement $nb fichier(s) mesuré(s) : la liste est tronquée."
  exit 2
fi

fautifs=$(printf '%s\n' "$MESURES" | hors_plafond)
inutiles=$(printf '%s\n' "$MESURES" | exceptions_inutiles; printf '%s\n' "$MESURES" | plafonds_inutiles)
if [ -n "$inutiles" ]; then
  printf "::error::Modularité — exception(s) de plafond devenue(s) inutile(s) (à retirer de EXCEPTIONS_PLAFOND) :\n%s\n" "$inutiles"
  exit 1
fi
if [ -n "$fautifs" ]; then
  printf "::error::Modularité (rang 1) — fichier(s) au-dessus de leur plafond :\n%s\n" "$fautifs"
  printf "\nDécouper — et factoriser d'abord s'il y a de la copie : scinder un fichier\n"
  printf "plein de doublons ne fait que les répartir (standards/02 §6).\n"
  exit 1
fi
printf '%s\n' "$MESURES" | satures | juger_satures "$PLAFOND_SATURES" || exit 1
echo "✓ Modularité : $nb fichiers mesurés, aucun au-dessus de son plafond (code $PLAFOND l. · styles $PLAFOND_STYLE l.)."
echo "  Admis par décision écrite (EXCEPTIONS_PLAFOND) : ${EXCEPTIONS_PLAFOND[*]%%|*}"
echo "  Plafonds déclarés (skills déjà longues, #2910) : ${PLAFONDS_DECLARES[*]%%|*}"
echo "  NON MESURÉ, faute de règle : .html .json .sql, les .md hors skills, les .yml hors workflows, et toute autre extension."
