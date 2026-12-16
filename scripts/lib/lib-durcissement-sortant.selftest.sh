#!/bin/bash
# =============================================================================
#  lib-durcissement-sortant.selftest.sh — le self-test de la sortie en liste
#  blanche (#2367), à part : avec lui, lib-durcissement-sortant.sh passait les
#  500 lignes. SOURCÉ par `durcissement_selftest` (`durcir-noeud.sh --selftest`,
#  job CI `test-scripts`), jamais exécuté.
# =============================================================================
#  Les sorties sont RÉELLES : `ufw show added`, `ufw status verbose` et
#  `iptables -S DOCKER-USER` d'un banc ufw 0.36.2-9 (Debian 13, la version des
#  nœuds) où `durcir-noeud.sh --sortant` a posé la liste, le 01/11/2026 ;
#  `iptables -S FORWARD` et DOCKER-USER vide relevés sur rpi2 le même jour.
#  Seule exception : la ligne IGMP (`allow out to 224.0.0.0/24 proto igmp`) est
#  la forme que `UFWCommandRule.get_command` d'ufw 0.36.2 écrit pour cette règle,
#  lue dans sa source, pas relevée sur un banc — S5 la dirait « manquante » à la
#  première pose si la forme servie différait. La ligne 853 (repli DoT de
#  cloudflared, 27/11/2026) non plus : elle prend la forme adresse-port-protocole
#  de la ligne 8080, que S5 dit servie sur les deux nœuds en refus, et l'adresse
#  nue des lignes des pairs. La ligne 8443 (#3617) est celle de 8080, port changé.
#  `ip6tables -S ufw6-after-output`
#  (A6) est relevé au banc du 11/11/2026 (conteneur jetable sur le standby, ufw
#  0.36.2-9, iptables 1.8.11) après `durcir-noeud.sh --sortant constat`.
durcissement_sortant_selftest() {
  local st=0 r x
  v() {  # $1 libellé · $2 verdict attendu (préfixe, ou valeur exacte) · $3 obtenu
    if [ "${3%%:*}" = "$2" ] || [ "$3" = "$2" ]; then echo "PASS  $1 → ${3%%:*}"
    else echo "FAIL  $1  attendu=$2 obtenu=$3"; st=1; fi
  }
  echo "== self-test lib-durcissement-sortant =="
  #  Les adresses des nœuds viennent de ROLE_TABLE, comme la liste elle-même :
  #  les recopier ici ferait un fichier de plus qui les porte (test_hygiene_depot).
  local IP1 IP2
  IP1=$(role_ip rpi1); IP2=$(role_ip rpi2)

  local ENTRANT="Added user rules (see 'ufw status' for running firewall):
ufw allow from 192.168.1.0/24 to any port 22 proto tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 443/udp"
  local L53="ufw allow out 53 comment 'sortie 2367'"
  local L993="ufw allow out 993/tcp comment 'sortie 2367'"
  local LISTE="$L53
ufw allow out 67/udp comment 'sortie 2367'
ufw allow out 123/udp comment 'sortie 2367'
ufw allow out 80/tcp comment 'sortie 2367'
ufw allow out 443/tcp comment 'sortie 2367'
ufw allow out 7844 comment 'sortie 2367'
ufw allow out to 1.1.1.1 port 853 proto tcp comment 'sortie 2367'
ufw allow out 587/tcp comment 'sortie 2367'
$L993
ufw allow out to 224.0.0.0/24 proto igmp comment 'sortie 2367'
ufw allow out to 172.16.0.0/12 port 8080 proto tcp comment 'sortie 2367'
ufw allow out to 172.16.0.0/12 port 8443 proto tcp comment 'sortie 2367'
ufw allow out to $IP1 comment 'sortie 2367'
ufw allow out to $IP2 comment 'sortie 2367'"
  local A_CONSTAT="$ENTRANT
$LISTE
ufw allow out log to any"
  local A_REFUS="$ENTRANT
$LISTE"
  #  rpi2 au 02/11/2026 : les quatre plages SSH de GitHub, posées avant que le code
  #  passe en HTTPS, que la liste ne déclare plus.
  local ANCIENNES="ufw allow out to 140.82.112.0/20 port 22 proto tcp comment 'sortie 2367'
ufw allow out to 192.30.252.0/22 port 22 proto tcp comment 'sortie 2367'
ufw allow out to 185.199.108.0/22 port 22 proto tcp comment 'sortie 2367'
ufw allow out to 143.55.64.0/20 port 22 proto tcp comment 'sortie 2367'"
  local S_OUVERT="Status: active
Logging: on (low)
Default: deny (incoming), allow (outgoing), deny (routed)
New profiles: skip"
  local S_REFUS="${S_OUVERT/allow (outgoing)/reject (outgoing)}"
  local FW="-P FORWARD DROP
-A FORWARD -j DOCKER-USER
-A FORWARD -j DOCKER-FORWARD
-A FORWARD -j ufw-before-logging-forward
-A FORWARD -j ufw-before-forward"
  local DU_VIDE="-N DOCKER-USER"
  local DU_TETE='-N DOCKER-USER
-A DOCKER-USER -o br-+ -j RETURN
-A DOCKER-USER -o docker0 -j RETURN
-A DOCKER-USER -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN
-A DOCKER-USER -p tcp -m tcp --dport 53 -j RETURN
-A DOCKER-USER -p udp -m udp --dport 53 -j RETURN
-A DOCKER-USER -p tcp -m tcp --dport 80 -j RETURN
-A DOCKER-USER -p tcp -m tcp --dport 443 -j RETURN
-A DOCKER-USER -p tcp -m tcp --dport 587 -j RETURN
-A DOCKER-USER -p tcp -m tcp --dport 993 -j RETURN
-A DOCKER-USER -d @IP1@/32 -j RETURN
-A DOCKER-USER -d @IP2@/32 -j RETURN
-A DOCKER-USER -m conntrack --ctstate NEW -m limit --limit 3/min --limit-burst 10 -j LOG --log-prefix "[SORTANT CONTENEUR] "'
  DU_TETE=${DU_TETE//@IP1@/$IP1}; DU_TETE=${DU_TETE//@IP2@/$IP2}
  local DU_CONSTAT="$DU_TETE
-A DOCKER-USER -j RETURN"
  local DU_REFUS="$DU_TETE
-A DOCKER-USER -j REJECT --reject-with icmp-port-unreachable"
  #  `ip6tables -S ufw6-after-output` : sans le bloc d'after6.rules, puis avec.
  local A6_VIDE="-N ufw6-after-output"
  local A6="$A6_VIDE
-A ufw6-after-output -d ff02::16/128 -p ipv6-icmp -m icmp6 --icmpv6-type 143 -m hl --hl-eq 1 -j ACCEPT"

  #  La liste elle-même : chaque règle se traduit, le bloc est en ASCII.
  r=$(while IFS= read -r x; do durcissement_sortant_iptables_de "$x"; done < <(durcissement_sortant_regles hote) | grep -c '^?')
  v "liste : chaque règle se traduit pour iptables" 0 "$r"
  v "liste : forme inconnue refusée" "?" "$(durcissement_sortant_iptables_de "allow out from any port 4444" | cut -c1)"
  v "liste : bloc after.rules en ASCII (ufw plante sinon)" 0 \
    "$(durcissement_sortant_bloc refus | LC_ALL=C grep -c '[^ -~]')"
  v "liste : le pair est déclaré (ROLE_TABLE)" 2 \
    "$(durcissement_sortant_regles conteneurs | grep -cxE "allow out to ($IP1|$IP2)")"
  v "liste : aucun SSH sortant, GitHub compris (le code se tire en HTTPS)" 0 "$(durcissement_sortant_regles hote | grep -c 'port 22')"
  v "liste : l'IGMP du noyau est déclaré (224.0.0.22, sans port)" 1 \
    "$(durcissement_sortant_regles hote | grep -cxF 'allow out to 224.0.0.0/24 proto igmp')"
  v "liste : l'IGMP ne passe pas aux conteneurs (portée hôte)" 0 \
    "$(durcissement_sortant_regles conteneurs | grep -c 'igmp')"
  v "liste : une règle sans port traduite pour iptables" "-A DOCKER-USER -d 224.0.0.0/24 -p igmp -j RETURN" \
    "$(durcissement_sortant_iptables_de 'allow out to 224.0.0.0/24 proto igmp')"
  v "liste : le port publié de List-dons (pont Docker, 8080) est déclaré à l'hôte" 1 \
    "$(durcissement_sortant_regles hote | grep -cxF 'allow out to 172.16.0.0/12 port 8080 proto tcp')"
  v "liste : son HTTPS (8443, List-dons#48) aussi, à l'hôte (#3617)" 1 \
    "$(durcissement_sortant_regles hote | grep -cxF 'allow out to 172.16.0.0/12 port 8443 proto tcp')"
  v "liste : et ne s'ouvre pas aux conteneurs (portée hôte)" 0 \
    "$(durcissement_sortant_regles conteneurs | grep -c '172.16.0.0/12')"
  v "liste : la plage des ponts ne s'ouvre qu'à ces deux ports" 2 \
    "$(durcissement_sortant_regles hote | grep -c '172.16.0.0/12')"
  v "liste : le repli DNS-over-TLS de cloudflared (1.1.1.1:853) est déclaré à l'hôte" 1 \
    "$(durcissement_sortant_regles hote | grep -cxF 'allow out to 1.1.1.1 port 853 proto tcp')"
  v "liste : 853 ne s'ouvre ni aux conteneurs ni vers une autre adresse" 0 \
    "$( { durcissement_sortant_regles conteneurs; durcissement_sortant_regles hote \
          | grep -vxF 'allow out to 1.1.1.1 port 853 proto tcp'; } | grep -cw 853)"
  v "liste : bloc after6.rules en ASCII (ufw plante sinon)" 0 \
    "$(durcissement_sortant_bloc6 | LC_ALL=C grep -c '[^ -~]')"
  v "liste : l'ICMPv6 de l'hôte = MLDv2 seul, vers ff02::16, limite de saut 1" 1 \
    "$(durcissement_sortant_icmpv6 | grep -c -- '-d ff02::16/128 .*--icmpv6-type 143 -m hl --hl-eq 1 -j ACCEPT$')"
  v "liste : ICMPv6 attendu = banc" OUI \
    "$( [ "$(durcissement_sortant_icmpv6)" = "$(grep '^-A' <<< "$A6")" ] && echo OUI || echo NON)"
  v "liste : DOCKER-USER attendu = banc (constat)" OUI \
    "$( [ "$(durcissement_sortant_docker_user constat)" = "$(grep '^-A' <<< "$DU_CONSTAT")" ] && echo OUI || echo NON)"

  #  Les modes.
  v "mode : production du 01/11 (ouvert)" ouvert "$(durcissement_sortant_mode "$S_OUVERT" "$ENTRANT")"
  v "mode : constat" constat "$(durcissement_sortant_mode "$S_OUVERT" "$A_CONSTAT")"
  v "mode : refus" refus "$(durcissement_sortant_mode "$S_REFUS" "$A_REFUS")"
  v "mode : deny vaut refus" refus "$(durcissement_sortant_mode "${S_OUVERT/allow (outgoing)/deny (outgoing)}" "$A_REFUS")"

  #  Le verdict — la production du 01/11/2026, puis chaque mode.
  v "verdict : les deux nœuds au 01/11 (ouvert)" OUVERT \
    "$(durcissement_sortant_verdict "$S_OUVERT" "$ENTRANT" "$DU_VIDE" "$FW" "$A6")"
  v "verdict : constat complet" "CONSTAT:" "$(durcissement_sortant_verdict "$S_OUVERT" "$A_CONSTAT" "$DU_CONSTAT" "$FW" "$A6")"
  r=$(durcissement_sortant_verdict "$S_OUVERT" "$(grep -vxF "$L993" <<< "$A_CONSTAT")" "$DU_CONSTAT" "$FW" "$A6")
  v "verdict : constat, une règle manquante" OUI "$( [[ $r == *"manquantes=[allow out 993/tcp]"* ]] && echo OUI || echo "$r")"
  r=$(durcissement_sortant_verdict "$S_OUVERT" "$A_CONSTAT" "$DU_VIDE" "$FW" "$A6")
  v "verdict : constat sans DOCKER-USER (bloc absent)" OUI "$( [[ $r == *conteneurs-non-journalisés* ]] && echo OUI || echo "$r")"
  v "verdict : refus servi" CONFORME "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_REFUS" "$FW" "$A6")"
  v "verdict : refus, Docker a laissé un RETURN derrière" CONFORME \
    "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_REFUS
-A DOCKER-USER -j RETURN" "$FW" "$A6")"
  #  LES FAUTES INJECTÉES.
  v "faute : allow out to any (hôte ouvert à tout)" ECART \
    "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS
ufw allow out to any" "$DU_REFUS" "$FW" "$A6")"
  v "faute : un port ajouté à la main" ECART \
    "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS
ufw allow out 4444/tcp" "$DU_REFUS" "$FW" "$A6")"
  v "faute : le constat laissé en mode refus" ECART "$(durcissement_sortant_verdict "$S_REFUS" "$A_CONSTAT" "$DU_REFUS" "$FW" "$A6")"
  v "faute : refus, conteneurs en constat" ECART "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_CONSTAT" "$FW" "$A6")"
  v "faute : refus, une acceptation ajoutée à DOCKER-USER" ECART \
    "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_REFUS
