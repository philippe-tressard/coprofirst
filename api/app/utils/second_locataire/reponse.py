"""Ce que donne la réponse d'un locataire dans « Mes lots », lot par lot (#4482).

Il dit louer un logement, une cave, une place ; l'un d'eux a déjà un locataire, ou en attend un.
Chaque lot se juge sur les siens (`accord.qui_fait_attendre`) :

- **le logement attend le conseil** : toute la réponse attend. « Même foyer » les donne ensemble, et
  la cave d'un logement où il n'habite peut-être pas n'est pas à lui ;
- **sinon**, le libre se donne tout de suite, badges compris, et seuls la cave ou la place déjà
  loués, ou promis, attendent. L'alerte ne nomme qu'eux.

Le fichier des lots, lui, ne donne rien d'office tant qu'un seul lot est pris
(`rattachement_locataire.lots_d_office`) : personne n'a dit que cette cave était la sienne.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel
from sqlmodel import Session

from app.models.copropriete import Lot, NatureLot
from app.models.core import Utilisateur
from app.utils.designation_lot import nature_du_lot
from app.utils.libelles_lot import nom_du_lot
from app.utils.locataire_du_bail import baux_saisis_pour
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.rattachement_bailleur import demander_confirmation
from app.utils.rattachement_locataire import rattacher_lots_declares
from app.utils.second_locataire.accord import qui_fait_attendre


class ReponseLocation(BaseModel):
    """Ce que l'écran dit d'une réponse : le nom des lots, dans la langue du lecteur. Chaque lot
    demandé est dans une liste, et une seule."""

    #: Ceux qu'il a maintenant.
    rattaches: list[str]
    #: Ceux où son bail attend le départ du précédent : il les aura à son jour d'entrée.
    a_l_entree: list[str]
    #: Ceux que le conseil syndical doit confirmer.
    en_attente: list[str]


@dataclass(frozen=True)
class Reponse:
    """Ce que sa réponse a donné."""

    lots: list[Lot]
    rattaches: list[Lot]
    a_l_entree: list[Lot]
    #: Ceux qui attendent le conseil, et parmi eux ceux qu'un autre loue déjà, ou attend.
    attendent: list[Lot]
    pris: list[Lot]

    @property
    def tout_attend(self) -> bool:
        return len(self.attendent) == len(self.lots)

    def servie(self, langue: str) -> ReponseLocation:
        return ReponseLocation(
            rattaches=[nom_du_lot(lot, langue) for lot in self.rattaches],
            a_l_entree=[nom_du_lot(lot, langue) for lot in self.a_l_entree],
            en_attente=[nom_du_lot(lot, langue) for lot in self.attendent],
        )


def repondre(session: Session, user: Utilisateur, lots: list[Lot]) -> Reponse:
    """Donne ce qui est libre, et demande le reste au conseil. Ces lots lui sont déjà proposés
    (`auth/appartenance.exiger_lots_proposes_au_locataire`). Ne committe pas."""
    ids = [lot.id for lot in lots]
    #  Ses baux se cherchent sur toute la réponse, avant d'en rien donner : sur une partie, celui
    #  d'un parent passerait pour le sien.
    saisis = baux_saisis_pour(session, user, ids, elle_repond=True)
    par_lot = qui_fait_attendre(session, user, ids, saisis)
    pris = [lot for lot in lots if lot.id in par_lot]
    loge = any(nature_du_lot(lot) == NatureLot.logement for lot in pris)
    attendent = lots if loge else pris
    if libres := [lot for lot in lots if lot not in attendent]:
        rattacher_lots_declares(user, libres, session, saisis=saisis)
        session.flush()
    if attendent:
        demander_confirmation(session, user, attendent, par_lot)
    siens = {lien.lot_id for lien in liens_actifs_de(session, user.id)}
    return Reponse(
        lots,
        rattaches=[lot for lot in libres if lot.id in siens],
        a_l_entree=[lot for lot in libres if lot.id not in siens],
        attendent=attendent,
        pris=pris,
    )


__all__ = ["Reponse", "ReponseLocation", "repondre"]
