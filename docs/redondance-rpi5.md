# Redondance RPi5 — Bascule quotidienne automatique

> **Statut** : En production depuis avril 2026
>
> **Objectif** : Alternance quotidienne entre deux RPi5 identiques pour équilibrer l'usure et assurer une continuité de service en cas de panne de l'un des deux.

---

## Architecture

```
RPi5 #1 — PhT-RB5 (192.168.1.222)      RPi5 #2 — PhT-RB5i2 (192.168.1.223)
├── Docker Compose (actif J, J+2…)      ├── Docker Compose (actif J+1, J+3…)
├── PostgreSQL primaire                  ├── PostgreSQL réplique (en continu, promue à la bascule)
├── uploads/                             ├── uploads/ (rsync à chaud toutes les nuits)
├── cloudflared (tunnel Cloudflare)      └── cloudflared (tunnel Cloudflare)
└── .active = "rpi1"                         .active = "rpi2"
         ↓
   https://5hostachy.fr  (Cloudflare Zero Trust Tunnel)
```

Un seul RPi est actif à la fois. Le tunnel Cloudflare du RPi actif achemine tout le trafic public.

---

## Scripts d'exploitation

Tous dans `scripts/exploitation/`. **Quand** chacun tourne ne s'écrit pas ici : la
cadence se lit dans [`infra/points-entree/`](../infra/points-entree/LISEZMOI.md),
seule source versionnée des crons et de l'unité systemd, comparée à l'installé par
le point 17 du pré-check. Ce tableau en recopiait une partie, et elle avait dérivé
(#1049).

| Script | Rôle | Lancé par |
|---|---|---|
| `bascule.sh` | Bascule quotidienne rpi1 ↔ rpi2 | cron root, sur chaque RPi |
| `health-watch.sh` | Surveillance et failover automatique | cron root, sur chaque RPi |
| `check-reliability.sh` | Contrôles de fiabilité, alerte e-mail sur `FAIL` | cron root, sur chaque RPi |
| `maintenance.sh` | Purges, rotation des logs, comptes à blanc ; `--compte-images` ne lance que le compte des images, sur l'actif | cron root, sur chaque RPi |
| `auto-deploy.sh` | Déploiement (actif) ou alignement du code et des images (standby) | cron `ptressard`, sur chaque RPi |
| `boot-role-guard.sh` | Garde-fou anti-split-brain au démarrage | unité `hostachy-role-guard.service` |
| `MaJ-Hostachy.sh` | Reprise en main d'une mise en production — le même geste qu'auto-deploy, verrous posés sur les deux nœuds | Manuel, `sudo`, sur l'actif |
| `changer-jeton-tunnel.sh` | Rotation du jeton du tunnel Cloudflare (refuse ce qui n'est pas un jeton, l'éprouve sur l'actif avant de l'installer) ; `--migrer` le range dans `/etc/cloudflared/jeton` (root 600) sans le changer | Manuel, `sudo`, l'actif puis le secours (`--migrer` : le secours d'abord) |

---

## Bascule quotidienne (`bascule.sh`)

Tourne chaque nuit sur chaque RPi (heure : `infra/points-entree/`). Le RPi qui n'est **pas** actif (flag `.active`) sort immédiatement. Le RPi actif exécute la séquence complète :

### Séquence (7 phases)

