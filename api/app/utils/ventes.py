"""La vente d'un lot : ce que l'application en lit, et ce qu'elle en efface (#4129).

Une vente enregistrée dit ce que le fichier du syndic ignore : le lot a changé de mains, même
si l'acheteur n'a pas de compte. Trois règles s'en servent :

- le nom du vendeur, dans une ligne importée, ne vaut plus (`utils/vente_depuis_fichier`) ;
- le nouveau bailleur ne lit pas l'historique du bail d'avant elle (`historique_bail`) ;
- l'acheteur noté sans compte est rattaché à ses lots à son inscription (`rattacher_acheteurs`).

Une vente annulée n'est lue nulle part.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import NamedTuple, Optional

from sqlalchemy import delete, update
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, NatureGeste, StatutBail
from app.models.core import StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.ventes import NatureEffet, RoleVente, Vente, VenteEffet, VenteLot, VentePartie
from app.utils.comptes import est_compte_technique
from app.utils.historique_bail import tracer
from app.utils.journal_securite import journaliser_securite
from app.utils.lots_rattaches import lien_compte_lot
from app.utils.mes_batiments import invalider_cache
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.valeurs import valeur

#: Qui a vendu et qui a acheté — la durée des noms des tableaux importés.
CONSERVATION_VENTES_JOURS = 2 * 365


#: Le suffixe d'un lien gardé (`VenteEffet.avant`) qui ne valait déjà plus.
INACTIF = ":inactif"


class Identite(NamedTuple):
    """Un nom à comparer à celui d'un fichier, qu'il ait un compte ou non."""

    nom: Optional[str]
    prenom: Optional[str]
    societe: Optional[str] = None


@dataclass
class DerniereVente:
    enregistree_le: datetime
    acheteurs: list[Identite] = field(default_factory=list)
    vendeurs: list[Identite] = field(default_factory=list)


def dernieres_ventes(session: Session) -> dict[int, DerniereVente]:
    """`{lot: sa dernière vente}`, lues une fois pour tous les lots."""
    par_lot: dict[int, int] = {}
    ventes: dict[int, DerniereVente] = {}
    for lot_id, vente in session.exec(
        select(VenteLot.lot_id, Vente)
        .join(Vente, col(Vente.id) == VenteLot.vente_id)
        .where(col(Vente.annulee_le).is_(None))
        .order_by(col(Vente.enregistree_le), col(Vente.id))
    ).all():
        par_lot[lot_id] = vente.id
        ventes.setdefault(vente.id, DerniereVente(vente.enregistree_le))
    if not ventes:
        return {}
    for partie, compte in session.exec(
        select(VentePartie, Utilisateur)
        .outerjoin(Utilisateur, col(Utilisateur.id) == VentePartie.compte_id)
        .where(col(VentePartie.vente_id).in_(ventes))
    ).all():
        qui = (
            Identite(compte.nom, compte.prenom, compte.societe)
            if compte
            else Identite(partie.nom, partie.prenom)
        )
        vente = ventes[partie.vente_id]
        (vente.vendeurs if partie.role == RoleVente.vendeur else vente.acheteurs).append(qui)
    return {lot_id: ventes[vente_id] for lot_id, vente_id in par_lot.items()}


def ventes_par_lot(session: Session, lot_ids: Iterable[int]) -> dict[int, list[datetime]]:
    """`{lot: l'instant où chacune de ses ventes a été enregistrée}`, la plus ancienne d'abord."""
    ids = set(lot_ids)
    par_lot: dict[int, list[datetime]] = {i: [] for i in ids}
    for lot_id, le in session.exec(
        select(VenteLot.lot_id, Vente.enregistree_le)
        .join(Vente, col(Vente.id) == VenteLot.vente_id)
        .where(col(VenteLot.lot_id).in_(ids), col(Vente.annulee_le).is_(None))
        .order_by(col(Vente.enregistree_le))
    ).all():
        par_lot[lot_id].append(le)
    return par_lot


