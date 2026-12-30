"""Combien de temps un ancien détenteur reste écrit (#4362).

L'historique sert à retrouver une clé perdue ou un matériel abîmé : il dit qui l'avait. Passé un
an, il ne dit plus rien d'utile, sauf la DERNIÈRE détention de chaque objet, la seule piste quand
il manque à l'appel : elle reste trois ans. Ce qui est encore dehors ne s'efface pas.

La politique de confidentialité compose ses durées de ces constantes. Jouée chaque nuit, une
famille de `maintenance.FAMILLES` (`purges_quotidiennes`).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import and_, delete, or_
from sqlmodel import Session, col

from app.models.materiel import DetentionObjet
from app.utils.materiel.lecture import dernieres_par_objet

#: Une détention finie.
CONSERVATION_DETENTIONS_JOURS = 365
#: La dernière de chaque objet.
CONSERVATION_DERNIERE_DETENTION_JOURS = 3 * 365


def purger(session: Session, maintenant: datetime) -> int:
    """Efface les détentions échues. Sans `commit` : l'appelant valide."""
    ordinaire = maintenant - timedelta(days=CONSERVATION_DETENTIONS_JOURS)
    derniere = maintenant - timedelta(days=CONSERVATION_DERNIERE_DETENTION_JOURS)
    return session.execute(
        delete(DetentionObjet).where(
            or_(
                col(DetentionObjet.rendu_le) < derniere,
                and_(
                    col(DetentionObjet.rendu_le) < ordinaire,
                    col(DetentionObjet.id).not_in(dernieres_par_objet()),
                ),
            )
        )
    ).rowcount


__all__ = [
    "CONSERVATION_DERNIERE_DETENTION_JOURS",
    "CONSERVATION_DETENTIONS_JOURS",
    "purger",
]