| Phase | Action |
|---|---|
| 0 | Pre-flight : peer joignable, espace disque, lock bascule posé, conteneurs du peer comptés, code du peer synchronisé |
| 1 | Sync uploads à chaud (prod reste UP) — ni la base, ni l'état WhatsApp |
| — | **Décider avant de couper** : la réplique du pair suit le primaire, et les noms du tunnel se résolvent à temps sur les deux nœuds ; sinon la bascule s'annule, site intact, et un courriel dit pourquoi — comme pour tout refus de la phase 0 et tout échec de la phase 1 |
| 2 | Arrêt cloudflared local + conteneurs locaux, puis copie de l'état WhatsApp **à froid** (à chaud, il arrivait déchiré : panne du 24/07/2026) |
| 3 | La réplique du pair rattrape le primaire local, qui s'arrête |
| 4 | La réplique du pair est **promue** primaire |
| 5 | Démarrage conteneurs peer + health check API (150 s max) |
| 6 | Démarrage cloudflared peer, repris pendant 90 s (un dépassement de la limite de son unité n'est pas définitif) + vérification URL publique (90s max) |
| 7 | Mise à jour flags `.active` ; l'ancien primaire est reconstruit en réplique (`reconstruire-replique.sh`) |

### Retour arrière automatique

En cas d'échec en phases 2 à 6, quelle que soit la commande (`lib-retour-arriere.sh`, décidé à la **sortie** du script).

Si `.active` de ce nœud désigne déjà le pair, sa surveillance a pris la main pendant la bascule (un SSH suspendu a laissé expirer le verrou) : rien n'est arrêté chez lui, rien n'est relancé ici, et le courriel dit s'il répond. Si sa promotion a échoué, le site reste coupé jusqu'à une décision humaine. Cela se relit avant chaque essai, et avant de relancer la base locale. Sinon :

1. le pair est isolé — tunnel, application, puis sa base si elle a été promue — et **relu** ;
2. s'il ne porte plus de primaire, la base locale repart, puis l'application, puis le tunnel (repris pendant 120 s) ;
3. le pair est relu **après** la relance, et ce qui y tourne encore (tunnel, application, base promue) est arrêté de nouveau ; il est surveillé ainsi pendant deux minutes — une commande dont le SSH s'est rompu finit chez lui après l'isolement ;
4. s'il porte encore un primaire avant la relance, ou s'il est illisible, la base locale ne repart **pas** (jamais deux primaires), le tunnel local non plus, et `.active` de ce nœud désigne le pair ;
5. les verrous rendus sur les deux nœuds, un courriel dit l'état **constaté** — le nœud sert de nouveau et le pair est à l'arrêt, le pair n'est pas constaté à l'arrêt, ou « SITE COUPÉ », avec les gestes — et, après une promotion, la commande qui refait la réplique du pair. Base locale non relancée, il ne conseille d'arrêter la base du pair que si le pair ne répond ni par l'adresse publique ni par le réseau local. « SITE COUPÉ » demande toujours de relire le pair, sur lui, avant d'y arrêter quoi que ce soit : les verrous rendus, il a pu prendre la main depuis.

Chaque commande SSH jouée après l'échec est bornée : 30 s pour une lecture, 90 s pour celle qui décide de relancer la base locale, 120 s pour un arrêt (`ssh_pair_borne`, `lib-ssh-noeuds.sh`). Une limite dépassée se lit « non lu » ou « non confirmé », jamais « arrêté ». Un pair lent ou figé retarde donc le courriel (de 4 à 40 minutes, au lieu de 2 à 5), il ne l'empêche pas ; les verrous se redatent pendant ce temps, sauf celui du pair figé.

Dans toutes les phases, un pair devenu **muet** est coupé au bout de 75 s environ (`ssh_noeud_cmd`), et l'échec se traite comme celui d'une commande ; c'était environ 20 minutes, plus que la validité des verrous. Un pair qui répond n'est jamais coupé, même si sa commande dure. `health-watch.sh` et `boot-role-guard.sh` gardent les 20 minutes : ils peuvent promouvoir la base de leur nœud, et un ancien actif qui se réveille ferait deux primaires.

Le script entier se joue sur deux nœuds simulés, une panne à la fois : `python scripts/ci/banc_bascule.py --selftest` (CI, job `test-scripts`).

### Email d'alerte

Envoyé via **Python3 standalone** (lit la config SMTP depuis `.env`) — fonctionne même si les conteneurs sont arrêtés.

Un seul par passage, **après** la libération des verrous, et en 90 s au plus (`ALERT_DELAI_S`, `lib-alert.sh`) : un serveur de courriel muet ne retient ni le failover du pair ni le script.

Une bascule qui ne se lance pas n'envoie rien. Son absence se lit dans Administration › Maintenance › Santé des tâches planifiées (« Exécution manquante », 54 h après la dernière réussie, donc le matin de la deuxième nuit manquée) et dans le courriel de santé de 06:00, à partir de la troisième (`sante_taches.py`).

### Simulation

`sudo bash /opt/5hostachy/scripts/exploitation/bascule.sh --dry-run` écrit ce qu'elle ferait : aucun geste, aucun courriel, et les verrous d'une opération en cours restent en place.

---

## Surveillance et failover automatique (`health-watch.sh`)

Tourne sur les deux RPi, à la cadence de `infra/points-entree/`. Chaque RPi détermine son rôle au runtime via `.active`.

### Comportement

**RPi actif** → sort immédiatement sans action. Si ce RPi est gelé, il ne peut plus exécuter le script — c'est le standby qui prend le relais.

**RPi standby** → surveille l'URL publique `https://5hostachy.fr/api/health` :

1. Si HTTP 200 → rien à faire, reset cooldown email
2. Si pas 200 → attend 30s, re-vérifie (évite les faux positifs sur micro-coupure réseau)
3. Si toujours HS, et si les sondes LAN + edge désignent bien le nœud actif → **failover automatique**
   (l'ordre vit dans `scripts/lib/lib-failover.sh`, `prendre_la_main` ; il ne se recopie pas ici) :
   - Pose `.bascule-lock` (bloque la bascule cron en parallèle)
   - `systemctl start cloudflared` **en premier** — s'il ne démarre pas, le failover est
     **abandonné** : aucun conteneur démarré, l'actif n'est pas démoté, alerte avec la
     cause relevée dans le journal (#1318 : un jeton invalide sur les deux nœuds avait
     produit deux bascules inutiles et une API servie sur une base périmée)
   - **Décide** d'après le rôle de la base locale (`decider_prise_de_main`) : une base
     qu'on ne peut pas prendre ne démarre jamais, et rien ne démarre
   - **Isole** l'ancien actif, sous son verrou de déploiement : `.active` réécrit
     d'abord, puis l'application et la base arrêtées par leurs listes de services
   - **Promeut** la réplique locale, puis démarre l'application, `.env` mis au rôle
     actif (`env_role_appliquer`)
   - Re-vérifie l'URL publique, et envoie un email d'alerte (cooldown 30 min)

### Garanties

- **Pas de split-brain** : seul le standby peut déclencher un failover
- **Anti faux-positifs** : double vérification espacée de 30s
- **Anti spam email** : cooldown 30 min entre deux alertes

### Logs

```bash
tail -f /var/log/hostachy-health-watch.log
```

---

## La base : une réplique en continu (DI-7b, #1781)

La base ne se copie pas à la bascule : le standby porte une **réplique en continu**
du primaire PostgreSQL (port lié à l'IP du LAN, `infra/postgresql/pg_hba.conf`).

| Geste | Ce qui arrive à la base |
|---|---|
| Bascule, phases 3-4 | la réplique du pair rattrape, le primaire local s'arrête, le pair est **promu** |
| Bascule, phase 7 | l'ancien primaire est reconstruit en réplique (`reconstruire-replique.sh`) |
| Failover (`health-watch.sh`) | l'ancien actif est isolé, la réplique **promue** — à jour, au retard près |
| Retour d'un nœud (`boot-role-guard.sh`) | sa base, si elle est encore primaire, est isolée puis reconstruite en réplique ; dans le doute (pair muet, compte illisible, sonde LAN illisible), le nœud ne prend jamais le rôle actif (#3479) |
| Surveillance | **C37** et le point 22 : rôle, réplication, retard |

Le standby porte donc **un conteneur** (`hostachy_postgres`) : les comptes « le standby
n'en porte aucun » ne comptent que ceux de l'application (`lib-applicatifs.sh`).

## Délais de rétablissement

| Scénario | Délai |
|---|---|
| Bascule quotidienne réussie | ~40s (fenêtre sans trafic public) |
| Panne RPi actif → failover automatique | une période de `health-watch.sh`, plus ~50s de vérification et de démarrage |
| Panne RPi actif → intervention manuelle | voir ci-dessous |

---

## Intervention manuelle (site HS)

La procédure ne s'écrit pas ici : elle vit dans `CLAUDE.md` (« Infrastructure —
l'essentiel », **Site HS**) et dans la skill `infra-rpi`, tenues à jour avec les
scripts, comme `docs/deploy-rpi5-auto.md` le fait depuis #1049. Une copie de cette
procédure a dérivé ici (#2918) : elle démarrait l'application sans promotion.

Ce qu'elle garantit, et pourquoi on ne l'improvise pas :

- **Avant de suspecter un nœud** : deux sondes indépendantes (`curl
  http://<actif>/api/health` depuis l'autre RPi) — une panne du chemin public ne se
  répare pas par une bascule ;
- la base du standby est une **réplique** : elle ne sert qu'une fois **promue**,
  par `lib-promotion.sh` (`decider_prise_de_main`), jamais démarrée vide ;
- les services se démarrent **par leurs listes** (`$SERVICE_BASE`, puis
  `$SERVICES_APPLICATIFS`, `lib-applicatifs.sh`), après `env_role_appliquer .env
  actif` ; jamais une commande compose sans liste de services ;
- un nœud revenu ne se relance jamais en primaire : sa base est isolée puis
  reconstruite en réplique (`boot-role-guard.sh`, `reconstruire-replique.sh`) ;
  **C37** et le point 22 du pré-check disent deux primaires.

---

## Flag `.active`

Fichier `/opt/5hostachy/.active` présent sur les deux RPi. Contient `rpi1` ou `rpi2`.

- La bascule quotidienne le met à jour sur les **deux** RPi simultanément
- Le health-watch le met à jour **uniquement sur le RPi standby** lors d'un failover
- Si absent : `bascule.sh` et `health-watch.sh` s'arrêtent sans action

---

## L'onglet Maintenance sur la référence (sorti du manuel, #2924)

Le manuel est servi par toute installation : il ne décrit plus ce qui n'existe que
sur la référence. Voici comment l'onglet *Admin › Exploitation › Maintenance* se
lit sur ses deux Raspberry Pi.

- **Tâches planifiées** — une ligne par tâche, détaillée nœud par nœud (`RPI1`,
  `RPI2`, d'après `INSTANCE_ID`). La **copie hors site** fait exception : lancée
  depuis le poste et non par un nœud, elle n'a qu'une ligne, qui nomme le nœud
  d'où vient l'archive du jour. La bascule, la sauvegarde et l'agrégation de
  télémétrie ne tournent que sur le nœud **actif** : après un basculement
  automatique, un nœud peut ne pas avoir été actif deux nuits de suite, et sa
  ligne dit alors *Pas actif à l'heure*, en gris — la tâche a tourné sur l'autre.
  Elle ne passe au rouge que si la tâche elle-même ne tourne plus, ou si le nœud
  se tait plus de trois nuits.
- **Contrôles de fiabilité** — `check-reliability`, toutes les 15 minutes sur
  chaque nœud (site public, split-brain, tunnel, parité du code, disque, mises à
  jour système…). Les constats qui portent sur les deux nœuds s'affichent une
  fois, sous **Les deux nœuds**, rapportés par le nœud actif.
- **Audit de sécurité nocturne** — `audit-securite`, chaque nuit sur chaque nœud ;
  les sondes de scanners et les forçages de comptes ne se lisent que sur l'actif.
- **Version au pied de page** — courte, suivie du nœud qui sert : « v3.122.5 · RPi1 ».
- **Archives de conservation des affaires** — la sauvegarde hors site les copie
  sur le poste, sous `archives-affaires/` de sa destination
  (`scripts/poste/export-hors-site.sh` : `/Volumes/Data/Backup` sur le Mac,
  `C:\Backup` sous Windows) ; le serveur retire sa copie 30 jours après, le
  poste supprime la sienne 5 ans après l'avoir reçue (#3802).
- **Bâtiments** — la légende du kanban de l'accueil et les périmètres disent
  « Bât. 1 (D) » à « Bât. 4 (A) » : la lettre de l'acte, saisie dans *Imports ›
  État descriptif*.

Sur une installation à **un seul serveur** sans `INSTANCE_ID`, ce que le code
affiche (lu dans le code, non observé) : les tâches enregistrent un nœud vide —
la colonne *Nœud* dit « non enregistré », sans sous-ligne par nœud ; les cartes
*Contrôles de fiabilité* et *Audit de sécurité nocturne* disent *Aucun rapport
reçu* (leurs scripts sont des crons de la référence, `infra/points-entree/`, que
l'installation standard ne pose pas) ; le bloc **Les deux nœuds** n'apparaît pas.

## Adresses réseau

| Machine | Hostname | IP locale | Rôle |
|---|---|---|---|
| RPi5 #1 | PhT-RB5 | 192.168.1.222 | actif ou standby : `.active` le dit |
| RPi5 #2 | PhT-RB5i2 | 192.168.1.223 | actif ou standby : `.active` le dit |

Accès SSH : `ssh ptressard@192.168.1.222` (ou `.223`)
Projet : `/opt/5hostachy/`
Logs bascule : `/var/log/hostachy-bascule.log`
Logs health-watch : `/var/log/hostachy-health-watch.log`
