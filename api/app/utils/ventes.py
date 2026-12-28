"""La vente d'un lot : ce que l'application en lit, et ce qu'elle en efface (#4129).

Une vente enregistrée dit ce que le fichier du syndic ignore : le lot a changé de mains, même
si l'acheteur n'a pas de compte. Trois règles s'en servent :

- le nom du vendeur, dans une ligne importée, ne vaut plus (`utils/vente_depuis_fichier`) ;
- le nouveau bailleur ne lit pas l'historique du bail d'avant elle (`historique_bail`) ;
- l'acheteur noté sans compte est rattaché à ses lots à son inscription (`vente_acheteurs`).

Une vente annulée n'est lue nulle part.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import NamedTuple, Optional

from sqlalchemy import and_, delete, or_, update
from sqlmodel import Session, col, select

from app.models.core import StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.ventes import NatureEffet, RoleVente, Vente, VenteEffet, VenteLot, VentePartie
from app.utils.arrivee_declaree import vente_enregistree
from app.utils.lots_rattaches import lien_compte_lot, poser_titre
from app.utils.mes_batiments import invalider_cache
from app.utils.roles_du_statut import changer_statut
from app.utils.valeurs import valeur

#: Qui a vendu et qui a acheté — la durée des noms des tableaux importés.
CONSERVATION_VENTES_JOURS = 2 * 365
#: La purge (`purge_ventes`, chaque nuit) prend les ventes sept jours d'avance : « au plus tard
#: deux ans » reste vrai si des nuits manquent.
MARGE_PURGE_JOURS = 7


#: Le suffixe d'un lien gardé (`VenteEffet.avant`) qui ne valait déjà plus.
INACTIF = ":inactif"

#: `VenteEffet.avant` d'un badge qu'une personne extérieure avait en main.
CONFIE = "confié"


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


def parties_de(session: Session, vente_id: int) -> Sequence[VentePartie]:
    """Qui a vendu et qui a acheté. Vide : la vente a plus de deux ans."""
    return session.exec(select(VentePartie).where(VentePartie.vente_id == vente_id)).all()


def lu_depuis(
    session: Session, compte_id: Optional[int], lot_id: int
) -> tuple[Optional[datetime], Optional[datetime]]:
    """Ce que ce copropriétaire lit de l'histoire du lot : `(rien avant, les siens seuls avant)`.

    Rien d'avant la dernière vente, sauf pour qui était DÉJÀ copropriétaire ce jour-là : celui qui
    garde sa part, ou qui rachète celle de l'autre. D'avant une vente de plus de deux ans, qui ne
    dit plus qui est entré, ses propres gestes seulement.
    """
    lien = lien_compte_lot(session, compte_id, lot_id) if compte_id else None
    rien, siens = None, None
    for vente in ventes_en_vigueur(session, lot_id):  # la plus récente d'abord
        if vente.dernier_lien is None:
            siens = siens or vente.enregistree_le
        elif rien is None and not _etait_la(session, lien, vente):
            rien = vente.enregistree_le
    return rien, siens


def _etait_la(session: Session, lien: Optional[UserLot], vente: Vente) -> bool:
    """Ce lien est d'avant la vente, et ce n'est pas elle qui en a fait un copropriétaire."""
    if lien is None or lien.id > vente.dernier_lien:
        return False
    achat = session.exec(
        select(VenteEffet).where(
            VenteEffet.vente_id == vente.id,
            VenteEffet.nature == NatureEffet.lien_acheteur.value,
            VenteEffet.lien_id == lien.id,
        )
    ).first()
    return achat is None or achat.avant in (TypeLien.propriétaire.value, TypeLien.bailleur.value)


def sorti_par_une_vente(session: Session, compte_id: int, lot_id: int) -> bool:
    """Ce compte n'a plus de lien actif avec ce lot, vendu depuis : une ligne importée ne le remet
    pas en possession d'un badge.

    Son lien éteint le dit, même quand la vente ne sait plus qui a vendu (deux ans). Ce lien
    supprimé, la vente le dit encore. Jamais vu sur ce lot, il n'en est pas sorti.
    """
    lien = lien_compte_lot(session, compte_id, lot_id)
    if lien:
        return not lien.actif and derniere_vente(session, lot_id) is not None
    a_vendu = select(VentePartie.vente_id).where(
        VentePartie.compte_id == compte_id, VentePartie.role == RoleVente.vendeur.value
    )
    #  Le lien d'un gestionnaire, éteint par la vente puis supprimé : l'effet garde son compte.
    eteint = select(VenteEffet.vente_id).where(
        VenteEffet.compte_id == compte_id,
        VenteEffet.nature == NatureEffet.lien_vendeur.value,
        col(VenteEffet.lien_id).is_(None),
    )
    en_cause = {*session.exec(a_vendu), *session.exec(eteint)}
    return any(vente.id in en_cause for vente in ventes_en_vigueur(session, lot_id))


def tenu_d_une_vente(session: Session, lien: UserLot) -> bool:
    """Ce lien vient d'une vente du lot, non annulée : l'acheteur, ou le vendeur — son agence, son
    aidant — resté locataire. D'une vente de plus de deux ans, qui ne dit plus qui, on le suppose.
    """
    ventes = ventes_en_vigueur(session, lien.lot_id)
    if any(vente.dernier_lien is None for vente in ventes):
        return True
    if valeur(lien.type_lien) == TypeLien.locataire.value:
        origine = and_(
            VenteEffet.nature == NatureEffet.lien_vendeur.value,
            VenteEffet.lien_id == lien.id,
            VenteEffet.apres == TypeLien.locataire.value,
        )
    else:
        #  Par son compte : un titre corrigé depuis refait le lien.
        origine = VenteEffet.nature == NatureEffet.lien_acheteur.value
    effet = select(VenteEffet.id).where(
        col(VenteEffet.vente_id).in_([vente.id for vente in ventes]),
        VenteEffet.compte_id == lien.user_id,
        origine,
    )
    return session.exec(effet).first() is not None


def changer_de_profil(
    session: Session, compte: Utilisateur, statut: StatutUtilisateur, vente_id: int, acteur_id: int
) -> None:
    """Le profil que la vente donne à ce compte. Celui d'avant est gardé, rôles compris, pour
    l'annulation. Ne committe pas."""
    session.add(
        VenteEffet(
            vente_id=vente_id,
            nature=NatureEffet.compte.value,
            compte_id=compte.id,
            avant=valeur(compte.statut),
            apres=statut.value,
            roles_avant=compte.roles_json,
        )
    )
    changer_statut(compte, statut, acteur_id=acteur_id)
    session.add(compte)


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
    tenu_de = lien.delegation_id
    poser_titre(lien, nature)
    session.add(lien)
    session.flush()
    vente_enregistree(session, compte.id, lot_id)
    session.add(
        VenteEffet(
            vente_id=vente_id,
            nature=NatureEffet.lien_acheteur.value,
            lien_id=lien.id,
            compte_id=compte.id,
            avant=avant,
            apres=nature.value,
            delegation_id=tenu_de,
        )
    )
    invalider_cache(compte.id)