def ventes_en_vigueur(session: Session, lot_id: int) -> list[Vente]:
    """Les ventes de ce lot, la dernière enregistrée d'abord. Annulée, elle n'a pas eu lieu."""
    return list(
        session.exec(
            select(Vente)
            .join(VenteLot, col(VenteLot.vente_id) == Vente.id)
            .where(VenteLot.lot_id == lot_id, col(Vente.annulee_le).is_(None))
            .order_by(col(Vente.enregistree_le).desc(), col(Vente.id).desc())
        ).all()
    )


def derniere_vente(session: Session, lot_id: int) -> Optional[Vente]:
    """La dernière vente de ce lot, ou `None`."""
    return next(iter(ventes_en_vigueur(session, lot_id)), None)


def a_vendu(session: Session, compte_id: int, lot_id: int) -> bool:
    """Ce compte a vendu ce lot et n'y a plus aucun lien : une ligne importée avant la vente ne
    le remet pas en possession d'un badge."""
    lien = lien_compte_lot(session, compte_id, lot_id)
    if lien and lien.actif:
        return False
    return (
        session.exec(
            select(VentePartie.id)
            .join(Vente, col(Vente.id) == VentePartie.vente_id)
            .join(VenteLot, col(VenteLot.vente_id) == Vente.id)
            .where(
                VenteLot.lot_id == lot_id,
                VentePartie.compte_id == compte_id,
                VentePartie.role == RoleVente.vendeur.value,
                col(Vente.annulee_le).is_(None),
            )
        ).first()
        is not None
    )


def poser_lien_coproprietaire(
    session: Session, compte: Utilisateur, lot_id: int, vente_id: int
) -> None:
    """Cette vente fait de ce compte un copropriétaire de ce lot. Le locataire qui achète le
    devient aussi : un seul lien par compte et par lot. Le lien d'avant est gardé, pour
    l'annulation. Ne committe pas."""
    nature = (
        TypeLien.bailleur
        if compte.statut == StatutUtilisateur.copropriétaire_bailleur
        else TypeLien.propriétaire
    )
    lien = lien_compte_lot(session, compte.id, lot_id)
    avant = f"{valeur(lien.type_lien)}{'' if lien.actif else INACTIF}" if lien else None
    lien = lien or UserLot(user_id=compte.id, lot_id=lot_id)
    lien.type_lien, lien.actif = nature, True
    session.add(lien)
    session.flush()
    session.add(
        VenteEffet(
            vente_id=vente_id,
            nature=NatureEffet.lien_acheteur.value,
            user_lot_id=lien.id,
            compte_id=compte.id,
            avant=avant,
            apres=nature.value,
        )
    )
    invalider_cache(compte.id)


def _est_l_acheteur(compte: Utilisateur, partie: VentePartie, vente: Vente) -> bool:
    """Le lien ouvre des accès : il faut le nom ET le prénom, et un compte créé APRÈS la vente.

    Un compte d'avant était là quand le conseil a noté « sans compte » : c'est un homonyme. Une
    société, déclarée librement à l'inscription, se rattache par le conseil (#4130).
    """
    nom, prenom = _cle_de_nom(partie.nom), _cle_de_nom(partie.prenom)
    return bool(
        nom
        and prenom
        and compte.cree_le > vente.enregistree_le
        and (nom, prenom) == (_cle_de_nom(compte.nom), _cle_de_nom(compte.prenom))
    )


def _reprendre_les_baux(session: Session, bailleur_id: int, lot_ids: list[int]) -> None:
    """Le conseil l'a désigné parmi plusieurs acheteurs : `adopter_baux_sans_bailleur` n'aurait
    choisi personne."""
    for bail in session.exec(
        select(LocationBail).where(
            col(LocationBail.lot_id).in_(lot_ids),
            col(LocationBail.bailleur_id).is_(None),
            LocationBail.statut != StatutBail.termine,
        )
    ).all():
        bail.bailleur_id = bailleur_id
        session.add(bail)
        tracer(session, bail, NatureGeste.bailleur_inscrit, bailleur_id)


