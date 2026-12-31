#!/bin/bash
# =============================================================================
#  veille-securite.sh — la VEILLE nocturne des vulnérabilités (workflow
#  `veille-securite.yml`) : ce que chaque étape a rendu, et à qui le dire
#
#  ── POURQUOI ─────────────────────────────────────────────────────────────────
#
#  La CI audite les dépendances (pip-audit, `npm run lint:audit`) À CHAQUE PR —
#  c'est-à-dire quand le code change. Un avis publié ENTRE deux PR n'est vu par
#  personne : une semaine sans lot, c'est une semaine où une faille connue de
#  tous tourne en production sans qu'un seul contrôle ait pu la voir. Depuis
#  2026, les exploitations automatisées suivent les avis publics en heures.
#  Ce workflow rejoue donc chaque nuit, SUR `main` TEL QU'IL TOURNE :
#    1. l'audit Python (le même script que la CI, mêmes exceptions nominatives) ;
#    2. l'audit Node du front (le même `lint:audit`), et les alertes Dependabot par la règle
#       du point 24 : le registre npm suit GitHub avec plus d'une heure de retard (#4395) ;
#    3. l'analyse des QUATRE images publiées pour ce commit (Trivy : paquets du
#       système et des langages, CRITICAL et HIGH corrigeables) — ce que
#       pip-audit et npm ne voient pas : Debian, OpenSSL, Caddy, Node lui-même ;
#    4. la vérification de leur attestation de provenance (Sigstore,
#       `images.yml`) : l'image que les nœuds tirent est bien celle que la CI
#       a construite depuis ce dépôt.
#
#  ── À QUI ────────────────────────────────────────────────────────────────────
#
#  Un workflow rouge que personne ne regarde est un contrôle sans destinataire
#  (`standards/07` §1). Le résultat va dans UNE issue du dépôt, « Veille sécurité
#  nocturne », étiquette `securite` : ouverte au premier rouge, commentée chaque
#  nuit tant qu'il dure, fermée quand tout est revenu au vert — jamais une
#  issue par nuit, jamais un rouge silencieux. Les décisions sont pures et
#  auto-testées ; `gh` ne sert qu'à la fin.
#
#  ── INCONNU : une étape qui n'a pas pu mesurer (#3552) ──────────────────────
#
#  Le 14/12/2026, `main` est passé à v3.151.8 à 04:38 UTC ; la veille de 04:41 a
#  lu les images de ce commit pendant que leurs jobs « Publier » attendaient encore
#  un exécuteur (publiées de 04:51 à 05:02, run « Images » conclu à 05:11 : dans
#  la borne de 45 min, cette veille aurait lu les vraies). Trivy a lu une image absente,
#  l'attestation a répondu MANIFEST_UNKNOWN : faux rouge, issue ouverte, alerte
#  « CI rouge ». Ce n'était pas une vulnérabilité, mais une course.
#  La règle (`standards/04` §1 : un contrôle qui ne peut pas s'exécuter ne rend
#  jamais OK — ni, ici, un faux rouge) :
#    1. La veille ATTEND la publication des images de SON commit (`github.sha`) :
#       elle lit le run du workflow « Images » de ce commit (`gh run list
#       --commit`, droit `actions: read`), toutes les VEILLE_PAS secondes, au plus
#       la borne que le workflow passe (`publication`). Un run réussi : les images
#       sont publiées ET attestées (`images.yml`, job `publier`), Trivy et
#       l'attestation les lisent. Jamais l'image d'un autre commit à sa place.
#    2. Run en échec, absent, illisible, ou encore en cours à la borne : les étapes
#       trivy-* et attestation rendent INCONNU (code `inconnu`), avec le motif
#       « images de <sha> non publiées à <HH:MM> UTC : <raison> ». Jamais vert,
#       jamais rouge. Attendre seul laisserait la course, repoussée à la borne ;
#       INCONNU seul rendrait aveugle toute veille qui suit de près une MEP (la
#       fenêtre de MEP reprend à 03:30 UTC l'hiver) : les deux, donc.
#    3. Dans l'issue : un INCONNU se SIGNALE, il ne ferme rien et ne compte pas
#       comme un retour au vert. Issue ouverte → commentée (titre remis à jour) ;
#       aucune issue → ouverte sous le titre « … : INCONNU — <étapes> », jamais
#       sous celui d'un rouge, et fermée par la première veille toute verte. Un
#       INCONNU a donc un lecteur (`standards/07` §1), même seul.
#    4. Le code de sortie ne compte que les rouges : un INCONNU seul rend 0 et
#       n'ouvre pas de « CI rouge » (`signaler_echec_ci.py`) ; il s'annonce dans
#       le journal du run (`::warning::`) et dans l'issue. Un run vert qui porte
#       cet avertissement n'est PAS la preuve d'un retour au vert : une issue
#       « CI rouge » ou de veille se ferme sur un passage sans INCONNU.
#    5. Une étape ABSENTE du dossier (workflow interrompu) reste un ROUGE : c'est
#       la veille qui a cassé, et rien ne dit pourquoi. INCONNU exige son marqueur
#       explicite et son motif.
#  Une attente tient le groupe de concurrence `veille-securite` : la veille que
#  `conduire-mep.sh` relance après « Déployé: » attend la fin de celle-ci. GitHub
#  ne garde qu'UN run en attente par groupe : un troisième lancement remplacerait
#  (annulerait) le deuxième, jamais celui qui tourne.
#
#  Usage (dans le workflow) :
#    <commande> | bash scripts/ci/veille-securite.sh etape <dossier> <nom> <code>
#      — la sortie par l'ENTRÉE STANDARD, jamais en argument : celle de Trivy
#        dépasse la limite d'une ligne de commande (« Argument list too long »,
#        première veille du 30/10/2026, étape tuée avant d'avoir rien écrit) ;
#        `<code>` vaut `inconnu` pour une étape qui n'a pas pu mesurer
#    bash scripts/ci/veille-securite.sh publication <sha> <borne_min> <fichier_motif>
#      — attend la publication des images de <sha> ; écrit « publiees=true|false »
#    bash scripts/ci/veille-securite.sh trivy <dossier> <publiees> <fichier_motif> <service>=<outcome>…
#    bash scripts/ci/veille-securite.sh alertes <dossier> < la ligne du point 24
#    bash scripts/ci/veille-securite.sh rapport <dossier> <sha>   — le commit audité, `github.sha`
#    bash scripts/ci/veille-securite.sh --selftest
# =============================================================================
set -uo pipefail

