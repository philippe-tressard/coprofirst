"""La date d'entrée d'un bail, telle que l'API la SERT quand personne ne la connaît (#3956).

La base garde un vide. Les apps publiées, elles, décodent `date_entree` comme une date
obligatoire (`contrat/circulation`) : un vide y ferait échouer toute la liste des baux.
L'API leur sert donc le jour de la SAISIE, et dit à côté que ce n'est pas la date
d'entrée (`date_entree_connue`) : le site affiche alors « non renseignée ».
"""

from __future__ import annotations

from app.utils import horloge


def entree_servie(bail) -> dict:
    """`date_entree` et `date_entree_connue`, à poser sur la lecture d'un bail."""
    connue = bail.date_entree is not None
    return {
        "date_entree": bail.date_entree if connue else horloge.a_paris(bail.cree_le).date(),
        "date_entree_connue": connue,
    }


__all__ = ["entree_servie"]
