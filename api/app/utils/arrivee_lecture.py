"""Ce que la personne et le conseil lisent d'une arrivée déclarée (#4130)."""

from __future__ import annotations

import hashlib

from sqlmodel import Session, select

from app.models.core import Lot, Utilisateur
from app.schemas_arrivee import ArriveeDuConseil, ArriveeLue, BienATraiter, BienLu, LotSuggere
from app.utils.arrivee_declaree import (
    DEMARCHE_ENVOYEE,
    a_deja_un_lot,
    arrivee_de,
    biens_de,
    designe,
)
from app.utils.arrivee_societe import proposer
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.libelles_lot import nom_du_lot

_REPONSES = (
    "emmenage",
    "achat",
    "date_arrivee",
    "ancien_coproprietaire",
    "achat_a_plusieurs",
    "nom_interphone",
)


def _reponses(session: Session, compte: Utilisateur, arrivee) -> dict:
    return {
        "renseignee": arrivee is not None,
        "traitee": bool(arrivee and arrivee.traitee_le),
        "societe": compte.societe or None,
        "ancien_inutile": a_deja_un_lot(session, compte.id),
        "interphone_inutile": compte.demarche_arrivant == DEMARCHE_ENVOYEE,
        **{c: getattr(arrivee, c, None) for c in _REPONSES},
    }


def _bien(bien) -> dict:
    return {
        "id": bien.id,
        "nature": bien.nature,
        "numero": bien.numero,
        "traite": bien.traite_le is not None,
    }


def version_de(session: Session, compte_id: int) -> str:
    """L'empreinte de ce qui est enregistré : le conseil la renvoie avec ce qu'il complète."""
    if (arrivee := arrivee_de(session, compte_id)) is None:
        return ""
    biens = [(b.nature, b.numero, b.traite_le) for b in biens_de(session, arrivee)]
    dit = [getattr(arrivee, c) for c in (*_REPONSES, "donnee_le", "traitee_le")]
    return hashlib.sha256(repr((dit, biens)).encode()).hexdigest()


def lire_la_mienne(session: Session, compte: Utilisateur) -> ArriveeLue:
    arrivee = arrivee_de(session, compte.id)
    biens = biens_de(session, arrivee) if arrivee else []
    return ArriveeLue(
        **_reponses(session, compte, arrivee), biens=[BienLu(**_bien(b)) for b in biens]
    )


def lire_pour_le_conseil(
    session: Session, compte: Utilisateur, langue: str = LANGUE_PAR_DEFAUT
) -> ArriveeDuConseil:
    """Avec les lots que chaque bien désigne, et les lignes du fichier au nom de la société."""
    arrivee = arrivee_de(session, compte.id)
    biens = biens_de(session, arrivee) if arrivee else []
    lots = session.exec(select(Lot)).all() if any(b.numero for b in biens) else []
    return ArriveeDuConseil(
        **_reponses(session, compte, arrivee),
        version=version_de(session, compte.id),
        biens=[
            BienATraiter(
                **_bien(b),
                lots=[
                    LotSuggere(id=lot.id, nom_du_lot=nom_du_lot(lot, langue=langue))
                    for lot in lots
                    if designe(b, lot)
                ],
            )
            for b in biens
        ],
        lignes_de_la_societe=proposer(session, compte),
    )


__all__ = ["lire_la_mienne", "lire_pour_le_conseil", "version_de"]