VEILLE_TITRE="Veille sécurité nocturne"
VEILLE_ETIQUETTE="securite"
#: Les étapes attendues, dans l'ordre du rapport. Une étape ABSENTE du dossier
#: (jamais lancée, workflow interrompu) est un rouge ; INCONNU s'écrit (règle 5).
VEILLE_ETAPES="python node node-bridge dependabot trivy-api trivy-front trivy-caddy trivy-whatsapp-bridge attestation"
#: Combien de lignes de la sortie d'une étape rouge entrent dans l'issue.
VEILLE_LIGNES=40
#: Le workflow qui publie et atteste les images d'un commit de `main`.
VEILLE_WORKFLOW_IMAGES="images.yml"
#: Secondes entre deux lectures de son run (la borne est passée par le workflow).
VEILLE_PAS=30

# ── Décisions PURES ──────────────────────────────────────────────────────────

#  $1 = le dossier · $2 = l'étape → vert | inconnu | absente | rouge <code>
veille_etat() {
    local rc
    rc=$(cat "${1:-}/${2:-}.rc" 2>/dev/null)
    case "$rc" in
        0)       echo vert ;;
        inconnu) echo inconnu ;;
        '')      echo absente ;;
        *)       echo "rouge $rc" ;;
    esac
}

#  $1 = le dossier des résultats (<nom>.rc, <nom>.txt) → les étapes rouges ou
#  absentes, dans l'ordre, sur stdout (« python trivy-api ») ; un INCONNU n'y est pas.
veille_rouges() {
    local e rouges=""
    for e in $VEILLE_ETAPES; do
        case "$(veille_etat "${1:-}" "$e")" in vert|inconnu) ;; *) rouges="$rouges${rouges:+ }$e" ;; esac
    done
    printf '%s' "$rouges"
}

#  $1 = le dossier → les étapes INCONNU, dans l'ordre
veille_inconnues() {
    local e inconnues=""
    for e in $VEILLE_ETAPES; do
        [ "$(veille_etat "${1:-}" "$e")" = inconnu ] && inconnues="$inconnues${inconnues:+ }$e"
    done
    printf '%s' "$inconnues"
}

