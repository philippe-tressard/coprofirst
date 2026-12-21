"""Les aides des tests du Reporting CS — une affaire posée en base.

Elle vivait dans `test_suivi_affaires.py` ; le point conseil syndical / syndic
(#2041) en a besoin aussi : elle vit ici plutôt que d'être recopiée (#1495).
"""

from __future__ import annotations

import json

from sqlmodel import Session

from app.models.tickets import Ticket, TicketEvolution
from tests.aides_base import compte, poser
from tests.aides_horloge import il_y_a_jours

_numero = [0]


def affaire_ouverte(moteur, titre="Interphone muet", *, jours=0, **champs) -> int:
    """Une affaire ouverte il y a `jours` jours, panne de toute la résidence par défaut."""
    _numero[0] += 1
    champs.setdefault("categorie", "panne")
    champs.setdefault("statut", "ouvert")
    champs.setdefault("perimetre_cible", json.dumps(["résidence"], ensure_ascii=False))
    with Session(moteur) as s:
        #  `auteur_id=None` : une affaire sans auteur résident (saisie par le conseil).
        if "auteur_id" not in champs:
            champs["auteur_id"] = compte(s, prefixe="auteur", nom="Durand", prenom="Reine").id
        t = Ticket(
            numero=f"S-{_numero[0]:04d}",
            titre=titre,
            description="<p>La platine ne sonne <strong>plus</strong>.</p>",
            cree_le=il_y_a_jours(jours),
            **champs,
        )
        s.add(t)
        s.commit()
        return t.id


def suites_du_voisin_et_d_un_autre(moteur, affaire: int, voisin: int, *autres) -> None:
    """Deux suites d'une affaire — l'une du voisin, l'autre sans auteur — et `autres` (des
    lignes posées avec elles) : le cas d'un auteur qu'un lecteur masque (#2861), lu par les
    masquages et par le nombre de suites de la gouttière (#3853)."""
    poser(
        moteur,
        TicketEvolution(
            ticket_id=affaire, type="commentaire", contenu="Du voisin", auteur_id=voisin
        ),
        TicketEvolution(ticket_id=affaire, type="commentaire", contenu="D'un autre"),
        *autres,
    )