-A DOCKER-USER -j ACCEPT" "$FW" "$A6")"
  v "faute : refus, Docker passé devant DOCKER-USER" ECART \
    "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_REFUS" "$(grep -vxF -- '-A FORWARD -j DOCKER-USER' <<< "$FW")" "$A6")"
  v "faute : refus, une règle manquante" ECART \
    "$(durcissement_sortant_verdict "$S_REFUS" "$(grep -vxF "$L53" <<< "$A_REFUS")" "$DU_REFUS" "$FW" "$A6")"
  v "faute : retour arrière inachevé (conteneurs refusés)" ECART \
    "$(durcissement_sortant_verdict "$S_OUVERT" "$A_REFUS" "$DU_REFUS" "$FW" "$A6")"
  #  L'ICMPv6 que seul after6.rules pose (MLDv2, rpi1 le 11/11/2026).
  r=$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_REFUS" "$FW" "$A6_VIDE")
  v "faute : refus, MLDv2 non servi (after6.rules sans le bloc)" OUI \
    "$( [[ $r == ECART:*icmpv6-manquant=* ]] && echo OUI || echo "$r")"
  r=$(durcissement_sortant_verdict "$S_OUVERT" "$A_CONSTAT" "$DU_CONSTAT" "$FW" "$A6_VIDE")
  v "verdict : constat, MLDv2 non servi = constat incomplet" OUI \
    "$( [[ $r == CONSTAT:*icmpv6-non-servi=* ]] && echo OUI || echo "$r")"
  v "refuser : MLDv2 non servi" REFUS "$(durcissement_sortant_peut_refuser "$r" "" 3 rpi1 rpi2)"
  r=$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_REFUS" "$FW" "$A6_VIDE")
  v "refuser : déjà en refus, MLDv2 manquant, sur l'actif → réparer" OUI \
    "$(durcissement_sortant_peut_refuser "$r" "1 ff02::16 icmpv6-type143 hôte" 0 rpi1 rpi1 refus)"
  v "refuser : le même écart depuis le constat ne suffit pas" REFUS \
    "$(durcissement_sortant_peut_refuser "$r" "" 3 rpi1 rpi2 constat)"
  v "icmpv6 : servi" OUI "$(durcissement_sortant_icmpv6_servi "$A6")"
  v "icmpv6 : une autre règle ne la remplace pas" NON "$(durcissement_sortant_icmpv6_servi "$A6_VIDE