def _oublier_les_liens_d_aidant(session: Session, anciennes) -> None:
    """Le lien éteint d'un aidant ne servait qu'à l'annulation : il part avec elle. Celui du
    vendeur et de son gestionnaire reste jusqu'à la suppression de leur compte, comme annoncé."""
    a_vendu = select(VentePartie.id).where(
        VentePartie.vente_id == VenteEffet.vente_id,
        VentePartie.compte_id == VenteEffet.compte_id,
        VentePartie.role == RoleVente.vendeur.value,
    )
    eteints = select(VenteEffet.lien_id).where(
        col(VenteEffet.vente_id).in_(anciennes),
        VenteEffet.nature == NatureEffet.lien_vendeur.value,
        col(VenteEffet.lien_id).is_not(None),
        ~a_vendu.exists(),
    )
    aidants = select(Utilisateur.id).where(Utilisateur.statut == StatutUtilisateur.aidant)
    session.execute(
        delete(UserLot).where(
            col(UserLot.id).in_(eteints),
            col(UserLot.actif).is_(False),
            col(UserLot.user_id).in_(aidants),
        )
    )


def purger_ventes(session: Session, maintenant: datetime) -> int:
    """Avant deux ans révolus, plus personne n'est lié à la vente : restent sa date et ses lots.
    Ce qu'elle avait changé s'efface avec, notes du vendeur comprises : elle ne s'annule plus.

    Une vente annulée part entière. Rend le nombre de lignes effacées. Ne committe pas."""
    limite = maintenant - timedelta(days=CONSERVATION_VENTES_JOURS - MARGE_PURGE_JOURS)
    anciennes = select(Vente.id).where(col(Vente.enregistree_le) < limite)
    annulees = anciennes.where(col(Vente.annulee_le).is_not(None))
    _oublier_les_liens_d_aidant(session, anciennes)
    session.execute(delete(VenteEffet).where(col(VenteEffet.vente_id).in_(anciennes)))
    parties = session.execute(
        delete(VentePartie).where(col(VentePartie.vente_id).in_(anciennes))
    ).rowcount
    session.execute(delete(VenteLot).where(col(VenteLot.vente_id).in_(annulees)))
    parties += session.execute(delete(Vente).where(col(Vente.id).in_(annulees))).rowcount
    session.execute(
        update(Vente)
        .where(
            col(Vente.enregistree_le) < limite,
            or_(col(Vente.enregistree_par_id).is_not(None), col(Vente.dernier_lien).is_not(None)),
        )
        .values(enregistree_par_id=None, dernier_lien=None)
    )
    return parties


__all__ = [
    "CONFIE",
    "CONSERVATION_VENTES_JOURS",
    "DerniereVente",
    "INACTIF",
    "Identite",
    "MARGE_PURGE_JOURS",
    "changer_de_profil",
    "dernieres_ventes",
    "lu_depuis",
    "derniere_vente",
    "poser_lien_coproprietaire",
    "parties_de",
    "purger_ventes",
    "sorti_par_une_vente",
    "tenu_d_une_vente",
    "ventes_en_vigueur",
    "ventes_par_lot",
]
