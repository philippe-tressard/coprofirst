"""Ce qu'une demande close garde de quelqu'un, et combien de temps (#4370).

La demande reste : elle dit quel badge est parti chez qui, et ce qu'il a coûté. Ce que les gens y
ont ÉCRIT — le commentaire du demandeur, celui du conseil, le motif d'un refus, le nom de qui a
remis le badge — ne sert plus un an après : il s'efface. La demande part avec le compte.

Jouée chaque nuit, une famille de `maintenance.FAMILLES`. La politique de confidentialité compose
sa durée de cette constante.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import or_, update
from sqlmodel import Session, col

from app.models.validations import CommandeAcces

CONSERVATION_TEXTES_JOURS = 365


def purger(session: Session, maintenant: datetime) -> int:
    """Efface les textes échus. Sans `commit` : l'appelant valide."""
    textes = (
        CommandeAcces.motif,
        CommandeAcces.commentaire_cs,
        CommandeAcces.motif_refus,
        CommandeAcces.remis_par_nom,
    )
    return session.execute(
        update(CommandeAcces)
        .where(
            col(CommandeAcces.traite_le) < maintenant - timedelta(days=CONSERVATION_TEXTES_JOURS),
            or_(*(col(texte).is_not(None) for texte in textes)),
        )
        .values(motif=None, commentaire_cs=None, motif_refus=None, remis_par_nom=None)
        .execution_options(synchronize_session=False)
    ).rowcount


__all__ = ["CONSERVATION_TEXTES_JOURS", "purger"]
