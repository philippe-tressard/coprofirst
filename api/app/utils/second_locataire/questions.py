"""Après l'accord du conseil, que reste-t-il à demander dans « Mes lots » (#4456, #4482) ?

« Même foyer », ou le départ du précédent, donne à un locataire le logement en cause, avec son bail
s'il en avait un à son nom. La cave ou la place louée avec ne s'y décide pas : elle se demande
encore. Sa propre réponse, un bail ou un lot qui lui vient d'ailleurs ferment les questions — quelqu'un
d'autre a dit ce qu'il loue.

C'est la trace de l'historique qui le dit (`second_locataire/gestes`) : son arrivée, écrite par
quelqu'un d'autre que lui, sur chaque lot sans bail et sur chaque bail.
"""

from __future__ import annotations

from sqlmodel import Session, col, select

from app.models.bailleur import GesteBail, LocationBail, NatureGeste, StatutBail


def lots_donnes_par_le_conseil(session: Session, user_id: int, lies: set[int]) -> set[int]:
    """Tous les lots de ce locataire — ceux de ses liens, `lies`, et de ses baux en cours — si c'est
    le conseil qui lui a donné chacun ; sinon rien. Un départ écrit ne rouvre aucune question."""
    baux = session.exec(
        select(LocationBail).where(
            LocationBail.locataire_id == user_id, LocationBail.statut != StatutBail.termine
        )
    ).all()
    if any(bail.date_sortie_reelle for bail in baux):
        return set()
    donnes = session.exec(
        select(GesteBail.lot_id, GesteBail.bail_id).where(
            GesteBail.geste == NatureGeste.locataire_inscrit.value,
            GesteBail.locataire_id == user_id,
            col(GesteBail.acteur_id).is_distinct_from(user_id),
        )
    ).all()
    lots, ses_baux = {lot for lot, _ in donnes}, {bail for _, bail in donnes}
    if lies <= lots and {bail.id for bail in baux} <= ses_baux:
        return lies | {bail.lot_id for bail in baux}
    return set()


__all__ = ["lots_donnes_par_le_conseil"]
