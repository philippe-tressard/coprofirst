#!/usr/bin/env bash
# =============================================================================
#  SSH entre les nœuds — la confiance s'épingle, et s'écrit à UN endroit.
#
#  🔴 #1598 (audit du 02/10/2026) : cinq scripts d'exploitation recopiaient
#  `ssh -i /root/.ssh/id_ed25519_bascule … -o StrictHostKeyChecking=no`. La clé
#  dédiée authentifie le client, jamais le serveur : un hôte qui prenait l'IP du
#  pair recevait la connexion — et, pour la bascule, la base répliquée. Les cinq
#  passent désormais par `scripts/lib/lib-ssh-noeuds.sh` (`ssh_noeud_cmd`).
#
#  Ce contrôle refuse :
#    1. `StrictHostKeyChecking` à `no`, sous toutes ses graphies (`=no`, ` no`,
#       `"no"`), dans un script, un hook ou une procédure documentée — une
#       procédure copiée dans un terminal est un script ;
#    2. la clé dédiée nommée hors du module : une sixième copie de la commande
#       reviendrait avec ses propres options, et c'est ainsi que `no` s'était
#       recopié cinq fois ;
#    3. et le CAS ZÉRO (`standards/04` §2) : le module doit toujours porter
#       `StrictHostKeyChecking=yes`, sans quoi les deux règles ci-dessus seraient
#       vertes le jour où plus personne n'épingle rien.
#
#  Et, pour le SSH du POSTE vers les nœuds (audit du 13/12/2026) :
#    4. `sur()` définie hors de `scripts/lib/lib-ssh-poste.sh` — trois copies, dont
#       une avait divergé (ni timeout ni garde), corrigées une à une (#3466) ;
#    5. une adresse de nœud écrite sous `scripts/` hors de `lib-role.sh` — la table
#       des nœuds y est unique, et trois scripts la recopiaient (#3467). Un
#       autotest écrit `$(role_ip rpi1)` ; un document (`*.md`) n'est pas jugé
#       (#1581 : les adresses du LAN y sont assumées) ;
#    6. le cas zéro de ces deux règles : `lib-ssh-poste.sh` définit `sur()`, et
#       `lib-role.sh` porte les deux adresses de sa table ;
#    7. un `ssh` lancé par un script du poste sans `-n` ni `</dev/null` (#4064) : il lit
#       l'entrée standard, et avale la suite d'un script passé par heredoc. Une commande
#       écrite POUR une personne (entre accents graves, ou `ssh -t`) n'est pas lancée ici.
#
#  Une ligne de COMMENTAIRE d'un script n'est pas jugée : l'historique se raconte
#  (ce fichier-ci le fait). Une ligne de Markdown l'est toujours — `#` y fait un
#  titre, et un bloc de code n'y a pas de commentaire.
#
#  Usage : bash scripts-ci-ssh-noeuds.sh               (l'arbre de travail)
#          bash scripts-ci-ssh-noeuds.sh <révision>    (ex. origin/main)
#          bash scripts-ci-ssh-noeuds.sh --selftest
# =============================================================================
set -uo pipefail
# shellcheck source=../lib/lib-poste-gnu.sh
. "$(dirname "$0")/../lib/lib-poste-gnu.sh"
poste_gnu_poser "$@"   # macOS : les outils GNU en tête du PATH, comme Git Bash et la CI (#2419)
MODULE=scripts/lib/lib-ssh-noeuds.sh
MODULE_POSTE=scripts/lib/lib-ssh-poste.sh
TABLE_NOEUDS=scripts/lib/lib-role.sh
#  L'adresse d'un nœud, sans l'écrire : ce fichier-ci ne doit pas en porter une
#  (test_hygiene_depot.py compte les fichiers qui en portent).
_LAN='192\.168\.1'
MOTIF_ADRESSE="${_LAN}\.22[23]"
#  Une définition de sur(), sous ses trois écritures : `sur()`, `sur ()`, `function sur`.
DEF_SUR='^[[:space:]]*(function[[:space:]]+sur([[:space:]]|\(|\{|$)|sur[[:space:]]*\(\))'
#  Un ssh LANCÉ : en tête de commande, ou affecté à une variable qui la porte.
LANCE_SSH='(^|[;&|({"=]|timeout [0-9]+|exec|if|!)[[:space:]]*ssh[[:space:]]+[-"$]'
#  Ce fichier-ci porte, dans son auto-test, les lignes qu'il refuse : seule
#  exception, et elle est déclarée.
CE_FICHIER=scripts/poste/scripts-ci-ssh-noeuds.sh