def rattacher_acheteurs(session: Session) -> int:
    """L'acheteur noté sans compte, inscrit depuis, reçoit ses lots ; son nom s'efface.

    Deux comptes au même nom : personne n'est choisi, le conseil rattache. Un balayage, rejouable
    sans effet. Rend le nombre d'acheteurs rattachés. Ne committe pas.
    """
    attendus = session.exec(
        select(VentePartie, Vente)
        .join(Vente, col(Vente.id) == VentePartie.vente_id)
        .where(
            VentePartie.role == RoleVente.acheteur.value,
            col(VentePartie.compte_id).is_(None),
            col(VentePartie.nom).is_not(None),
            col(Vente.annulee_le).is_(None),
        )
    ).all()
    if not attendus:
        return 0
    ouverts = [
        c
        for c in session.exec(select(Utilisateur).where(col(Utilisateur.actif).is_(True))).all()
        if not est_compte_technique(c)
    ]
    rattaches = 0
    for partie, vente in attendus:
        candidats = [c for c in ouverts if _est_l_acheteur(c, partie, vente)]
        if len(candidats) != 1:
            continue
        (acheteur,) = candidats
        lots = session.exec(
            select(VenteLot.lot_id).where(VenteLot.vente_id == partie.vente_id)
        ).all()
        #  Revendu depuis : ce n'est plus son lot.
        siens = [i for i in lots if derniere_vente(session, i).id == partie.vente_id]
        for lot_id in siens:
            poser_lien_coproprietaire(session, acheteur, lot_id, partie.vente_id)
        if partie.bailleur:
            _reprendre_les_baux(session, acheteur.id, siens)
        partie.compte_id, partie.nom, partie.prenom = acheteur.id, None, None
        session.add(partie)
        #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
        journaliser_securite(
            "acheteur_rattache",
            cible_id=acheteur.id,
            detail=f"vente {partie.vente_id} lots " + ",".join(str(i) for i in lots),
        )
        rattaches += 1
    return rattaches


def purger_ventes(session: Session, maintenant: datetime) -> int:
    """Au bout de deux ans, plus personne n'est lié à la vente : restent sa date et ses lots.
    Ce qu'elle avait changé s'efface avec, notes du vendeur comprises : elle ne s'annule plus.

    Une vente annulée part entière. Rend le nombre de lignes effacées. Ne committe pas."""
    limite = maintenant - timedelta(days=CONSERVATION_VENTES_JOURS)
    anciennes = select(Vente.id).where(col(Vente.enregistree_le) < limite)
    annulees = anciennes.where(col(Vente.annulee_le).is_not(None))
    session.execute(delete(VenteEffet).where(col(VenteEffet.vente_id).in_(anciennes)))
    parties = session.execute(
        delete(VentePartie).where(col(VentePartie.vente_id).in_(anciennes))
    ).rowcount
    session.execute(delete(VenteLot).where(col(VenteLot.vente_id).in_(annulees)))
    parties += session.execute(delete(Vente).where(col(Vente.id).in_(annulees))).rowcount
    session.execute(
        update(Vente)
        .where(col(Vente.enregistree_le) < limite, col(Vente.enregistree_par_id).is_not(None))
        .values(enregistree_par_id=None)
    )
    return parties


__all__ = [
    "CONSERVATION_VENTES_JOURS",
    "DerniereVente",
    "INACTIF",
    "Identite",
    "a_vendu",
    "dernieres_ventes",
    "derniere_vente",
    "poser_lien_coproprietaire",
    "purger_ventes",
    "rattacher_acheteurs",
    "ventes_en_vigueur",
    "ventes_par_lot",
]
