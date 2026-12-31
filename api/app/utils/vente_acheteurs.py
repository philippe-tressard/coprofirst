"""L'acheteur que le conseil a noté par son nom, faute de compte (#4129).

Le site le rattache seul quand il n'y a aucun doute (`rattacher_acheteurs`) ; sinon le conseil dit
quel compte est le sien (`confirmer_l_acheteur`). Dans les deux cas le nom s'efface : il n'a plus
d'usage.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, NatureGeste, StatutBail
from app.models.core import StatutUtilisateur, Utilisateur
from app.models.ventes import RoleVente, Vente, VenteLot, VentePartie
from app.utils.comptes import est_compte_technique
from app.utils.demandes_acces.demandeurs import rejoindre_le_proprietaire
from app.utils.historique_bail import tracer
from app.utils.journal_securite import journaliser_securite
from app.utils.nom_valide import cle_de
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.recuperer import present_ou_404
from app.utils.vente_preparation import ACHETEUR_LOCATAIRE, compte_refuse
from app.utils.ventes import changer_de_profil, derniere_vente, poser_lien_coproprietaire


def _est_l_acheteur(compte: Utilisateur, partie: VentePartie, vente: Vente) -> bool:
    """Le lien ouvre des accès : il faut le nom ET le prénom, et un compte créé APRÈS la vente.

    Un compte d'avant était là quand le conseil a noté « sans compte » : c'est un homonyme. Une
    société, déclarée librement à l'inscription, se rattache par le conseil (#4130).
    """
    nom, prenom = _cle_de_nom(partie.nom), _cle_de_nom(partie.prenom)
    return bool(
        nom and prenom and compte.cree_le > vente.enregistree_le and (nom, prenom) == cle_de(compte)
    )


def _reprendre_les_baux(
    session: Session, bailleur_id: int, lot_ids: list[int], acteur_id: int
) -> None:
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
        tracer(session, bail, NatureGeste.bailleur_inscrit, acteur_id)


def _lots_encore_siens(session: Session, vente_id: int) -> list[int]:
    """Les lots de cette vente, sauf ceux qui ont été revendus depuis."""
    lots = session.exec(select(VenteLot.lot_id).where(VenteLot.vente_id == vente_id)).all()
    return [i for i in lots if derniere_vente(session, i).id == vente_id]


def _donner_les_lots(
    session: Session, partie: VentePartie, acheteur: Utilisateur, acteur_id: Optional[int] = None
) -> None:
    """Ce compte est l'acheteur noté : il reçoit ses lots et ses baux, et le nom s'efface.
    `acteur_id` : qui l'a confirmé, ou personne quand le site l'a reconnu seul."""
    lots = _lots_encore_siens(session, partie.vente_id)
    for lot_id in lots:
        poser_lien_coproprietaire(session, acheteur, lot_id, partie.vente_id)
    if partie.bailleur:
        _reprendre_les_baux(session, acheteur.id, lots, acteur_id or acheteur.id)
    partie.compte_id, partie.nom, partie.prenom = acheteur.id, None, None
    session.add(partie)
    #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
    journaliser_securite(
        "acheteur_rattache",
        acteur_id=acteur_id,
        cible_id=acheteur.id,
        detail=f"vente {partie.vente_id} lots " + ",".join(str(i) for i in lots),
    )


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
        _donner_les_lots(session, partie, candidats[0])
        rattaches += 1
    return rattaches


def acheteurs_sans_compte(session: Session, vente_id: int) -> list[VentePartie]:
    """Les acheteurs notés par leur nom, que rien n'a encore rapprochés d'un compte."""
    return list(
        session.exec(
            select(VentePartie)
            .where(
                VentePartie.vente_id == vente_id,
                VentePartie.role == RoleVente.acheteur.value,
                col(VentePartie.compte_id).is_(None),
                col(VentePartie.nom).is_not(None),
            )
            .order_by(col(VentePartie.id))
        ).all()
    )


def _deja_dans_la_vente(session: Session, vente: Vente, compte: Utilisateur) -> bool:
    ici = (VentePartie.vente_id == vente.id, VentePartie.compte_id == compte.id)
    return session.exec(select(VentePartie.id).where(*ici)).first() is not None


def _locataire_en_place(session: Session, vente: Vente, compte: Utilisateur) -> bool:
    bail = select(LocationBail.id).where(
        col(LocationBail.lot_id).in_(_lots_encore_siens(session, vente.id)),
        LocationBail.locataire_id == compte.id,
        LocationBail.statut != StatutBail.termine,
    )
    return session.exec(bail).first() is not None


def _exiger_un_acheteur_possible(session: Session, vente: Vente, compte: Utilisateur) -> None:
    """Les refus de l'enregistrement (`vente_preparation`), pour un compte désigné après coup."""
    if compte_refuse(compte):
        raise HTTPException(
            409,
            "Ce compte ne peut pas être l'acheteur : il n'est pas ouvert, ou son profil n'est ni "
            "copropriétaire ni locataire",
        )
    if _deja_dans_la_vente(session, vente, compte):
        raise HTTPException(409, "Ce compte est déjà un vendeur ou un acheteur de cette vente")
    if _locataire_en_place(session, vente, compte):
        raise HTTPException(409, ACHETEUR_LOCATAIRE)


def _attendu(session: Session, vente: Vente, partie_id: int) -> VentePartie:
    return present_ou_404(
        next((p for p in acheteurs_sans_compte(session, vente.id) if p.id == partie_id), None),
        "Acheteur introuvable",
    )


def corriger_le_nom(
    session: Session,
    vente: Vente,
    partie_id: int,
    nom: Optional[str],
    prenom: Optional[str],
    acteur: Utilisateur,
) -> None:
    """Le droit de l'acheteur sans compte à faire corriger son nom, ou à le faire effacer (`nom`
    vide) : la vente reste, et plus personne n'est attendu. Ne committe pas."""
    partie = _attendu(session, vente, partie_id)
    partie.nom, partie.prenom = nom, prenom if nom else None
    session.add(partie)
    journaliser_securite(
        "acheteur_renomme",
        acteur_id=acteur.id,
        detail=f"vente {vente.id} {'corrigé' if nom else 'effacé'}",
    )


def confirmer_l_acheteur(
    session: Session, vente: Vente, partie_id: int, compte: Utilisateur, acteur: Utilisateur
) -> None:
    """Le conseil dit que ce compte est l'acheteur noté : société, homonymes, nom écrit autrement.

    Annulée, la vente n'a plus de nom à confirmer. Le compte passe par les mêmes refus qu'un acheteur choisi à l'enregistrement, et en reçoit
    les mêmes effets, que l'annulation rend. Ne committe pas.
    """
    partie = _attendu(session, vente, partie_id)
    _exiger_un_acheteur_possible(session, vente, compte)
    if compte.statut == StatutUtilisateur.locataire and _lots_encore_siens(session, vente.id):
        changer_de_profil(
            session, compte, StatutUtilisateur.copropriétaire_résident, vente.id, acteur.id
        )
    _donner_les_lots(session, partie, compte, acteur.id)
    session.flush()
    rejoindre_le_proprietaire(session)


__all__ = [
    "acheteurs_sans_compte",
    "confirmer_l_acheteur",
    "corriger_le_nom",
    "rattacher_acheteurs",
]
