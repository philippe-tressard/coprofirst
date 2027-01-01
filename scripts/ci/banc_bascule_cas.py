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
]
