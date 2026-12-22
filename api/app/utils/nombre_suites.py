"""Le nombre de suites d'un dossier, pour un lecteur — lu sans ouvrir le dossier (#3853).

## Pourquoi ce module

Arbitré le 21/12/2026 sur maquette (B « Gouttière », parmi cinq) : la carte
REPLIÉE d'un dossier dit combien de suites il porte, dans sa gouttière, au Fil
comme dans Dossiers. Jusque-là, le compte « La suite · n » ne se lisait qu'une
fois la carte dépliée, et l'écran le calculait sur la liste reçue.

## Ce qu'on compte — le même nombre que la carte dépliée

Les entrées du fil (`utils/evolutions.fil_de`) que CE lecteur voit
(`GET /tickets/{id}/evolutions`), hors Suites de synthèse — que la rubrique « La
suite » de la carte dépliée écarte (`entreesDuFil`, front). Commentaires,
changements d'état, réponses et relances comptent donc. Ce que ce lecteur a
masqué (#2861) ne compte pas : il ne le verrait pas en ouvrant.

🔴 Servi, jamais recompté par l'écran : les apps iOS et Android le lisent tel
quel. 🔒 `tests/test_nombre_suites.py` compare le nombre servi au fil servi.

⚠️ Une requête GROUPÉE pour toute une liste (#1838) : `/tickets` et `/flux`
gardent le même compte de requêtes pour 5 et pour 40 dossiers
(`test_requetes_listes_affaires.py`).
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Optional

from sqlalchemy import or_
from sqlmodel import Session, col, func, select

from app.models.core import TicketEvolution, Utilisateur
from app.utils.masquage import auteurs_masques
from app.utils.synthese_affaire.lecture import TYPE_SYNTHESE


def nombre_de_suites(
    session: Session, ids: Iterable[int], lecteur: Optional[Utilisateur]
) -> Counter:
    """Par dossier, le nombre de suites que ce lecteur voit — 0 si aucune.

    Sans lecteur (une lecture interne), rien n'est masqué."""
    ids = [i for i in ids if i is not None]
    if not ids:
        return Counter()
    requete = (
        select(TicketEvolution.ticket_id, func.count())
        .where(
            col(TicketEvolution.ticket_id).in_(ids),
            TicketEvolution.type != TYPE_SYNTHESE,
        )
        .group_by(TicketEvolution.ticket_id)
    )
    masques = auteurs_masques(session, lecteur) if lecteur else frozenset()
    if masques:
        #  Comme `masquage.garder` : une entrée sans auteur reste.
        requete = requete.where(
            or_(
                col(TicketEvolution.auteur_id).is_(None),
                col(TicketEvolution.auteur_id).not_in(masques),
            )
        )
    return Counter(dict(session.exec(requete).all()))