-A ufw6-after-output -p ipv6-icmp -m icmp6 --icmpv6-type 143 -j ACCEPT")"
  #  Les règles qu'une liste plus ancienne a posées : à retirer, pas une intrusion.
  v "obsolètes : les quatre plages SSH, et elles seules" 4 "$(durcissement_sortant_obsoletes "$A_CONSTAT
$ANCIENNES" | grep -c 'port 22')"
  v "obsolètes : la liste à jour n'en a aucune" 0 "$(durcissement_sortant_obsoletes "$A_CONSTAT" | grep -c .)"
  v "obsolètes : le constat (sans commentaire) n'en est pas une" 0 "$(durcissement_sortant_obsoletes "$A_CONSTAT" | grep -c 'log to any')"
  r=$(durcissement_sortant_verdict "$S_OUVERT" "$A_CONSTAT
$ANCIENNES" "$DU_CONSTAT" "$FW" "$A6")
  v "verdict : constat avec les anciennes plages = à nettoyer, pas ECART" OUI \
    "$( [[ $r == CONSTAT:*"obsolètes=[allow out to 140.82.112.0/20 port 22 proto tcp"* ]] && echo OUI || echo "$r")"
  v "refuser : des règles obsolètes restent" REFUS "$(durcissement_sortant_peut_refuser "$r" "" 3 rpi1 rpi2)"
  v "verdict : refus avec les anciennes plages" ECART \
    "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS
$ANCIENNES" "$DU_REFUS" "$FW" "$A6")"
  v "faute : la même règle SANS notre commentaire est hors liste" ECART \
    "$(durcissement_sortant_verdict "$S_OUVERT" "$A_CONSTAT
ufw allow out to 140.82.112.0/20 port 22 proto tcp" "$DU_CONSTAT" "$FW" "$A6")"
  v "un deny out ne se juge pas hors liste" "CONSTAT:" "$(durcissement_sortant_verdict "$S_OUVERT" "$A_CONSTAT
ufw deny out 25/tcp" "$DU_CONSTAT" "$FW" "$A6")"
  #  LE CAS ZÉRO.
  v "zéro : ufw illisible" INCONNU "$(durcissement_sortant_verdict "" "" "" "")"
  v "zéro : refus, iptables illisible" INCONNU "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "" "")"
  v "zéro : refus, ip6tables illisible" INCONNU "$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_REFUS" "$FW" "")"
  v "zéro : icmpv6 illisible" INCONNU "$(durcissement_sortant_icmpv6_servi "")"
  v "zéro : ufw inactif" OUVERT "$(durcissement_sortant_verdict "Status: inactive" "$A_REFUS" "" "")"

  #  after.rules : posé, reposé à l'identique, remplacé, retiré.
  local APRES="# fin d'after.rules
*filter
COMMIT" a1 a2
  a1=$(durcissement_sortant_apres_regles "$APRES" "$(durcissement_sortant_bloc constat)")
  a2=$(durcissement_sortant_apres_regles "$a1" "$(durcissement_sortant_bloc constat)")
  v "after.rules : bloc posé une fois" 1 "$(grep -cxF "$DURCISSEMENT_SORTANT_DEBUT" <<< "$a1")"
  v "after.rules : reposer ne change rien" OUI "$( [ "$a1" = "$a2" ] && echo OUI || echo NON)"
  v "after.rules : refus remplace constat" 1 \
    "$(durcissement_sortant_apres_regles "$a1" "$(durcissement_sortant_bloc refus)" | grep -c 'REJECT')"
  v "after.rules : retiré, le fichier d'origine" OUI \
    "$( [ "$(durcissement_sortant_apres_regles "$a1" "")" = "$APRES" ] && echo OUI || echo NON)"
  #  after6.rules : ses bornes à lui — le bloc DOCKER-USER n'y est pas touché.
  local D6="$DURCISSEMENT_SORTANT_DEBUT6" F6="$DURCISSEMENT_SORTANT_FIN6" b1
  b1=$(durcissement_sortant_apres_regles "$APRES" "$(durcissement_sortant_bloc6)" "$D6" "$F6")
  v "after6.rules : bloc posé une fois" 1 "$(grep -cxF "$D6" <<< "$b1")"
  v "after6.rules : reposer ne change rien" OUI \
    "$( [ "$(durcissement_sortant_apres_regles "$b1" "$(durcissement_sortant_bloc6)" "$D6" "$F6")" = "$b1" ] && echo OUI || echo NON)"
  v "after6.rules : retiré, le fichier d'origine" OUI \
    "$( [ "$(durcissement_sortant_apres_regles "$b1" "" "$D6" "$F6")" = "$APRES" ] && echo OUI || echo NON)"
  v "after6.rules : ses bornes ne retirent pas le bloc DOCKER-USER" 1 \
    "$(durcissement_sortant_apres_regles "$a1" "" "$D6" "$F6" | grep -cxF "$DURCISSEMENT_SORTANT_DEBUT")"

  #  Le journal — la forme du noyau (nf_log), relevée sur un `[UFW BLOCK]` réel.
  local J="[UFW BLOCK] IN=eth0 OUT= MAC=01:00:5e:00:00:01:02:00:00:00:00:01:08:00 SRC=192.168.1.12 DST=224.0.0.1 LEN=32 TOS=0x00 PREC=0x00 TTL=1 ID=3 PROTO=2
[UFW ALLOW] IN= OUT=eth0 SRC=$IP2 DST=203.0.113.9 LEN=60 TOS=0x00 PREC=0x00 TTL=64 ID=1 DF PROTO=TCP SPT=40000 DPT=4444 WINDOW=64240 RES=0x00 SYN URGP=0
[UFW ALLOW] IN= OUT=eth0 SRC=$IP2 DST=203.0.113.9 LEN=60 TOS=0x00 PREC=0x00 TTL=64 ID=2 DF PROTO=TCP SPT=40002 DPT=4444 WINDOW=64240 RES=0x00 SYN URGP=0
[UFW BLOCK] IN= OUT=eth0 SRC=$IP2 DST=224.0.0.22 LEN=40 TOS=0x00 PREC=0x00 TTL=1 ID=0 DF PROTO=2
[UFW BLOCK] IN= OUT=eth0 SRC=fe80:0000:0000:0000:0000:0000:0000:0001 DST=ff02:0000:0000:0000:0000:0000:0000:0016 LEN=96 TC=0 HOPLIMIT=1 FLOWLBL=0 PROTO=ICMPv6 TYPE=143 CODE=0
[SORTANT CONTENEUR] IN=br-29c0f5a2142a OUT=eth0 PHYSIN=veth1a2b3c MAC=aa:bb SRC=172.19.0.3 DST=198.51.100.7 LEN=60 TOS=0x00 PREC=0x00 TTL=63 ID=9 DF PROTO=TCP SPT=51000 DPT=5222 WINDOW=64240 RES=0x00 SYN URGP=0"
  local resume
  resume=$(durcissement_sortant_resume_journal "$J" "172.19.0.3 hostachy_whatsapp
172.19.0.2 hostachy_api")
  v "journal : l'entrant refusé n'est pas une sortie" 0 "$(grep -c '224\.0\.0\.1 ' <<< "$resume")"
  v "journal : deux sorties vers 4444 comptées ensemble" "2 203.0.113.9 4444/tcp hôte" "$(head -n 1 <<< "$resume")"
  v "journal : un conteneur nommé" 1 "$(grep -c '198.51.100.7 5222/tcp hostachy_whatsapp' <<< "$resume")"
  v "journal : sans port (IGMP)" 1 "$(grep -c '224.0.0.22 2 hôte' <<< "$resume")"
  v "journal : MLDv2 (ICMPv6 sans port)" 1 \
    "$(grep -c '^1 ff02:0000:0000:0000:0000:0000:0000:0016 icmpv6-type143 hôte$' <<< "$resume")"
  v "journal : vide, rien" "" "$(durcissement_sortant_resume_journal "" "")"

  #  Les nuits vertes et la décision de refuser.
  local N_VERT="═══════════ audit-securite (2026-11-02 04:06:14) — rpi2, HEAD x ═══════════
[ OK ] S5 Sortie sur rpi2 : en constat — $DURCISSEMENT_SORTANT_PHRASE_VERTE (nuit verte)"
  local N_ROUGE="═══════════ audit-securite (2026-11-03 04:06:14) — rpi2, HEAD x ═══════════
[WARN] S5 Sortie sur rpi2 : en constat — 1 destination(s) hors liste en 24 h : 2 203.0.113.9 4444/tcp hôte"
  v "nuits : trois vertes" 3 "$(durcissement_sortant_nuits_vertes "$N_VERT
$N_VERT
$N_VERT")"
  v "nuits : la dernière rouge remet à zéro" 0 "$(durcissement_sortant_nuits_vertes "$N_VERT
$N_VERT
$N_ROUGE")"
  v "nuits : comptées depuis la rouge" 1 "$(durcissement_sortant_nuits_vertes "$N_VERT
$N_ROUGE
$N_VERT")"
  v "nuits : journal vide" 0 "$(durcissement_sortant_nuits_vertes "")"
  v "nuits : le passage en cours ne compte pas" 2 "$(durcissement_sortant_nuits_vertes "$N_VERT
$N_VERT
${N_VERT%%$'
'*}")"
  v "refuser : constat vert, standby, 3 nuits" OUI "$(durcissement_sortant_peut_refuser "CONSTAT:" "" 3 rpi1 rpi2)"
  v "refuser : sur l'actif" REFUS "$(durcissement_sortant_peut_refuser "CONSTAT:" "" 3 rpi2 rpi2)"
  v "refuser : 2 nuits seulement" REFUS "$(durcissement_sortant_peut_refuser "CONSTAT:" "" 2 rpi1 rpi2)"
  v "refuser : une sortie hors liste" REFUS \
    "$(durcissement_sortant_peut_refuser "CONSTAT:" "2 203.0.113.9 4444/tcp hôte" 3 rpi1 rpi2)"
  v "refuser : directement depuis ouvert" REFUS "$(durcissement_sortant_peut_refuser "OUVERT:x" "" 3 rpi1 rpi2)"
  v "refuser : constat incomplet" REFUS "$(durcissement_sortant_peut_refuser "CONSTAT:manquantes=[x];" "" 3 rpi1 rpi2)"
  v "refuser : rôle illisible" REFUS "$(durcissement_sortant_peut_refuser "CONSTAT:" "" 3 "" rpi2)"
  v "refuser : déjà en refus, réparer" OUI "$(durcissement_sortant_peut_refuser CONFORME "x" 0 rpi2 rpi2)"
  #  #3167 : après un retour arrière, un nœud qui a servi le refus le repose,
  #  actif compris ; sans cette référence, la règle des nuits tient.
  v "refuser : retour arrière, référence refus (#3167)" OUI \
    "$(durcissement_sortant_peut_refuser "OUVERT:x" "" 0 rpi2 rpi2 ouvert refus)"
  v "refuser : référence refus, mais constat servi → gardes tenues" REFUS \
    "$(durcissement_sortant_peut_refuser "CONSTAT:" "2 203.0.113.9 4444/tcp hôte" 3 rpi1 rpi2 constat refus)"
  v "refuser : référence constat seulement" REFUS \
    "$(durcissement_sortant_peut_refuser "OUVERT:x" "" 0 rpi1 rpi2 ouvert constat)"

  echo "== sonde continue de la sortie (#3167) =="
  #  Les deux gestes du 27/11/2026 (#3147), sur les témoins RÉELS : ensemble, puis
  #  `iptables -F DOCKER-USER` seul, que le mode d'ufw ne voit pas.
  local V_INCIDENT V_DU_SEUL
  V_INCIDENT=$(durcissement_sortant_verdict "$S_OUVERT" "$A_REFUS" "$DU_VIDE" "$FW" "$A6")
  V_DU_SEUL=$(durcissement_sortant_verdict "$S_REFUS" "$A_REFUS" "$DU_VIDE" "$FW" "$A6")
  v "sonde : incident du 27/11 → alerte" "ALERTE refus ouvert" "$(durcissement_sortant_sonde refus refus "$V_INCIDENT")"
  v "sonde : DOCKER-USER vidé seul → alerte" "ALERTE refus ecart" "$(durcissement_sortant_sonde refus refus "$V_DU_SEUL")"
  v "sonde : l'alerte ne se répète pas" "RIEN refus ouvert" "$(durcissement_sortant_sonde refus ouvert "$V_INCIDENT")"
  v "sonde : remis en refus → rétabli" "RETABLI refus refus" "$(durcissement_sortant_sonde refus ouvert CONFORME)"
  v "sonde : refus tenu → rien" "RIEN refus refus" "$(durcissement_sortant_sonde refus refus CONFORME)"
  v "sonde : retour arrière voulu au constat → alerte" "ALERTE refus constat" "$(durcissement_sortant_sonde refus refus "CONSTAT:")"
  v "sonde : nœud en constat légitime → rien" "RIEN constat constat" "$(durcissement_sortant_sonde constat constat "CONSTAT:")"
  v "sonde : constat posé puis refus → relevé, sans alerte" "RELEVE refus refus" "$(durcissement_sortant_sonde constat constat CONFORME)"
  v "sonde : première lecture → référence" "REFERENCE refus refus" "$(durcissement_sortant_sonde "" "" CONFORME)"
  v "sonde : premier passage en écart → pas de référence" "RIEN - ecart" "$(durcissement_sortant_sonde "" "" "$V_DU_SEUL")"
  v "sonde : référence ouverte, puis écart → alerte" "ALERTE ouvert ecart" "$(durcissement_sortant_sonde ouvert ouvert "$V_DU_SEUL")"
  v "sonde : zéro, ni référence ni lecture → ni vert ni alerte" "RIEN - inconnu" "$(durcissement_sortant_sonde "" "" "")"
  v "sonde : illisible avec référence → alerte" "ALERTE refus inconnu" \
    "$(durcissement_sortant_sonde refus refus "$(durcissement_sortant_verdict "" "" "" "")")"
  v "sonde : relisible → rétabli" "RETABLI refus refus" "$(durcissement_sortant_sonde refus inconnu CONFORME)"

  [ "$st" -eq 0 ] && echo "lib-durcissement-sortant : tous les cas passent."
  return "$st"
}
