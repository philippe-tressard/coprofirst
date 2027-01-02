"""Les pannes posées par le banc de la bascule (`banc_bascule.py`, #4468), et l'état attendu.

Une panne se nomme ici, et se joue dans `banc_bascule_noeud.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Cas:
    """Une panne posée, et l'état attendu après le script (rpi1 était l'actif)."""

    nom: str
    pannes: dict = field(default_factory=dict)
    resolution: dict = field(default_factory=lambda: {"rpi1": 0.02, "rpi2": 0.02})
    limite: str = "15s"
    args: tuple = ()
    sert: str | None = "rpi1"  # le nœud qui répond au public à la fin ; None : aucun
    code: int = 1
    joignable: bool = True  # le pair répond-il encore à la fin ?
    verrous_d_un_autre: bool = False  # déjà posés au départ, par un autre : ils doivent rester
    #: Ce que dit le `.active` de (rpi1, rpi2) à la fin ; None : celui qui sert, des deux côtés.
    actifs: tuple | None = None
    publics: tuple | None = None  # les nœuds dont le .env a l'origine publique ; None : qui sert
    reste: tuple = ()  # ce que la panne laisse tourner sans servir, et que le script doit DIRE
    un_instant: bool = False  # deux primaires, le temps que le script le voie et arrête le pair
    noyau: str = "exit 0"  # ce que fait noyau-standby.sh, en tout dernier
    coupure: bool = True  # le tunnel de l'actif a-t-il été arrêté ?
    dit: tuple = ()  # motifs attendus au journal
    tait: tuple = ()  # motifs refusés au journal
    courriel: str | None = None  # motif attendu dans un courriel ; None : aucun courriel
    courriel_tait: str = ""  # motif refusé dans un courriel


ANNULEE = "BASCULE ANNULÉE"
CAS = [
    Cas("sans panne, le pair prend la main", sert="rpi2", code=0, dit=("Bascule terminée",)),
    Cas(
        "l'API du pair met trois sondes à répondre : aucun retour arrière",
        pannes={"api-rpi2": 3},
        sert="rpi2",
        code=0,
        tait=("ÉCHEC en phase",),
    ),
    Cas(
        "01/01/2027 : le tunnel du pair ne démarre pas",
        pannes={"tunnel-rpi2": True},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="reconstruire-replique.sh --oui",
    ),
    Cas(
        "le tunnel du pair démarre au troisième essai : la bascule aboutit",
        pannes={"tunnel-rpi2": 2},
        sert="rpi2",
        code=0,
        tait=("ÉCHEC en phase",),
    ),
    Cas(
        "l'arrêt de l'application locale échoue (phase 2, par `run`)",
        pannes={"compose-stop-rpi1": 1},
        dit=("ÉCHEC en phase 2", ANNULEE),
        courriel="phase 2",
    ),
    Cas(
        "l'arrêt du primaire local échoue : le pair n'est pas promu (phase 3)",
        pannes={"compose-stop-base-rpi1": True},
        dit=("ÉCHEC en phase 3", ANNULEE),
        courriel="phase 3",
    ),
    Cas(
        "la promotion échoue",
        pannes={"promotion": True},
        dit=("ÉCHEC en phase 4", ANNULEE),
        courriel="phase 4",
    ),
    Cas(
        "les conteneurs du pair ne démarrent pas (phase 5, par `run`)",
        pannes={"compose-up-rpi2": True},
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="phase 5",
    ),
    Cas(
        "l'API du pair ne répond jamais",
        pannes={"api-rpi2": True},
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="phase 5",
    ),
    Cas(
        "l'URL publique ne répond jamais",
        pannes={"url-publique": True},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="phase 6",
    ),
    Cas(
        "le tunnel local met trois essais à repartir au retour arrière",
        pannes={"tunnel-rpi2": True, "tunnel-rpi1": 3},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="phase 6",
    ),
    Cas(
        "aucun tunnel ne démarre : le retour arrière le DIT",
        pannes={"tunnel-rpi2": True, "tunnel-rpi1": True},
        sert=None,
        actifs=("rpi1", "rpi1"),
        publics=("rpi1",),
        dit=("ÉCHEC en phase 6", "tunnel de rpi1 n'a pas démarré"),
        tait=("maintenu/relancé",),
        courriel="SITE COUPÉ",
    ),
    Cas(
        "le pair devient injoignable après sa promotion : la base locale ne repart pas",
        pannes={"ssh-apres-promotion": True},
        sert=None,
        actifs=("rpi2", "rpi1"),
        publics=("rpi1",),
        joignable=False,
        dit=("Base locale NON relancée", ".active de ce nœud → rpi2"),
        tait=("rpi1 reste actif",),
        courriel="SITE COUPÉ",
    ),
    Cas(
        "le SSH vers le pair hoquette pendant l'isolement : il se reprend",
        pannes={"ssh-apres-promotion": 4},
        dit=("ÉCHEC en phase 4", "essai 1 sur 3", ANNULEE),
        courriel="phase 4",
    ),
    Cas(
        "le pair est injoignable au retour arrière, rien n'est promu : cela se dit",
        pannes={"ssh-apres-coupure": True},
        joignable=False,
        dit=("BASCULE ANNULÉE", "n'est pas constaté à l'arrêt"),
        tait=("rpi1 sert de nouveau",),
        courriel="n'est pas constaté à l'arrêt",
    ),
    Cas(
        "l'arrêt du tunnel du pair est refusé deux fois : il se reprend",
        pannes={"url-publique": True, "tunnel-stop-rpi2": 2},
        dit=("NON confirmé", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "l'arrêt du tunnel du pair est toujours refusé : deux tunnels, et cela se dit",
        pannes={"url-publique": True, "tunnel-stop-rpi2": True},
        reste=("tunnel rpi2",),
        dit=("NON confirmé", "n'est pas constaté à l'arrêt"),
        tait=("rpi1 sert de nouveau", "tunnel et application arrêtés"),
        courriel="n'est pas constaté à l'arrêt",
    ),
    Cas(
        "SSH rompu en phase 5, la commande distante finit après l'isolement",
        pannes={"orpheline-conteneurs": 1},
        un_instant=True,
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "SSH rompu en phase 6, la boucle distante relance le tunnel du pair",
        pannes={"orpheline-tunnel": 1},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "une commande orpheline finit APRÈS une première relecture à vide du pair",
        pannes={"orpheline-tardive": 1},
        dit=("ÉCHEC en phase 6", "nouvel arrêt", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "la promotion aboutit en retard, sur une base dont l'arrêt était refusé",
        pannes={"promotion-tardive": True, "compose-stop-base-rpi2": 3},
        un_instant=True,
        dit=("ÉCHEC en phase 4", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "la promotion échoue net, l'arrêt du pair est refusé : le site revient, et cela se dit",
        pannes={"promotion": True, "compose-stop-base-rpi2": True},
        dit=("ÉCHEC en phase 4", "n'est pas constaté à l'arrêt"),
        courriel="n'est PAS constatée à l'arrêt",
        courriel_tait="isolée, est arrêtée",
    ),
    Cas(
        "un signal arrête le script pendant la phase 5 : le retour arrière se joue",
        pannes={"signal-rpi2": 1},
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="phase 5",
    ),
    Cas(
        "la phase 7 échoue dès son premier geste : ce nœud ne se croit plus actif",
        pannes={"chmod-rpi1": True},
        sert="rpi2",
        actifs=("rpi2", "rpi1"),
        publics=("rpi1", "rpi2"),
        dit=("ÉCHEC en phase 7",),
        courriel="sa fin a échoué",
    ),
    Cas(
        "le pair ne répond plus en phase 7, avant qu'il se sache actif",
        pannes={"ssh-phase-7": True},
        sert="rpi2",
        code=255,
        #  Le pair sert et se croit encore standby : écart connu, ouvert au ticket #4468.
        actifs=("rpi2", "rpi1"),
        dit=("ÉCHEC en phase 7",),
        courriel="sa fin a échoué",
    ),
    Cas(
        "le nouveau standby redémarre pour son noyau : ce n'est pas un échec",
        noyau='kill -TERM "$PPID"; sleep 1',
        sert="rpi2",
        code=143,
        dit=("Bascule terminée",),
        tait=("ÉCHEC",),
    ),
    Cas(
        "la réplique du pair ne reçoit pas le journal : rien n'est coupé",
        pannes={"replique-muette": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="réplique",
    ),
    Cas(
        "le pair résout les noms du tunnel en 5 s : rien n'est coupé",
        resolution={"rpi1": 0.02, "rpi2": 5.0},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="rpi2",
    ),
    Cas(
        "ce nœud résout les noms en 5 s : le retour arrière n'aurait pas de tunnel",
        resolution={"rpi1": 5.0, "rpi2": 0.02},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="rpi1",
    ),
    Cas(
        "le pair ne résout pas les noms du tunnel : rien n'est coupé",
        pannes={"noms-rpi2": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="rpi2",
    ),
    Cas(
        "le jugement meurt sans rien écrire : rien n'est coupé",
        pannes={"jugement-tue": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="sans réponse",
    ),
    Cas(
        "le pair est injoignable : rien n'est coupé, et cela se dit",
        pannes={"ssh": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="injoignable",
    ),
    Cas(
        "le disque du pair est plein : rien n'est coupé, et le verrou d'un autre reste",
        pannes={"disque-rpi2": True},
        coupure=False,
        verrous_d_un_autre=True,
        dit=("AVANT la coupure",),
        courriel="50 Mo libres",
    ),
    Cas(
        "l'espace disque du pair ne se lit pas (rien) : rien n'est coupé, et cela se dit",
        pannes={"df-rpi2": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="l'espace disque de rpi2 ne se lit pas",
    ),
    Cas(
        "l'espace disque du pair n'est pas un nombre : rien n'est coupé, et cela se dit",
        pannes={"df-tiret-rpi2": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="l'espace disque de rpi2 ne se lit pas",
    ),
    Cas(
        "les conteneurs du pair ne se comptent pas : rien n'est coupé, et cela se dit",
        pannes={"docker-ps-rpi2": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="ne se comptent pas",
    ),
    Cas(
        "le code du pair ne se synchronise pas : rien n'est coupé, un seul courriel",
        pannes={"fetch-rpi2": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="le code de rpi2",
    ),
    Cas(
        "la copie des fichiers vers le pair échoue (phase 1, par `run`) : cela se dit",
        pannes={"rsync-rpi1": True},
        coupure=False,
        dit=("rien n'a été coupé",),
        courriel="phase 1",
    ),
    Cas(
        "le volume des fichiers ne se lit pas (phase 1, sans `run`) : cela se dit",
        pannes={"volume": True},
        coupure=False,
        dit=("rien n'a été coupé",),
        courriel="phase 1",
    ),
    Cas(
        "le serveur de courriel se tait : l'envoi est borné, le script finit",
        pannes={"replique-muette": True, "courriel-muet": True},
        coupure=False,
        dit=("Échec d'envoi de l'alerte",),
    ),
    Cas(
        "le pair refuse tout arrêt et répond encore : ne pas arrêter sa base",
        pannes={
            "url-publique": True,
            "tunnel-stop-rpi2": True,
            "compose-stop-rpi2": True,
            "compose-stop-base-rpi2": True,
        },
        sert="rpi2",
        actifs=("rpi2", "rpi1"),
        publics=("rpi1",),
        dit=("Base locale NON relancée",),
        courriel="NE PAS arrêter la base de rpi2",
        courriel_tait="sur rpi2 : cd /opt/5hostachy && docker compose stop",
    ),
    Cas(
        "le réseau local se rompt, le pair sert seul : le courriel ne dit pas « coupé »",
        pannes={"partition": True},
        sert="rpi2",
        actifs=("rpi2", "rpi1"),
        publics=("rpi1", "rpi2"),
        joignable=False,
        dit=("Base locale NON relancée",),
        courriel="NE PAS arrêter la base de rpi2",
        courriel_tait="COUPÉ",
    ),
    Cas(
        "la base est reprise ici, l'application du pair répond encore : sa base n'est pas à garder",
        pannes={"url-publique": True, "compose-stop-rpi2": True, "tunnel-rpi1": True},
        sert=None,
        actifs=("rpi1", "rpi1"),
        publics=("rpi1",),
        dit=("il ne sert PAS encore",),
        courriel="SITE COUPÉ",
        courriel_tait="NE PAS arrêter la base",
    ),
    Cas(
        "la base promue refuse de s'arrêter, mais le pair ne sert pas : l'arrêter d'abord",
        pannes={"url-publique": True, "compose-stop-base-rpi2": True},
        sert=None,
        actifs=("rpi2", "rpi1"),
        publics=("rpi1",),
        dit=("Base locale NON relancée",),
        courriel="sur rpi2 : cd /opt/5hostachy && docker compose stop",
        courriel_tait="NE PAS arrêter la base",
    ),
    Cas(
        "SSH figé dès l'échec, la base du pair promue : le courriel part quand même",
        pannes={"compose-up-rpi2": True, "ssh-fige": True},
        sert=None,
        actifs=("rpi2", "rpi1"),
        publics=("rpi1", "rpi2"),
        joignable=False,
        #  Une limite dépassée n'est pas un arrêt : ni pour l'application, ni pour la base.
        dit=(
            "de l'application NON confirmé",
            "promue du peer NON confirmé",
            "base du pair illisible",
        ),
        tait=("tunnel et application arrêtés", "ARRÊTÉE (isolée)"),
        courriel="SITE COUPÉ",
    ),
    Cas(
        "SSH figé à la relance d'ici, sans tunnel : le courriel part quand même",
        pannes={"tunnel-rpi2": True, "tunnel-rpi1": True, "ssh-fige-a-la-relance": True},
        sert=None,
        actifs=("rpi1", "rpi1"),
        publics=("rpi1",),
        joignable=False,
        dit=("tunnel non lu, conteneurs non comptés, base non lue",),
        courriel="SITE COUPÉ",
    ),
    Cas(
        "l'arrêt du pair dure 80 s, comme il en a le droit : il est attendu",
        pannes={"url-publique": True, "arret-lent": True},
        dit=("ÉCHEC en phase 6", ANNULEE),
        tait=("NON confirmé",),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "chaque arrêt du pair se fige, la relance d'ici traîne : le verrou se redate",
        pannes={
            "promotion": True,
            "arret-fige": True,
            "relance-lente": True,
            "tunnel-rpi1": True,
        },
        sert=None,
        actifs=("rpi1", "rpi1"),
        publics=("rpi1",),
        dit=("ÉCHEC en phase 4", "NON confirmé", "il ne sert PAS encore"),
        courriel="n'est PAS constatée à l'arrêt",
    ),
    Cas(
        "le tunnel et l'API d'ici reviennent pendant la surveillance : le site n'est pas coupé",
        pannes={
            "tunnel-rpi2": True,
            "tunnel-rpi1": True,
            "tunnel-tardif-rpi1": 1,
            "api-tardive-rpi1": True,
        },
        dit=("tunnel de rpi1 n'a pas démarré", "L'API locale ne répond pas", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "verrous rendus, une autre opération pose les siens : la sortie les laisse",
        noyau='touch "$BANC/rpi1/.bascule-lock" "$BANC/rpi2/.bascule-lock"',
        sert="rpi2",
        code=0,
        verrous_d_un_autre=True,
        dit=("Bascule terminée",),
    ),
    Cas(
        "le code du pair ne se synchronise pas, puis son SSH se fige au diagnostic",
        pannes={"fetch-rpi2": True, "fetch-fige": True},
        coupure=False,
        dit=("AVANT la coupure", "diagnostic verbeux"),
        courriel="le code de rpi2",
    ),
    Cas(
        "une limite de démarrage plus longue admet une résolution lente",
        resolution={"rpi1": 5.0, "rpi2": 5.0},
        limite="1min 30s",
        sert="rpi2",
        code=0,
    ),
    Cas(
        "--dry-run ne touche à rien, même quand la réplique est muette",
        pannes={"replique-muette": True},
        args=("--dry-run",),
        coupure=False,
    ),
    Cas("--dry-run ne touche à rien", args=("--dry-run",), coupure=False, code=0),
    Cas(
        "--dry-run laisse en place les verrous d'une vraie opération, et ne se dit pas bascule",
        args=("--dry-run",),
        coupure=False,
        code=0,
        verrous_d_un_autre=True,
        tait=("Bascule terminée", "Lock bascule supprimé"),
    ),
    Cas(
        "--dry-run n'envoie aucun courriel, même refusé d'entrée",
        pannes={"ssh": True},
        args=("--dry-run",),
        coupure=False,
    ),
]
