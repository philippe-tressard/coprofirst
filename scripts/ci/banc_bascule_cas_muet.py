"""Les cas du banc de la bascule où la connexion au pair devient MUETTE en route (#4468).

Le pair ne répond plus, pas même aux signaux de vie : la commande en cours est perdue, et
se traite comme une commande en échec. Un pair vivant, lui, n'est jamais coupé, quel que
soit le temps que prend sa commande.
"""

from __future__ import annotations

from banc_bascule_cas import ANNULEE, Cas

#: Où la connexion se perd, une fois le site coupé : phase, après quel geste, commande en cours.
APRES_COUPURE = (
    (2, "coupe", "rsync"),
    (2, "coupe", "docker run"),
    (3, "coupe", "docker exec -i"),
    (4, "base_arretee", "docker exec -i"),
    (5, "coupe", "demarrer_conteneurs"),
    (6, "coupe", "while"),
)


def _perdue(depuis: str, pendant: str, **reste) -> dict:
    """Une connexion perdue ; le pair répond à la suivante (il a redémarré)."""
    return {"muet": {"depuis": depuis, "pendant": pendant, "reveil": 80, **reste}}


CAS_MUETS = [
    *(
        Cas(
            f"connexion perdue en phase {phase} (« {pendant} ») : retour arrière, et courriel",
            pannes=_perdue(depuis, pendant),
            dit=(f"ÉCHEC en phase {phase}", ANNULEE),
            courriel="rpi1 sert de nouveau",
        )
        for phase, depuis, pendant in APRES_COUPURE
    ),
    *(
        Cas(
            f"connexion perdue en phase {phase}, la commande finit chez le pair : il est relu",
            pannes=_perdue(depuis, pendant, finit=True),
            dit=(f"ÉCHEC en phase {phase}", ANNULEE),
            courriel="rpi1 sert de nouveau",
        )
        for phase, depuis, pendant in APRES_COUPURE[3:]
    ),
    Cas(
        "connexion perdue pendant la copie des fichiers : annulée, le site intact",
        pannes=_perdue("verrous", "rsync"),
        coupure=False,
        code=255,
        dit=("AVANT la coupure",),
        courriel="arrêt en phase 1",
    ),
    Cas(
        "connexion perdue à la dernière lecture avant la coupure : elle se relit",
        pannes=_perdue("verrous", "getent"),
        sert="rpi2",
        code=0,
        dit=("relu dans 20 s", "Bascule terminée"),
    ),
    Cas(
        "connexion perdue pendant l'obtention des images : annulée, le site intact",
        pannes={"muet": {"pendant": "obtenir_images"}},
        coupure=False,
        joignable=False,
        dit=("AVANT la coupure",),
        courriel="le code de rpi2",
    ),
    Cas(
        "le pair se tait en phase 2 et ne revient pas : rpi1 reprend, et le dit",
        pannes={"muet": {"depuis": "coupe", "pendant": "docker run"}},
        joignable=False,
        dit=("ÉCHEC en phase 2", "Conteneurs locaux relancés"),
        courriel="n'est pas constaté à l'arrêt",
    ),
    *(
        Cas(
            f"le pair se tait {ou} et ne revient pas : la base d'ici ne repart pas",
            pannes={"muet": {"depuis": depuis, "pendant": pendant, "finit": True}},
            sert=None,
            actifs=("rpi2", "rpi1"),
            publics=publics,
            joignable=False,
            dit=(f"ÉCHEC en phase {phase}", "Base locale NON relancée"),
            courriel="SITE COUPÉ",
        )
        for ou, phase, depuis, pendant, publics in (
            ("pendant sa promotion", 4, "base_arretee", "docker exec -i", ("rpi1",)),
            ("au démarrage de l'API", 5, "promu", "hostachy_api curl", ("rpi1", "rpi2")),
        )
    ),
    Cas(
        "le pair se tait 45 s puis répond : rien n'est coupé, la bascule aboutit",
        pannes=_perdue("coupe", "demarrer_conteneurs", reveil=45, reprend=True),
        sert="rpi2",
        code=0,
        tait=("ÉCHEC en phase",),
    ),
    Cas(
        "des commandes longues et sans sortie chez un pair vivant : aucune n'est coupée",
        pannes={
            "longues": {
                "obtenir_images": 400,
                ":/tmp/sync_uploads": 300,
                ":/tmp/sync_wa_auth": 300,
                "demarrer_conteneurs": 300,
            }
        },
        sert="rpi2",
        code=0,
        dit=("Bascule terminée",),
        tait=("ÉCHEC en phase",),
    ),
]
