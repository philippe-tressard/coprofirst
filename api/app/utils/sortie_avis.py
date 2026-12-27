"""Le locataire apprend la fin de sa location enregistrée d'avance, et son annulation (#4132).

Une sortie à venir ne lui retire rien avant ce jour, donc rien à l'écran ne la lui dirait : il
découvrirait ses badges éteints. Un message par personne, quel que soit le nombre de lots, selon
son profil et dans sa langue. Une sortie du jour ou passée ne s'annonce pas : elle est faite.

Le message ne dit ni qui l'a enregistrée ni qui arrive ensuite.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import NamedTuple, Optional

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.utils.cloche import sonner
from app.utils.dates_fr import date_longue
from app.utils.email.langue_envoi import figee, selon_langue
from app.utils.langue import langue_des_envois
from app.utils.libelles_lot import noms_des_lots

LIEN = "/mon-lot"


class Sortie(NamedTuple):
    """La sortie d'un bail vient de s'écrire : `le` jour dit, ou `None`, le locataire reste."""

    bail: LocationBail
    le: Optional[date]


def prevenir(session: Session, taches: BackgroundTasks | None, sorties: Iterable[Sortie]) -> None:
    """À appeler avant le commit : la cloche s'écrit avec la sortie, le courriel part après."""
    par_personne: dict[tuple[int, Optional[date]], list[Lot]] = {}
    for bail, le in sorties:
        lot = session.get(Lot, bail.lot_id)
        if bail.locataire_id is not None and lot is not None:
            par_personne.setdefault((bail.locataire_id, le), []).append(lot)
    for (compte_id, le), lots in par_personne.items():
        compte = session.get(Utilisateur, compte_id)
        if compte is not None and compte.actif:
            _dire(session, taches, compte, le, sorted(lots, key=lambda lot: lot.id))


def _dire(
    session: Session,
    taches: BackgroundTasks | None,
    compte: Utilisateur,
    le: Optional[date],
    lots: list[Lot],
) -> None:
    from app.utils.email import send_email

    langue = langue_des_envois(compte)
    noms = noms_des_lots(lots, langue=langue)
    if le is None:
        titre = "La fin de votre location est annulée"
        corps = f"Rien ne change pour : {noms}."
    else:
        titre = "La fin de votre location est enregistrée"
        jour = date_longue(le, langue)
        corps = f"Vous gardez vos accès jusqu'au {jour} inclus pour : {noms}."
    sonner(session, destinataire_id=compte.id, type="system", titre=titre, corps=corps, lien=LIEN)
    if taches is None or not compte.email:
        return
    taches.add_task(
        send_email,
        code="sortie_locataire",
        to=compte.email,
        context={
            "destinataire": {"prenom": compte.prenom, "nom": compte.nom},
            "lots": figee(noms_des_lots, lots),
            "date_sortie": selon_langue(date_longue, le) if le else "",
            "annulee": le is None,
        },
        destinataire_id=compte.id,
    )


__all__ = ["Sortie", "prevenir"]
