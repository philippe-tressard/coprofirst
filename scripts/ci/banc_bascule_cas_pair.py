"""Les cas du banc de la bascule où le PAIR se fige, traîne ou prend la main (#4468).

La suite de `banc_bascule_cas.py`, jouée avec lui : un pair qui ne répond plus n'est ni un
pair à l'arrêt, ni un pair qui nous attend.
"""

from __future__ import annotations

from banc_bascule_cas import ANNULEE, Cas

CAS_DU_PAIR = [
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
        "le pair se fige pendant la première relecture, puis pendant la surveillance",
        pannes={
            "tunnel-rpi2": True,
            "gels": [(0, 370), (565, 935)],
            "api-muette-rpi1": 1,
        },
        #  Sans redater entre les deux, le verrou d'ici expirerait avant la fin.
        dit=("rpi1 répond, mais rpi2 n'est pas constaté à l'arrêt",),
        courriel="n'est pas constaté à l'arrêt",
    ),
    Cas(
        "le pair est lent, 40 s par commande, mais s'arrête : la base d'ici repart",
        pannes={"tunnel-rpi2": True, "pair-lent": True},
        dit=("Conteneurs locaux relancés",),
        tait=("Base locale NON relancée",),
        courriel="n'est pas constaté à l'arrêt",
    ),
    Cas(
        "SSH suspendu en phase 2, le pair prend la main : rien ne s'arrête chez lui",
        pannes={"prise-de-main": {"pendant": "docker run", "promue": True}},
        sert="rpi2",
        publics=("rpi1", "rpi2"),
        dit=("ÉCHEC en phase 2", "on n'arrête plus rien sur rpi2"),
        tait=("tunnel et application arrêtés", "Conteneurs locaux relancés"),
        courriel="rpi2 SERT SEUL",
    ),
    Cas(
        "SSH suspendu en phase 3, le pair prend la main : rien ne s'arrête chez lui",
        pannes={"prise-de-main": {"pendant": "docker exec -i", "promue": True}},
        sert="rpi2",
        publics=("rpi1", "rpi2"),
        dit=("ÉCHEC en phase 3", "on n'arrête plus rien sur rpi2"),
        tait=("tunnel et application arrêtés", "Conteneurs locaux relancés"),
        courriel="NE PAS arrêter la base de rpi2",
    ),
    Cas(
        "le pair prend la main pendant son isolement : la base d'ici ne repart pas",
        pannes={
            "compose-stop-rpi1": 1,
            "prise-de-main": {"pendant": "stop cloudflared", "promue": True, "apres": True},
        },
        sert="rpi2",
        publics=("rpi1", "rpi2"),
        dit=("ÉCHEC en phase 2", "on ne relance rien sur rpi1"),
        tait=("Conteneurs locaux relancés",),
        courriel="NE PAS arrêter la base de rpi2",
    ),
    Cas(
        "le pair prend la main entre deux essais du retour arrière : on s'arrête là",
        pannes={
            "promotion": True,
            "prise-de-main": {
                "depuis": "retour",
                "pendant": "pg_stat_wal_receiver",
                "promue": True,
            },
        },
        sert="rpi2",
        publics=("rpi1", "rpi2"),
        dit=("ÉCHEC en phase 4", "(essai 1 sur 3)", "on ne relance rien sur rpi1"),
        tait=("Conteneurs locaux relancés",),
        courriel="NE PAS arrêter la base de rpi2",
    ),
    Cas(
        "le .active d'ici est vide à l'échec : il ne désigne pas le pair, la base d'ici repart",
        pannes={"promotion": True, "active-vide": True},
        actifs=("", "rpi1"),
        dit=("ÉCHEC en phase 4", ANNULEE),
        tait=("a écarté ce nœud",),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "le pair a isolé ce nœud, sa promotion n'a pas abouti : son verrou reste, et cela se dit",
        pannes={"prise-de-main": {"pendant": "docker exec -i", "promue": False}},
        sert=None,
        actifs=("rpi2", "rpi1"),
        publics=("rpi1",),
        verrou_du_pair=True,
        dit=("ÉCHEC en phase 3", "on n'arrête plus rien sur rpi2"),
        tait=("Conteneurs locaux relancés",),
        #  L'isolement a retiré à ce nœud le démarrage automatique de son tunnel : le rendre.
        courriel="whatsapp-bridge && sudo systemctl enable cloudflared && sudo systemctl start",
        courriel_tait="NE PAS arrêter la base",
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
]