#  $1 = le dossier · $2 = le commit audité → le corps Markdown de l'issue ou du commentaire
veille_corps() {
    local dossier=${1:-} sha=${2:-?} e v etat titre
    printf '## Veille du %s — `main` à %s\n\n' "$(date -u +%Y-%m-%d)" "${sha:0:12}"
    printf '| Étape | Résultat |\n|---|---|\n'
    for e in $VEILLE_ETAPES; do
        v=$(veille_etat "$dossier" "$e")
        case "$v" in
            vert)    etat="✅ vert" ;;
            inconnu) etat="⚠️ INCONNU (non mesurée : ni vert ni rouge)" ;;
            absente) etat="⚠️ non lancée (rouge : jamais vert)" ;;
            *)       etat="❌ rouge (code ${v#rouge })" ;;
        esac
        printf '| %s | %s |\n' "$e" "$etat"
    done
    for e in $VEILLE_ETAPES; do
        case "$(veille_etat "$dossier" "$e")" in
            vert|absente) continue ;;
            inconnu) titre="pourquoi INCONNU" ;;
            *)       titre="fin de la sortie" ;;
        esac
        printf '\n<details><summary>%s — %s</summary>\n\n```\n' "$e" "$titre"
        tail -n "$VEILLE_LIGNES" "$dossier/$e.txt" 2>/dev/null | sed 's/`/'"'"'/g'
        printf '```\n</details>\n'
    done
    printf '\nRègle : `scripts/ci/veille-securite.sh` ; exceptions nominatives : `api/scripts/check_audit_python.py`, `front/audit-exceptions.json`.\n'
}

#  $1 = les rouges · $2 = le numéro de l'issue ouverte (vide : aucune) · $3 = les INCONNU
#  → ouvrir | commenter | fermer | rien. Un INCONNU ne ferme jamais (règle 3).
veille_decision() {
    local rouges=${1:-} issue=${2:-} inconnues=${3:-}
    if [ -n "$rouges$inconnues" ]; then
        [ -n "$issue" ] && echo commenter || echo ouvrir
    else
        [ -n "$issue" ] && echo fermer || echo rien
    fi
}

#  $1 = les rouges · $2 = les INCONNU → le titre de l'issue ; un rouge prime
veille_titre() {
    if [ -n "${1:-}" ]; then echo "$VEILLE_TITRE : $1"; else echo "$VEILLE_TITRE : INCONNU — ${2:-}"; fi
}

#  $1 = les runs « Images » du commit, un « <status> <conclusion> » par ligne, ou
#  « aucun », ou « illisible » (une lecture vide l'est aussi : jamais « aucun run »)
#  · $2 = secondes écoulées · $3 = la borne en secondes
#  → publiees | attendre <raison> | inconnu <raison>. Un run réussi suffit.
veille_publication() {
    local runs=${1:-} ecoule=${2:-0} borne=${3:-0} raison
    case "$runs" in
        ''|illisible) raison="runs Images illisibles" ;;
        aucun)        raison="aucun run Images pour ce commit" ;;
        *)
            grep -qx 'completed success' <<< "$runs" && { echo publiees; return; }
            if grep -qv '^completed ' <<< "$runs"; then
                raison="run Images en cours"
            else
                echo "inconnu run Images conclu $(awk '{print $2}' <<< "$runs" | sort -u | paste -sd, -)"; return
            fi ;;
    esac
    if [ "$ecoule" -ge "$borne" ]; then echo "inconnu $raison, borne de $((borne / 60)) min atteinte"; else echo "attendre $raison"; fi
}

#  $1 = publiees (true, sinon non publiées ou non jugé) · $2 = l'`outcome` de
#  l'étape Trivy → 0 | 1 | inconnu. Jamais un rouge sur une image non publiée.
veille_rc_image() {
    [ "${1:-}" = true ] || { echo inconnu; return; }
    [ "${2:-}" = success ] && echo 0 || echo 1
}

#  $1 = la ligne du point 24 (`reprendre-dependabot.py --alertes`) → 0 | 1 | inconnu.
#  ÉCART : corrigée sur `main`, en attente de ré-analyse. Ligne vide ou étrangère : INCONNU.
veille_rc_alertes() {
    case "${1:-}" in OK\ *|ECART\ *) echo 0 ;; FAIL\ *) echo 1 ;; *) echo inconnu ;; esac
}

# ── Les effets de bord (gh), isolés ──────────────────────────────────────────
veille_issue_ouverte() {
    gh issue list --state open --label "$VEILLE_ETIQUETTE" --search "in:title \"$VEILLE_TITRE\"" \
        --json number --jq '.[0].number // empty' 2>/dev/null
}

