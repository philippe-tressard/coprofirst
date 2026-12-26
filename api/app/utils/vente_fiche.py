"""Les ventes d'un lot sur sa fiche, et les lots qu'une même vente peut emporter (#4129)."""

from __future__ import annotations

from sqlmodel import Session, col, select

from app.models.acces import Telecommande, Vigik
from app.models.copropriete import Lot
from app.models.core import UserLot, Utilisateur
from app.models.ventes import NatureEffet, RoleVente, Vente, VenteEffet, VentePartie
from app.schemas_ventes import AcheteurSansCompte, Coproprietaire, LotAVendre, VenteFiche
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.libelles_lot import nom_du_lot
from app.utils.messages_api import formuler, traduire
from app.utils.noms import nom_affiche
from app.utils.vente_acheteurs import acheteurs_sans_compte
from app.utils.vente_annulation import motif_de_refus
from app.utils.vente_apercu import SECTION, libelle_badge, nom_de
from app.utils.vente_avis import lots_de_la_vente
from app.utils.vente_information import texte_a_remettre
from app.utils.vente_liens import COPROPRIETAIRES, copies_presumees, liens_ouverts
from app.utils.ventes import CONFIE, ventes_en_vigueur


def lots_a_vendre(session: Session, lot: Lot, langue: str = LANGUE_PAR_DEFAUT) -> list[LotAVendre]:
    """Ce lot d'abord, puis les autres lots de ses copropriétaires inscrits."""
    du_lot = liens_ouverts(session, COPROPRIETAIRES, UserLot.lot_id == lot.id)
    copies = copies_presumees(du_lot)
    siens = {compte.id for lien, compte in du_lot if lien.id not in copies}
    leurs_lots = select(UserLot.lot_id).where(
        col(UserLot.user_id).in_(siens),
        col(UserLot.actif).is_(True),
        col(UserLot.type_lien).in_(COPROPRIETAIRES),
    )
    lignes = liens_ouverts(session, COPROPRIETAIRES, col(UserLot.lot_id).in_(leurs_lots))
    copies = copies_presumees(lignes)
    autres = session.exec(
        select(Lot)
        .where(col(Lot.id).in_({lien.lot_id for lien, _ in lignes} - {lot.id}))
        .order_by(Lot.numero)
    ).all()
    lots = {lot.id: lot} | {autre.id: autre for autre in autres}
    par_lot: dict[int, list[Coproprietaire]] = {i: [] for i in lots}
    for lien, compte in lignes:
        par_lot[lien.lot_id].append(
            Coproprietaire(compte_id=compte.id, nom=nom_de(compte), pour_autrui=lien.id in copies)
        )
    return [
        LotAVendre(id=i, nom_du_lot=nom_du_lot(lots[i], langue=langue), coproprietaires=qui)
        for i, qui in par_lot.items()
    ]


def _a_reprendre(session: Session, vente: Vente, langue: str) -> list[str]:
    """Les badges que le vendeur avait en main, tant que personne ne les a repris."""
    phrases = []
    for effet in session.exec(
        select(VenteEffet)
        .where(VenteEffet.vente_id == vente.id, VenteEffet.nature == NatureEffet.badge.value)
        .order_by(col(VenteEffet.id))
    ).all():
        cle, badge = (
            ("vigik", session.get(Vigik, effet.vigik_id))
            if effet.vigik_id
            else ("telecommande", session.get(Telecommande, effet.telecommande_id or 0))
        )
        vendeur = session.get(Utilisateur, effet.compte_id or 0)
        if badge is None or badge.modifie_le != vente.enregistree_le:
            continue
        if effet.avant == CONFIE:
            phrases.append(
                formuler(
                    "{badge}, en main d'une personne extérieure",
                    langue,
                    "ventes",
                    badge=libelle_badge(cle, badge, langue),
                )
            )
            continue
        if vendeur is None:
            continue
        phrases.append(
            formuler(
                "{badge}, en main de {nom}",
                langue,
                "ventes",
                badge=libelle_badge(cle, badge, langue),
                nom=nom_de(vendeur),
            )
        )
    return phrases


def _parties(session: Session, vente_id: int, role: RoleVente) -> list[str]:
    noms = []
    for partie, compte in session.exec(
        select(VentePartie, Utilisateur)
        .join(Utilisateur, col(Utilisateur.id) == VentePartie.compte_id, isouter=True)
        .where(VentePartie.vente_id == vente_id, VentePartie.role == role.value)
        .order_by(col(VentePartie.id))
    ).all():
        nom = nom_de(compte) if compte else nom_affiche(partie.prenom, partie.nom)
        if nom:
            noms.append(nom)
    return noms


def ventes_du_lot(
    session: Session, lot_id: int, langue: str = LANGUE_PAR_DEFAUT
) -> list[VenteFiche]:
    """Les ventes en vigueur, la plus récente d'abord. Une vente annulée n'a pas eu lieu."""
    fiches = []
    for vente in ventes_en_vigueur(session, lot_id):
        motif = motif_de_refus(session, vente)
        attendus = acheteurs_sans_compte(session, vente.id)
        fiches.append(
            VenteFiche(
                id=vente.id,
                date_vente=vente.date_vente,
                lots=[nom_du_lot(x, langue=langue) for x in lots_de_la_vente(session, vente.id)],
                vendeurs=_parties(session, vente.id, RoleVente.vendeur),
                acheteurs=_parties(session, vente.id, RoleVente.acheteur),
                a_reprendre=_a_reprendre(session, vente, langue),
                annulable=motif is None,
                motif=traduire(motif, langue, SECTION)[0] if motif else None,
                sans_compte=[
                    AcheteurSansCompte(
                        id=p.id,
                        nom=nom_affiche(p.prenom, p.nom),
                        nom_note=p.nom,
                        prenom_note=p.prenom,
                    )
                    for p in attendus
                ],
                a_remettre=texte_a_remettre(session, vente) if attendus else None,
            )
        )
    return fiches


__all__ = ["lots_a_vendre", "ventes_du_lot"]
