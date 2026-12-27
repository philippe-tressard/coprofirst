#!/bin/bash
# =============================================================================
#  lib-precheck-site.sh — point 26 du pré-check : les pages de coprofirst.fr
#                         disent-elles encore vrai APRÈS ce lot ? (#4219)
#
#  Le site recopie du code des chiffres, des libellés et la liste des données d'un
#  compte. Le 26/12/2026 et deux fois le 27, une mise en ligne a démenti une page, et
#  c'est la PR « version affichée » du site, rouge derrière elle, qui l'a appris. Le
#  contrôle existe là-bas (`verifier-faits-produit.py`), mais il ne lit que `main` :
#  après la fusion. Ici il juge l'arbre du LOT (HEAD), avec `main` des deux apps et le
#  `main` du site, avant.
#
#  ÉCART et non FAIL : la page se prépare dans le dépôt du site, avant la mise en
#  ligne ; le lot n'a rien à corriger. Un texte juridique servi garde l'accord de
#  Philippe, au mot près. Copie locale absente, ou `main` distant illisible : INCONNU.
#
#  Sourcé par `scripts/poste/precheck-mep.sh`, qui fournit `rapporter`.
#  Autotest : bash scripts/lib/lib-precheck-site.sh --selftest
# =============================================================================

LIBELLE_SITE="Pages de coprofirst.fr vraies après ce lot"

#  Le clone d'un dépôt du produit, voisin du nôtre, reconnu à son ORIGINE et non à son
#  nom de dossier. Vide s'il n'y en a pas. $1 = nom du dépôt, $2 = dossier des clones.
clone_du_produit() {
  local d
  for d in "$2"/*/; do
    case "$(git -C "$d" remote get-url origin 2>/dev/null)" in
      */"$1"|*/"$1".git) printf '%s' "${d%/}"; return ;;
    esac
  done
}

#  Le verdict, isolé pour être testable. (PURE)  $1 = code du contrôle, $2 = sa sortie
verdict_pages_site() {
  local cle n suite
  case "$1" in
    0) case "$2" in *conforme*) echo "OK $(tail -1 <<<"$2" | sed 's/^[^:]*: //')" ;; *) echo "INCONNU contrôle muet" ;; esac; return ;;
    1) cle="ÉCART : "; suite="ECART %s phrase(s) démentie(s), page du site à préparer avant la mise en ligne" ;;
    *) cle="INCONNU : "; suite="INCONNU %s fait(s) illisible(s)" ;;
  esac
  n=$(grep -c "^$cle" <<<"$2")
  [ "$n" -gt 0 ] || { echo "INCONNU contrôle du site en erreur (code $1)"; return; }
  #  Un fait illisible n'efface pas une page démentie à côté : les deux se disent.
  [ "$1" = 1 ] || ! grep -q "^ÉCART : " <<<"$2" || suite="$suite, et $(grep -c "^ÉCART : " <<<"$2") démenti(s) (« $(grep -m1 "^ÉCART : " <<<"$2" | sed 's/^ÉCART : //; s/%/%%/g' | cut -c1-200) »)"
  # shellcheck disable=SC2059  # le format est choisi ci-dessus
  printf "$suite — %s\n" "$n" "$(grep -m1 "^$cle" <<<"$2" | sed "s/^$cle//" | cut -c1-400)"
}

#  $1 = dossier des clones, $2 = racine du lot → « VERDICT détail »
juger_pages_site() {
  local tmp depot clone cible sortie code
  tmp=$(mktemp -d) || { echo "INCONNU dossier temporaire refusé"; return; }
  # shellcheck disable=SC2064  # le chemin se fige maintenant
  trap "rm -rf '$tmp'" RETURN
  mkdir -p "$tmp/racine/coprofirst"
  git -C "$2" archive HEAD 2>/dev/null | tar -x -C "$tmp/racine/coprofirst" 2>/dev/null
  [ "${PIPESTATUS[0]}" -eq 0 ] || { echo "INCONNU arbre du lot illisible"; return; }
  for depot in coprofirst-site coprofirst-ios coprofirst-android; do
    clone=$(clone_du_produit "$depot" "$1")
    [ -n "$clone" ] || { echo "INCONNU aucune copie de $depot dans $1"; return; }
    git -C "$clone" fetch -q origin main 2>/dev/null || { echo "INCONNU main de $depot illisible chez GitHub"; return; }
    cible="$tmp/racine/$depot"; [ "$depot" = coprofirst-site ] && cible="$tmp/site"
    mkdir -p "$cible"
    git -C "$clone" archive refs/remotes/origin/main 2>/dev/null | tar -x -C "$cible" 2>/dev/null
    [ "${PIPESTATUS[0]}" -eq 0 ] || { echo "INCONNU arbre de $depot illisible"; return; }
  done
  [ -f "$tmp/site/scripts/verifier-faits-produit.py" ] || { echo "INCONNU contrôle absent du site"; return; }
  sortie=$(python3 "$tmp/site/scripts/verifier-faits-produit.py" --racine "$tmp/racine" 2>&1); code=$?
  verdict_pages_site "$code" "$sortie"
}