#  $1 = dossier · $2 = le commit audité, celui dont la publication, Trivy et
#  l'attestation ont lu les images (`github.sha`). Une seule source : le rapport ne
#  relit pas le dépôt, il n'annonce jamais un autre commit que celui analysé.
veille_rapport() {
    local dossier=${1:-} sha=${2:-} rouges inconnues issue corps decision titre
    [ -n "$sha" ] || { echo "veille_rapport : commit audité absent — rien n'est écrit" >&2; return 2; }
    rouges=$(veille_rouges "$dossier")
    inconnues=$(veille_inconnues "$dossier")
    issue=$(veille_issue_ouverte)
    corps=$(veille_corps "$dossier" "$sha")
    decision=$(veille_decision "$rouges" "$issue" "$inconnues")
    titre=$(veille_titre "$rouges" "$inconnues")
    echo "rouges : ${rouges:-aucune} · INCONNU : ${inconnues:-aucune} · issue ouverte : ${issue:-aucune} → $decision"
    [ -z "$inconnues" ] || echo "::warning::Veille sécurité : INCONNU pour $inconnues — ni vert ni rouge ; le motif est dans l'issue"
    case "$decision" in
        ouvrir)
            gh label create "$VEILLE_ETIQUETTE" --color B60205 --description "Sécurité : vulnérabilité, durcissement, veille" --force >/dev/null 2>&1 || true
            gh issue create --title "$titre" --label "$VEILLE_ETIQUETTE" --body "$corps" ;;
        commenter)
            #  Le titre suit l'état : une issue ouverte sur un INCONNU qui devient rouge le dit.
            gh issue edit "$issue" --title "$titre"
            gh issue comment "$issue" --body "$corps" ;;
        fermer)
            gh issue comment "$issue" --body "$corps"$'\n\n'"Tout est revenu au vert : fermée par la veille."
            gh issue close "$issue" --reason completed ;;
        rien) ;;
    esac
    [ -z "$rouges" ]
}

#  $1 = le commit → ses runs « Images », un « <status> <conclusion> » par ligne, ou
#  « aucun » ; RIEN si la lecture échoue (la décision le lit comme illisible).
veille_lire_runs() {
    gh run list --workflow "$VEILLE_WORKFLOW_IMAGES" --commit "${1:-}" --limit 20 --json status,conclusion \
        --jq 'if length == 0 then "aucun" else .[] | "\(.status) \(.conclusion)" end' 2>/dev/null
}

#  $1 = le commit · $2 = la borne (minutes) · $3 = le fichier du motif
#  → « publiees=true » ou « publiees=false » sur stdout (pour `$GITHUB_OUTPUT`), le
#  motif dans $3, chaque changement d'état sur stderr. Ne rend jamais d'erreur : la
#  décision est dans la sortie.
veille_attendre_publication() {
    local sha=${1:-} borne=${2:-0} motif=${3:-/dev/null} debut=$SECONDS runs v avant=""
    case "$borne" in ''|*[!0-9]*) borne=0 ;; esac
    while :; do
        runs=$(veille_lire_runs "$sha") || runs=illisible
        v=$(veille_publication "$runs" $((SECONDS - debut)) $((borne * 60)))
        [ "$v" = "$avant" ] || echo "publication de ${sha:0:12} : $v" >&2
        avant=$v
        case "$v" in
            publiees)
                echo "images de ${sha:0:12} publiées" > "$motif"; echo publiees=true; return 0 ;;
            inconnu\ *)
                echo "images de ${sha:0:12} non publiées à $(date -u +%H:%M) UTC : ${v#inconnu }" > "$motif"
                echo publiees=false; return 0 ;;
        esac
        sleep "$VEILLE_PAS"
    done
}

#  $1 = dossier · $2 = nom · $3 = code (`inconnu` compris) ; la sortie sur l'entrée
#  standard. Un code absent ou non entier s'écrit tel quel : le rapport le lit comme
#  un rouge, jamais comme un vert.
veille_etape() {
    mkdir -p "$1" && printf '%s\n' "${3:-}" > "$1/$2.rc" && cat > "$1/$2.txt"
}

