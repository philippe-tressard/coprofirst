"""Qui apprend la vente, et son annulation : la cloche et UN courriel par personne (#4129).

Le vendeur, l'acheteur et le locataire, s'ils ont un compte. La demande de badge refusée avec la
vente n'a pas de courriel à elle : celui-ci le dit. Personne sans compte ne reçoit rien.
"""

from __future__ import annotations

from fastapi import BackgroundTasks
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import Lot
from app.models.core import TypeLien, UserLot, Utilisateur
from app.models.ventes import RoleVente, Vente, VenteLot, VentePartie
from app.schemas_ventes import Devenir
from app.utils.cloche import sonner_systeme
from app.utils.dates_fr import date_longue
from app.utils.email.langue_envoi import selon_langue
from app.utils.langue import LANGUE_PAR_DEFAUT, langue_des_envois
from app.utils.libelles_lot import nom_du_lot
from app.utils.types_acces import libelle_type_acces
from app.utils.vente_preparation import Plan

VENDEUR, ACHETEUR, LOCATAIRE = "vendeur", "acheteur", "locataire"
#: Le vendeur resté dans le lot.
VENDEUR_LOCATAIRE = "vendeur_locataire"
LIEN = "/mon-lot"


def _locataires(session: Session, lot_ids: list[int]) -> set[int]:
    """Les comptes qui louent un de ces lots, avec ou sans bail enregistré."""
    par_bail = session.exec(
        select(LocationBail.locataire_id).where(
            col(LocationBail.lot_id).in_(lot_ids), LocationBail.statut != StatutBail.termine
        )
    ).all()
    par_lien = session.exec(
        select(UserLot.user_id).where(
            col(UserLot.lot_id).in_(lot_ids),
            UserLot.type_lien == TypeLien.locataire,
            col(UserLot.actif).is_(True),
        )
    ).all()
    return {i for i in (*par_bail, *par_lien) if i is not None}


def _une_fois(
    session: Session, vendeurs: dict[int, str], acheteurs: list[int], lot_ids: list[int]
) -> list[tuple[Utilisateur, str]]:
    roles = dict(vendeurs)
    for i in acheteurs:
        roles.setdefault(i, ACHETEUR)
    for i in sorted(_locataires(session, lot_ids)):
        roles.setdefault(i, LOCATAIRE)
    comptes = {i: session.get(Utilisateur, i) for i in roles}
    return [(c, roles[i]) for i, c in comptes.items() if c is not None and c.actif]


def destinataires(session: Session, plan: Plan) -> list[tuple[Utilisateur, str]]:
    """Qui la vente prévient, et à quel titre — une fois par personne."""
    vendeurs = {
        v.compte.id: VENDEUR_LOCATAIRE if v.devenir == Devenir.locataire else VENDEUR
        for v in plan.vendeurs
    }
    acheteurs = [c.id for _, c in plan.acheteurs if c]
    return _une_fois(session, vendeurs, acheteurs, plan.lot_ids)


def destinataires_de_l_annulation(session: Session, vente: Vente) -> list[tuple[Utilisateur, str]]:
    """Les mêmes, relus de la vente : à lire AVANT de l'annuler, le locataire compris."""
    parties = session.exec(select(VentePartie).where(VentePartie.vente_id == vente.id)).all()
    comptes = {
        role: [p.compte_id for p in parties if p.role == role.value and p.compte_id is not None]
        for role in RoleVente
    }
    lots = session.exec(select(VenteLot.lot_id).where(VenteLot.vente_id == vente.id)).all()
    vendeurs = dict.fromkeys(comptes[RoleVente.vendeur], VENDEUR)
    return _une_fois(session, vendeurs, comptes[RoleVente.acheteur], list(lots))


def lots_de_la_vente(session: Session, vente_id: int) -> list[Lot]:
    return list(
        session.exec(
            select(Lot)
            .join(VenteLot, col(VenteLot.lot_id) == Lot.id)
            .where(VenteLot.vente_id == vente_id)
            .order_by(Lot.numero)
        ).all()
    )


def _noms(lots: list[Lot], langue: str = LANGUE_PAR_DEFAUT) -> str:
    return ", ".join(nom_du_lot(lot, langue=langue) for lot in lots)


def _badges(badges: list[tuple[str, str]], langue: str = LANGUE_PAR_DEFAUT) -> str:
    return ", ".join(f"{libelle_type_acces(cle, langue=langue)} {code}" for cle, code in badges)


def _ecrire(taches: BackgroundTasks, vente: Vente, lots: list[Lot], compte, role, **suite) -> None:
    from app.utils.email import send_email

    if not compte.email:
        return
    taches.add_task(
        send_email,
        code="vente_lot",
        to=compte.email,
        context={
            "destinataire": {"prenom": compte.prenom, "nom": compte.nom},
            "role": role,
            "lots": selon_langue(_noms, lots),
            "date_vente": selon_langue(date_longue, vente.date_vente),
            "annulee": suite.get("annulee", False),
            "a_rendre": suite.get("a_rendre", ""),
            "demande_refusee": suite.get("demande_refusee", False),
        },
        destinataire_id=compte.id,
    )


def annoncer_la_vente(session: Session, taches: BackgroundTasks, vente: Vente, plan: Plan) -> None:
    """À appeler avant le commit : la cloche s'écrit avec la vente, le courriel part après."""
    for compte, role in destinataires(session, plan):
        lots = _noms(plan.lots, langue=langue_des_envois(compte))
        if role == ACHETEUR:
            corps = f"Vous êtes le nouveau copropriétaire de : {lots}."
        elif role == LOCATAIRE:
            corps = f"Votre bailleur a changé. Rien d'autre ne change pour : {lots}."
        elif role == VENDEUR_LOCATAIRE:
            corps = f"Vous n'êtes plus copropriétaire, et restez locataire de : {lots}."
        else:
            corps = f"Vous n'êtes plus copropriétaire de : {lots}."
        sonner_systeme(
            session,
            "vente",
            destinataire_id=compte.id,
            type="system",
            titre="Un lot a été vendu",
            corps=corps,
            lien=LIEN,
        )
        siens = [(cle, o.code) for cle, o, v in plan.rendus if v.id == compte.id]
        _ecrire(
            taches,
            vente,
            plan.lots,
            compte,
            role,
            a_rendre=selon_langue(_badges, siens) if siens else "",
            demande_refusee=any(c.user_id == compte.id for c in plan.commandes),
        )


def annoncer_l_annulation(session: Session, taches: BackgroundTasks, vente: Vente, qui) -> None:
    lots = lots_de_la_vente(session, vente.id)
    for compte, role in qui:
        noms = _noms(lots, langue=langue_des_envois(compte))
        sonner_systeme(
            session,
            "vente",
            destinataire_id=compte.id,
            type="system",
            titre="La vente d'un lot est annulée",
            corps=f"Le conseil syndical a annulé la vente enregistrée pour : {noms}.",
            lien=LIEN,
        )
        _ecrire(taches, vente, lots, compte, role, annulee=True)


__all__ = [
    "annoncer_l_annulation",
    "annoncer_la_vente",
    "destinataires",
    "destinataires_de_l_annulation",
    "lots_de_la_vente",
]