precheck_point_site() {
  local commun sortie
  commun=$(git -C "$RACINE_DEPOT" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
  sortie=$(juger_pages_site "$(dirname "$(dirname "$commun")")" "$RACINE_DEPOT")
  rapporter 26 "${sortie%% *}" "$LIBELLE_SITE" "${sortie#* }"
}

#  ── Auto-test : de vrais dépôts jetables, un contrôle de site réduit à un fait ──
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  echecs=0; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
  export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
  g() { git -C "$1" -c user.name=x -c user.email=x@example.com -c commit.gpgsign=false "${@:2}" >/dev/null 2>&1; }
  attendu() {   # verdict attendu, libellé, fragment exigé, commande…
    local att="$1" lib="$2" dit="$3" obtenu; shift 3; obtenu=$("$@")
    case "$obtenu" in "$att "*"$dit"*) echo "PASS  $lib → ${obtenu:0:90}" ;;
      *) echo "FAIL  $lib  attendu=$att …$dit… obtenu=$obtenu"; echecs=$((echecs + 1)) ;; esac
  }
  for d in coprofirst-site coprofirst-ios coprofirst-android; do
    git init -q --bare -b main "$T/distant/$d.git"; git init -q -b main "$T/clones/dossier-$d"
    g "$T/clones/dossier-$d" remote add origin "$T/distant/$d.git"
  done
  SITE_T="$T/clones/dossier-coprofirst-site"; mkdir -p "$SITE_T/scripts"; echo 30 > "$SITE_T/page"
  cat > "$SITE_T/scripts/verifier-faits-produit.py" <<'PY'
import pathlib, sys
racine, ici = pathlib.Path(sys.argv[2]), pathlib.Path(__file__).resolve().parent.parent
if not all((racine / d / "jours").is_file() for d in ("coprofirst", "coprofirst-ios", "coprofirst-android")):
    print("INCONNU : source absente"); sys.exit(2)
code, page = (racine / "coprofirst" / "jours").read_text().strip(), (ici / "page").read_text().strip()
if code != page:
    print(f"ÉCART : la page dit {page} jours, le code {code}"); sys.exit(1)
print("verifier-faits-produit : conforme (1 fait)")
PY
  git init -q -b main "$T/lot"; echo 30 > "$T/lot/jours"; g "$T/lot" add -A; g "$T/lot" commit -m un
  for d in site ios android; do
    [ "$d" = site ] || echo 1 > "$T/clones/dossier-coprofirst-$d/jours"
    g "$T/clones/dossier-coprofirst-$d" add -A; g "$T/clones/dossier-coprofirst-$d" commit -m un; g "$T/clones/dossier-coprofirst-$d" push origin main
  done
  attendu OK "le lot ne dément rien" "conforme" juger_pages_site "$T/clones" "$T/lot"
  echo 60 > "$T/lot/jours"
  attendu OK "ce qui n'est pas committé n'est pas le lot" "conforme" juger_pages_site "$T/clones" "$T/lot"
  g "$T/lot" commit -am deux
  attendu ECART "le lot dément une page : la phrase est dite" "la page dit 30 jours, le code 60" juger_pages_site "$T/clones" "$T/lot"
  #  La page préparée compte dès qu'elle est sur le main DISTANT du site, jamais avant.
  echo 60 > "$SITE_T/page"; g "$SITE_T" commit -am page
  attendu ECART "une page prête mais pas publiée" "30 jours" juger_pages_site "$T/clones" "$T/lot"
  g "$SITE_T" push origin main; g "$SITE_T" reset --soft HEAD~1
  attendu OK "la page publiée, le clone en retard" "conforme" juger_pages_site "$T/clones" "$T/lot"
  mv "$T/distant/coprofirst-ios.git" "$T/distant/parti"
  attendu INCONNU "GitHub muet" "coprofirst-ios illisible" juger_pages_site "$T/clones" "$T/lot"
  rm -rf "$SITE_T"
  attendu INCONNU "aucune copie du site" "aucune copie de coprofirst-site" juger_pages_site "$T/clones" "$T/lot"
  attendu INCONNU "arbre du lot illisible" "arbre du lot" juger_pages_site "$T/clones" "$T/absent"
  attendu INCONNU "le contrôle plante : rien n'est vert" "code 1" verdict_pages_site 1 "Traceback (most recent call last)"
  attendu INCONNU "un INCONNU du contrôle le reste" "motif introuvable" verdict_pages_site 2 "INCONNU : motif introuvable"
  attendu INCONNU "un INCONNU ne cache pas un écart" "1 démenti(s) (« la page dit 100 % »)" verdict_pages_site 2 $'INCONNU : motif\nÉCART : la page dit 100 %'
  attendu INCONNU "code 0 sans un mot" "muet" verdict_pages_site 0 ""
  [ $echecs -eq 0 ] && echo "== TOUS OK ==" || echo "== ÉCHECS =="
  exit $echecs
fi