#  $1 = dossier · $2 = publiees · $3 = fichier du motif · puis <service>=<outcome>…
#  → l'étape trivy-<service> de chacun : la sortie de Trivy (qu'il a écrite à la place
#  même de l'étape), ou le motif d'un INCONNU.
veille_trivy() {
    local dossier=$1 publiees=$2 motif=$3 so svc rc sortie
    shift 3
    for so in "$@"; do
        svc=${so%%=*}
        rc=$(veille_rc_image "$publiees" "${so#*=}")
        if [ "$rc" = inconnu ]; then
            sortie=$(cat "$motif" 2>/dev/null); [ -n "$sortie" ] || sortie="publication des images non jugée"
        elif [ -s "$dossier/trivy-$svc.txt" ]; then
            sortie=$(cat "$dossier/trivy-$svc.txt")
        else
            sortie="sortie absente (Trivy n'a rien écrit)"
        fi
        printf '%s\n' "$sortie" | veille_etape "$dossier" "trivy-$svc" "$rc"
    done
}

# ── Auto-test (job CI `test-scripts`) ─────────────────────────────────────────

#  #3552 : une image PAS ENCORE publiée rend INCONNU, jamais un faux rouge. La veille
#  du 14/12/2026 a tourné pendant que les images du commit de `main` attendaient
#  encore leur publication : Trivy et l'attestation ont lu une image absente, et
#  l'issue s'est ouverte en rouge. Appelée par l'autotest, après `t` et `gh` témoins.
selftest_publication() {
    local p f
    p=$(mktemp -d)
    # Le jugement de la publication, sur ce que `gh run list` rend du run « Images ».
    t "publication : run réussi → publiées" publiees "$(veille_publication 'completed success' 0 2700)"
    t "publication : un run réussi parmi d'autres → publiées" publiees \
      "$(veille_publication $'completed failure\ncompleted success' 0 2700)"
    t "publication : run en file → attendre" "attendre run Images en cours" "$(veille_publication 'queued ' 60 2700)"
    t "publication : en cours à la borne → INCONNU" "inconnu run Images en cours, borne de 45 min atteinte" \
      "$(veille_publication 'in_progress ' 2700 2700)"
    t "publication : un en échec, un en cours → attendre" "attendre run Images en cours" \
      "$(veille_publication $'completed failure\nin_progress ' 0 2700)"
    t "publication : run en échec → INCONNU sans attendre" "inconnu run Images conclu failure" \
      "$(veille_publication 'completed failure' 0 2700)"
    t "publication : aucun run → attendre" "attendre aucun run Images pour ce commit" "$(veille_publication aucun 0 2700)"
    t "publication : aucun run à la borne → INCONNU" "inconnu aucun run Images pour ce commit, borne de 45 min atteinte" \
      "$(veille_publication aucun 2700 2700)"
    #  Une lecture vide n'est ni « publiées » ni « aucun run » (`standards/04` §1).
    t "publication : lecture vide → illisible, jamais publiées" "attendre runs Images illisibles" "$(veille_publication '' 0 2700)"
    t "publication : illisible à la borne → INCONNU" "inconnu runs Images illisibles, borne de 45 min atteinte" \
      "$(veille_publication illisible 2700 2700)"
    # Le verdict d'une image : jamais un rouge sur une image que la veille n'a pas pu lire.
    t "image : publiée, Trivy vert → 0" 0 "$(veille_rc_image true success)"
    t "image : publiée, Trivy rouge → 1 (rouge réel)" 1 "$(veille_rc_image true failure)"
    t "image : publiée, Trivy pas lancé → 1" 1 "$(veille_rc_image true skipped)"
    t "image : non publiée → INCONNU, jamais rouge" inconnu "$(veille_rc_image false skipped)"
    t "image : publication non jugée → INCONNU" inconnu "$(veille_rc_image '' skipped)"
    # L'attente bornée : le lecteur de runs remplacé par un témoin, sans pause.
    VEILLE_PAS=0
    veille_lire_runs() { local n; n=$(( $(cat "$p/n" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$p/n"
                         if [ "$n" -ge 2 ]; then echo 'completed success'; else echo 'in_progress '; fi; }
    t "attente : en cours puis publiées → publiees=true" publiees=true \
      "$(veille_attendre_publication 0123456789abcdef 45 "$p/motif" 2>/dev/null)"
    t "attente : le run relu jusqu'à la publication" 2 "$(cat "$p/n")"
    #  Les témoins suivants finissent par « publiées » au 3e passage : une attente qui
    #  ignorerait sa borne rendrait publiees=true (et ne tournerait pas sans fin ici).
    rm -f "$p/n"
    veille_lire_runs() { local n; n=$(( $(cat "$p/n" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$p/n"
                         if [ "$n" -ge 3 ]; then echo 'completed success'; else echo 'queued '; fi; }
    t "attente : borne atteinte → publiees=false" publiees=false \
      "$(veille_attendre_publication 0123456789abcdef 0 "$p/motif" 2>/dev/null)"
    t "attente : le motif dit le commit, l'heure et la raison" 1 \
      "$(grep -cE '^images de 0123456789ab non publiées à [0-9]{2}:[0-9]{2} UTC : run Images en cours' "$p/motif")"
    rm -f "$p/n"
    veille_lire_runs() { local n; n=$(( $(cat "$p/n" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$p/n"
                         if [ "$n" -ge 3 ]; then echo 'completed success'; else return 1; fi; }
    t "attente : lecture en échec → jamais publiées" publiees=false \
      "$(veille_attendre_publication 0123456789abcdef 0 "$p/motif" 2>/dev/null)"
    t "attente : le motif dit la lecture impossible" 1 "$(grep -c 'runs Images illisibles' "$p/motif")"
    # Le scénario du 14/12/2026 : audits verts, images absentes.
    for f in python node node-bridge dependabot; do echo 0 > "$p/$f.rc"; echo ok > "$p/$f.txt"; done
    echo "images de 0123456789ab non publiées à 04:50 UTC : run Images en cours" > "$p/motif"
    bash "$0" trivy "$p" false "$p/motif" api=skipped front=skipped caddy=skipped whatsapp-bridge=skipped >/dev/null
    bash "$0" etape "$p" attestation inconnu < "$p/motif" >/dev/null
    t "image absente : aucun rouge" "" "$(veille_rouges "$p")"
    t "image absente : les cinq INCONNU, dans l'ordre" "trivy-api trivy-front trivy-caddy trivy-whatsapp-bridge attestation" \
      "$(veille_inconnues "$p")"
    corps=$(veille_corps "$p" 0123456789abcdef)
    t "image absente : aucun rouge dans le corps" 0 "$(grep -c '❌' <<< "$corps")"
    t "image absente : la ligne dit INCONNU" 1 "$(grep -c '^| trivy-api | ⚠️ INCONNU' <<< "$corps")"
    t "image absente : le motif de chaque INCONNU" 5 "$(grep -c '^images de 0123456789ab non publiées à 04:50 UTC' <<< "$corps")"
    t "décision : INCONNU seul, pas d'issue → ouvrir (comme INCONNU)" ouvrir "$(veille_decision "" "" "trivy-api")"
    t "décision : INCONNU seul, issue ouverte → commenter, jamais fermer" commenter "$(veille_decision "" 42 "trivy-api")"
    t "titre : INCONNU seul, jamais le mot rouge" "$VEILLE_TITRE : INCONNU — trivy-api attestation" "$(veille_titre "" "trivy-api attestation")"
    t "titre : des rouges priment" "$VEILLE_TITRE : python" "$(veille_titre python "trivy-api")"
    gh() { case "${2:-}" in list) : ;; *) echo "gh $1 $2 ${3:-} ${4:-}" ;; esac; }
    t "image absente, pas d'issue → ouverte comme INCONNU" 1 \
      "$(veille_rapport "$p" "$sha_t" 2>/dev/null | grep -c "^gh issue create --title $VEILLE_TITRE : INCONNU — trivy-api")"
    t "image absente → code 0 : ni rouge, ni « CI rouge »" 0 "$(veille_rapport "$p" "$sha_t" >/dev/null 2>&1; echo $?)"
    t "image absente → annoncée INCONNU dans le journal du run" 1 \
      "$(veille_rapport "$p" "$sha_t" 2>/dev/null | grep -c '^::warning::Veille sécurité : INCONNU')"
    gh() { case "$1" in issue) case "$2" in list) echo 42 ;; *) echo "gh $1 $2 ${3:-}" ;; esac ;; esac; }
    t "image absente, issue 42 → commentée, jamais fermée" "1|0" \
      "$(s=$(veille_rapport "$p" "$sha_t"); echo "$(grep -c '^gh issue comment 42' <<< "$s")|$(grep -c 'close' <<< "$s")")"
    # Images publiées, rouge réel : il reste ROUGE.
    echo 'CVE-2026-0001 openssl HIGH' > "$p/trivy-api.txt"
    bash "$0" trivy "$p" true "$p/motif" api=failure front=success caddy=success whatsapp-bridge=success >/dev/null
    echo 0 > "$p/attestation.rc"
    t "publiées, rouge réel → ROUGE" trivy-api "$(veille_rouges "$p")"
    t "publiées, rouge réel : la sortie de Trivy dans le corps" 1 "$(veille_corps "$p" x | grep -c '^CVE-2026-0001 openssl HIGH$')"
    t "publiées, rouge réel → code 1" 1 "$(veille_rapport "$p" "$sha_t" >/dev/null 2>&1; echo $?)"
    t "publiées, rouge réel, issue 42 → titre remis au rouge" 1 "$(veille_rapport "$p" "$sha_t" | grep -c '^gh issue edit 42')"
    rm -f "$p/trivy-front.txt"
    bash "$0" trivy "$p" true "$p/motif" front=failure >/dev/null
    t "publiées, Trivy rouge sans sortie → ROUGE, qui le dit" "1|1" \
      "$(cat "$p/trivy-front.rc")|$(grep -c "sortie absente" "$p/trivy-front.txt")"
    # Tout vert : il reste VERT, et ferme l'issue.
    bash "$0" trivy "$p" true "$p/motif" api=success front=success caddy=success whatsapp-bridge=success >/dev/null
    t "tout vert → aucun rouge, aucun INCONNU" "|" "$(veille_rouges "$p")|$(veille_inconnues "$p")"
    t "tout vert, issue 42 → fermée, code 0" "1|0" \
      "$(s=$(veille_rapport "$p" "$sha_t"); rc=$?; echo "$(grep -c '^gh issue close 42' <<< "$s")|$rc")"
    rm -rf "$p"
}

if [ "${1:-}" = "--selftest" ]; then
    st=0
    t() { [ "$2" = "$3" ] && echo "PASS  $1" || { echo "FAIL  $1  attendu=[$2] obtenu=[$3]"; st=1; }; }
    d=$(mktemp -d)
    for e in $VEILLE_ETAPES; do echo 0 > "$d/$e.rc"; echo "ok" > "$d/$e.txt"; done
    t "tout vert → aucun rouge" "" "$(veille_rouges "$d")"
    t "tout vert, pas d'issue → rien" rien "$(veille_decision "" "")"
    t "tout vert, issue ouverte → fermer" fermer "$(veille_decision "" 42)"
    echo 1 > "$d/python.rc"; printf 'ligne1\nPYSEC-2026-1 cryptography\n' > "$d/python.txt"
    rm -f "$d/trivy-caddy.rc"
    t "un rouge et une étape absente → les deux, dans l'ordre" "python trivy-caddy" "$(veille_rouges "$d")"
    t "des rouges, pas d'issue → ouvrir" ouvrir "$(veille_decision "python" "")"
    t "des rouges, issue ouverte → commenter" commenter "$(veille_decision "python" 42)"
    corps=$(veille_corps "$d" 0123456789abcdef)
    t "corps : le commit, court" 1 "$(grep -c '`main` à 0123456789ab$' <<< "$corps")"
    #  Dérivé de VEILLE_ETAPES, jamais recopié : une étape ajoutée (`node-bridge`,
    #  #2962) ne fait pas mentir le compte.
    t "corps : une ligne par étape" "$(wc -w <<< "$VEILLE_ETAPES" | tr -d ' ')" "$(grep -c '^| [a-z-]* | ' <<< "$corps")"
    t "corps : le rouge et son code" 1 "$(grep -c '^| python | ❌ rouge (code 1) |$' <<< "$corps")"
    t "corps : l'étape absente n'est pas verte" 1 "$(grep -c '^| trivy-caddy | ⚠️ non lancée' <<< "$corps")"
    t "corps : la sortie du rouge, repliée" 1 "$(grep -c '^PYSEC-2026-1 cryptography$' <<< "$corps")"
    t "corps : rien de la sortie d'une étape verte" 0 "$(grep -c '^ok$' <<< "$corps")"
    #  L'étape, telle que le workflow l'écrit.
    printf 'npm audit : 1 high\n' | bash "$0" etape "$d" node 2 >/dev/null
    t "etape : code et sortie écrits" "2|npm audit : 1 high" "$(cat "$d/node.rc")|$(cat "$d/node.txt")"
    #  La sortie de Trivy du 30/10/2026 a tué l'étape (« Argument list too long ») :
    #  une sortie bien au-delà de la limite d'un argument passe par l'entrée standard.
    #  Un dossier à part : ce rouge ne doit pas entrer dans les cas du rapport.
    head -c 3000000 /dev/zero | tr '\0' 'x' | bash "$0" etape "$d/gros" trivy-api 1 >/dev/null
    t "etape : 3 Mo de sortie passent par l'entrée standard" "1|3000000" \
      "$(cat "$d/gros/trivy-api.rc")|$(wc -c < "$d/gros/trivy-api.txt" | tr -d ' ')"
    #  Le rapport, gh remplacé par un témoin : ouvrir, commenter, fermer.
    #  Le témoin ne rend que les quatre premiers mots : le titre entier est un seul mot.
    gh() { case "${2:-}" in list) : ;; *) echo "gh $1 $2 ${3:-} ${4:-}" ;; esac; }
    sha_t=abcdef0123456789
    t "rapport : rouges sans issue → une issue créée, étiquetée" 1 \
      "$(veille_rapport "$d" "$sha_t" | grep -c "^gh issue create --title $VEILLE_TITRE : python node trivy-caddy"'$')"
    gh() { case "$1" in issue) case "$2" in list) echo 42 ;; *) echo "gh $1 $2 ${3:-}" ;; esac ;; esac; }
    t "rapport : rouges et issue 42 → commentée, pas fermée" "1|0" \
      "$(s=$(veille_rapport "$d" "$sha_t"); echo "$(grep -c '^gh issue comment 42' <<< "$s")|$(grep -c 'close' <<< "$s")")"
    for e in $VEILLE_ETAPES; do echo 0 > "$d/$e.rc"; done
    t "rapport : tout vert et issue 42 → commentée puis fermée" "1|1" \
      "$(s=$(veille_rapport "$d" "$sha_t"); echo "$(grep -c '^gh issue comment 42' <<< "$s")|$(grep -c '^gh issue close 42' <<< "$s")")"
    t "rapport : le code de sortie dit les rouges" "0" "$(veille_rapport "$d" "$sha_t" >/dev/null; echo $?)"
    echo 1 > "$d/attestation.rc"
    t "rapport : un rouge → code 1" "1" "$(veille_rapport "$d" "$sha_t" >/dev/null; echo $?)"
    #  Le commit annoncé est celui reçu (`github.sha`), jamais relu dans le dépôt : un
    #  `git` témoin qui dirait un autre commit ne doit pas entrer dans l'issue.
    git() { echo 9999999999999999; }
    gh() { case "${2:-}" in list) : ;; create) printf '%s\n' "${8:-}" ;; esac; }
    t "rapport : annonce le commit reçu, jamais celui du dépôt" "1|0" \
      "$(s=$(veille_rapport "$d" "$sha_t"); echo "$(grep -c '`main` à abcdef012345$' <<< "$s")|$(grep -c 999999 <<< "$s")")"
    t "rapport : sans commit → refusé (code 2), rien écrit" "2|0" \
      "$(s=$(veille_rapport "$d" 2>/dev/null); rc=$?; echo "$rc|$(grep -c '^gh\|main' <<< "$s")")"
    t "alertes : FAIL → rouge" 1 "$(veille_rc_alertes 'FAIL 1 alerte(s) haute(s) ou critique(s) ouverte(s) : #1')"
    t "alertes : aucune, ou corrigée sur main → vert" "0 0" "$(veille_rc_alertes 'OK aucune alerte') $(veille_rc_alertes 'ECART #1 déjà corrigée')"
    t "alertes : illisibles, ou script muet → INCONNU" "inconnu inconnu" "$(veille_rc_alertes 'INCONNU x') $(veille_rc_alertes '')"
    selftest_publication
    unset -f gh git
    rm -rf "$d"
    [ "$st" -eq 0 ] && echo "veille-securite : tous les cas passent."
    exit "$st"
fi

case "${1:-}" in
    etape)
        veille_etape "$2" "$3" "${4:-}" ;;
    publication)
        veille_attendre_publication "${2:-}" "${3:-}" "${4:-}" ;;
    alertes)
        ligne=$(cat); veille_etape "$2" dependabot "$(veille_rc_alertes "$ligne")" <<< "${ligne:-aucune réponse}" ;;
    trivy)
        shift; veille_trivy "$@" ;;
    rapport)
        veille_rapport "${2:-}" "${3:-}" ;;
    *)
        echo "usage : $0 etape <dossier> <nom> <code> | alertes <dossier> | publication <sha> <borne_min> <motif> | trivy <dossier> <publiees> <motif> <service>=<outcome>… | rapport <dossier> <sha> | --selftest" >&2; exit 2 ;;
esac