#  Lit des lignes « chemin:numéro:contenu » (la sortie de `git grep -n`) et rend
#  celles qui enfreignent les règles 1 et 2. Fonction PURE : l'auto-test
#  l'exerce sans dépôt.
ecarts_ssh() {
  local chemin num contenu
  while IFS=: read -r chemin num contenu; do
    case "$chemin" in
      "$CE_FICHIER") continue ;;
      *.md) ;;
      *) [[ "$contenu" =~ ^[[:space:]]*# ]] && continue ;;
    esac
    if [[ "$contenu" =~ StrictHostKeyChecking[[:space:]=]+\"?[Nn][Oo]([^A-Za-z0-9_-]|$) ]]; then
      echo "  $chemin:$num : StrictHostKeyChecking=no — un hôte usurpé serait accepté à chaque connexion (épingler : $MODULE)"
    fi
    if [[ "$contenu" == *id_ed25519_bascule* && "$chemin" != "$MODULE" && "$chemin" != *.md ]]; then
      echo "  $chemin:$num : clé inter-nœuds nommée hors de $MODULE — employer \`ssh_noeud_cmd\`"
    fi
    if [[ "$contenu" =~ $DEF_SUR && "$chemin" != "$MODULE_POSTE" ]]; then
      echo "  $chemin:$num : sur() redéfinie hors de $MODULE_POSTE — la sourcer (#3466)"
    fi
    if [[ "$chemin" == scripts/* && "$chemin" != *.md && "$chemin" != "$TABLE_NOEUDS" ]] \
       && [[ "$contenu" =~ $MOTIF_ADRESSE ]]; then
      echo "  $chemin:$num : adresse de nœud recopiée hors de $TABLE_NOEUDS — \`noeud_ssh\` ou \`role_ip\` (#3467)"
    fi
    if [[ ( "$chemin" == scripts/poste/*.sh || "$chemin" == "$MODULE_POSTE" ) && "$contenu" =~ $LANCE_SSH ]] \
       && [[ ! "$contenu" =~ ssh[[:space:]]+(-n|-t)[[:space:]] && ! "$contenu" =~ \<[[:space:]]*/dev/null ]]; then
      echo "  $chemin:$num : ssh sans \`-n\` ni \`</dev/null\` — il avale l'entrée standard de l'appelant (#4064)"
    fi
  done
  return 0
}

if [ "${1:-}" = "--selftest" ]; then
  st=0
  t() { r=$(printf '%s\n' "$2" | ecarts_ssh); [ "$r" = "$3" ] && echo "PASS  $1" \
        || { echo "FAIL  $1  attendu=[$3] obtenu=[$r]"; st=1; }; }
  E1=" : StrictHostKeyChecking=no — un hôte usurpé serait accepté à chaque connexion (épingler : $MODULE)"
  E2=" : clé inter-nœuds nommée hors de $MODULE — employer \`ssh_noeud_cmd\`"
  E7=" : ssh sans \`-n\` ni \`</dev/null\` — il avale l'entrée standard de l'appelant (#4064)"
  #  La ligne exacte d'avant #1598 : DEUX écarts, la confiance et la copie.
  t "la ligne d'origine de bascule.sh" \
    'scripts/exploitation/bascule.sh:88:SSH_CMD="ssh -i /root/.ssh/id_ed25519_bascule -o BatchMode=yes -o StrictHostKeyChecking=no"' \
    "  scripts/exploitation/bascule.sh:88$E1
  scripts/exploitation/bascule.sh:88$E2"
  t "graphie de ssh_config (espace)"   'docs/a.md:84:    StrictHostKeyChecking no'      "  docs/a.md:84$E1"
  t "graphie entre guillemets"         'x.sh:1:ssh -o StrictHostKeyChecking="no" h'   "  x.sh:1$E1"
  t "casse indifférente"               'x.sh:1:ssh -o StrictHostKeyChecking=No h'     "  x.sh:1$E1"
  t "yes accepté"                      'x.sh:1:ssh -o StrictHostKeyChecking=yes h'    ""
  t "accept-new n'est pas no"          'x.sh:1:ssh -o StrictHostKeyChecking=accept-new h' ""
  t "commentaire de script non jugé"   'x.sh:1:  # StrictHostKeyChecking=no était recopié' ""
  t "titre Markdown jugé quand même"   'd.md:1:# StrictHostKeyChecking=no'           "  d.md:1$E1"
  t "le module nomme la clé"           "$MODULE:40:SSH_NOEUDS_CLE=/root/.ssh/id_ed25519_bascule" ""
  t "une procédure nomme la clé"       'docs/r.md:9:sudo ssh-keygen -f /root/.ssh/id_ed25519_bascule' ""
  t "une sixième copie de la commande" 'scripts/x.sh:3:ssh -i /root/.ssh/id_ed25519_bascule h' "  scripts/x.sh:3$E2"
  t "aucune ligne → aucun écart"       ''                                             ""
  E4=" : sur() redéfinie hors de $MODULE_POSTE — la sourcer (#3466)"
  E5=" : adresse de nœud recopiée hors de $TABLE_NOEUDS — \`noeud_ssh\` ou \`role_ip\` (#3467)"
  IP1="$(printf '%s.222' 192.168.1)"
  t "une quatrième copie de sur()"     'scripts/poste/x.sh:9:sur() { timeout 25 ssh -n "$1" "$2"; }' "  scripts/poste/x.sh:9$E4"
  t "sur () avec une espace"          'scripts/poste/x.sh:9:sur () { ssh -n "$1" "$2"; }' "  scripts/poste/x.sh:9$E4"
  t "function sur"                     'scripts/poste/x.sh:9:function sur { ssh -n "$1" "$2"; }' "  scripts/poste/x.sh:9$E4"
  t "surveiller() n'est pas sur()"     'scripts/poste/x.sh:9:surveiller() { :; }' ""
  t "function surveiller non plus"     'scripts/poste/x.sh:9:function surveiller { :; }' ""
  t "sur() dans son module"            "$MODULE_POSTE:5:sur() { timeout 25 ssh -n \"\$1\"; }" ""
  t "un appel à sur n'est pas une définition" 'scripts/poste/x.sh:9:A=$(sur "$RPI1" true)' ""
  t "l'adresse recopiée dans un script" "scripts/poste/x.sh:3:RPI1=\"\${RPI1:-ptressard@$IP1}\"" "  scripts/poste/x.sh:3$E5"
  t "l'adresse dans la table"          "$TABLE_NOEUDS:34:ROLE_TABLE=\"PhT-RB5:rpi1:$IP1" ""
  t "l'adresse dans un document"       "scripts/LISEZMOI.md:3:ssh ptressard@$IP1" ""
  t "l'adresse hors de scripts/"       "infra/postgresql/pg_hba.conf:24:host all all $IP1/32 scram" ""
  t "une autre adresse du LAN"         'scripts/poste/x.sh:3:BOX=192.168.1.254' ""
  t "ssh nu dans un script du poste"   'scripts/poste/x.sh:9:  ssh -o BatchMode=yes "$1" "$2"' "  scripts/poste/x.sh:9$E7"
  t "ssh nu sous timeout"              'scripts/poste/x.sh:9:A=$(timeout 25 ssh "$RPI1" true)' "  scripts/poste/x.sh:9$E7"
  t "ssh nu dans une variable"         'scripts/poste/x.sh:9:CMD="ssh -o BatchMode=yes"' "  scripts/poste/x.sh:9$E7"
  t "la porte du poste sans -n"        "$MODULE_POSTE:26:sur() { timeout 25 ssh -o BatchMode=yes \"\$1\"; }" "  $MODULE_POSTE:26$E7"
  t "ssh -n"                           'scripts/poste/x.sh:9:  ssh -n -o BatchMode=yes "$1"' ""
  t "ssh </dev/null"                   'scripts/poste/x.sh:9:  ssh -o BatchMode=yes "$1" </dev/null' ""
  t "un ssh interactif, tapé par une personne" 'scripts/poste/x.sh:9:  echo "ssh -t hote sudo x"' ""
  t "un mot qui contient ssh"          'scripts/poste/x.sh:9:. lib-ssh-poste.sh' ""
  t "entre les nœuds : hors de la règle" 'scripts/exploitation/x.sh:9:  ssh -o BatchMode=yes "$1" <<EOF' ""
  #  Vécu à la première exécution sur l'arbre committé : le contrôle se
  #  refusait lui-même, sur les lignes de son propre auto-test.
  t "le contrôle et son auto-test"     "$CE_FICHIER:9:ssh -i /root/.ssh/id_ed25519_bascule -o StrictHostKeyChecking=no" ""
  exit $st
fi

REV=${1:-}
#  `git grep <rév>` préfixe chaque ligne par « <rév>: » : on le retire pour que
#  les chemins se lisent de la même façon dans les deux modes.
lignes=$(git grep -nIE "StrictHostKeyChecking|id_ed25519_bascule|$DEF_SUR|$MOTIF_ADRESSE|\bssh[[:space:]]" ${REV:+"$REV"} \
           -- '*.sh' '*.md' '.githooks/*' 'infra/*' 'scripts/*' | sed "s|^${REV:+$REV:}||")
ecarts=$(printf '%s\n' "$lignes" | ecarts_ssh)
lire() { if [ -n "$REV" ]; then git show "$REV:$1" 2>/dev/null; else cat "$1" 2>/dev/null; fi; }
case "$(lire "$MODULE")" in
  *StrictHostKeyChecking=yes*) ;;
  *) ecarts="$ecarts
  $MODULE : absent ou sans StrictHostKeyChecking=yes — les règles ci-dessus ne mesurent plus rien" ;;
esac
#  Cas zéro des règles 4 et 5 : sans leur source, elles seraient vertes sur du vide.
grep -qE "$DEF_SUR" <<<"$(lire "$MODULE_POSTE")" || ecarts="$ecarts
  $MODULE_POSTE : absent ou sans sur() — la règle 4 ne mesure plus rien"
[ "$(lire "$TABLE_NOEUDS" | grep -E '^[^#]*ROLE_TABLE=|^PhT-' | grep -cE "$MOTIF_ADRESSE")" -ge 2 ] || ecarts="$ecarts
  $TABLE_NOEUDS : la table des nœuds ne porte plus ses deux adresses — la règle 5 ne mesure plus rien"
ecarts=$(printf '%s\n' "$ecarts" | sed '/^$/d')
if [ -n "$ecarts" ]; then
  echo "❌ SSH entre les nœuds : confiance non épinglée, commande ou table recopiée (#1598, #3466, #3467)"
  printf '%s\n' "$ecarts"
  exit 1
fi
echo "✅ SSH entre les nœuds : confiance épinglée ; commandes dans $MODULE et $MODULE_POSTE, nœuds dans $TABLE_NOEUDS seulement."
