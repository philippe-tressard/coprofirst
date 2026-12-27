"""La personne qu'un aidant ou un mandataire dit aider : retrouvée à la validation de son compte.

Une seule personne porte ce nom : il en reçoit les lots et une délégation ACTIVE, et elle en est
prévenue avec de quoi y mettre fin — elle n'a rien demandé, le nom vient de lui. Plusieurs la
portent : personne n'est choisi, le conseil crée la délégation lui-même.
"""

from __future__ import annotations

from typing import Any

from fastapi import BackgroundTasks
from sqlmodel import Session, col, or_, select

from app.auth.passkeys_avis import contexte_passkey
from app.models.core import StatutUtilisateur, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.utils import horloge
from app.utils.cloche import sonner_systeme
from app.utils.comptes import est_compte_technique
from app.utils.lots_rattaches import lien_compte_lot, liens_actifs_de
from app.utils.noms import nom_affiche
from app.utils.porteurs_acces import acces_de
from app.utils.nom_valide import cle_de
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.types_acces import TELECOMMANDE, VIGIK

LIEN = "/delegations"


def _au_nom_de(session: Session, compte: Utilisateur) -> list[Utilisateur]:
    """Les comptes ouverts qui portent le nom et le prénom déclarés, sans le sien."""
    cherche = (_cle_de_nom(compte.nom_aide), _cle_de_nom(compte.prenom_aide))
    ouverts = session.exec(select(Utilisateur).where(col(Utilisateur.actif).is_(True))).all()
    return [
        c
        for c in ouverts
        if c.id != compte.id and not est_compte_technique(c) and cle_de(c) == cherche
    ]


def _copier_les_lots(session: Session, delegation: Delegation) -> int:
    """Les lots de la personne aidée, tenus de cette délégation : ils s'éteignent avec elle
    (`utils/lots_delegues`)."""
    copies = 0
    for lien in liens_actifs_de(session, delegation.mandant_id):
        if lien_compte_lot(session, delegation.aidant_id, lien.lot_id):
            continue
        session.add(
            UserLot(
                user_id=delegation.aidant_id,
                lot_id=lien.lot_id,
                type_lien=lien.type_lien,
                quote_part=lien.quote_part,
                delegation_id=delegation.id,
            )
        )
        copies += 1
    return copies


def _deleguer(
    session: Session, aide: Utilisateur, aidant: Utilisateur, acteur_id: int
) -> tuple[Delegation, bool]:
    """La délégation en cours entre eux, et si elle vient d'être créée."""
    existante = session.exec(
        select(Delegation).where(
            Delegation.mandant_id == aide.id,
            Delegation.aidant_id == aidant.id,
            col(Delegation.statut).in_([StatutDelegation.en_attente, StatutDelegation.active]),
            or_(col(Delegation.date_fin).is_(None), Delegation.date_fin >= horloge.aujourd_hui()),
        )
    ).first()
    if existante:
        return existante, False
    delegation = Delegation(
        mandant_id=aide.id,
        aidant_id=aidant.id,
        motif="Affectation automatique à l'activation du compte",
        cree_par_id=acteur_id,
        statut=StatutDelegation.active,
    )
    session.add(delegation)
    session.flush()
    return delegation, True


def rattacher_l_aide(
    session: Session, compte: Utilisateur, acteur_id: int, background_tasks: BackgroundTasks
) -> dict[str, Any] | None:
    """Ce qui a été fait pour la personne aidée, ou `None` si ce compte n'en déclare pas.
    `mandant_id` : la personne dont la délégation vient d'être créée, que l'appelant retire du
    résultat et journalise. Ne committe pas."""
    if (
        compte.statut not in (StatutUtilisateur.aidant, StatutUtilisateur.mandataire)
        or not _cle_de_nom(compte.nom_aide)
        or not _cle_de_nom(compte.prenom_aide)
    ):
        return None
    fait: dict[str, Any] = {
        "aide_trouve": False,
        "homonymes": False,
        "lots": 0,
        "tc": 0,
        "vigik": 0,
        "delegation": False,
    }
    trouves = _au_nom_de(session, compte)
    if len(trouves) != 1:
        return fait | {"homonymes": len(trouves) > 1}
    (aide,) = trouves
    delegation, nouvelle = _deleguer(session, aide, compte, acteur_id)
    lots = _copier_les_lots(session, delegation)
    #  🔴 Les badges ne se COPIENT plus (#1194) : chaque copie créait un second objet pour le
    #  même badge physique, que l'unicité du code refuse désormais. Rattaché aux lots de la
    #  personne aidée, l'aidant en porte les badges par la règle du lot — on les compte.
    session.flush()
    fait |= {
        "aide_trouve": True,
        "aide_nom": nom_affiche(aide.prenom, aide.nom),
        "lots": lots,
        "tc": len(acces_de(session, TELECOMMANDE, compte.id)),
        "vigik": len(acces_de(session, VIGIK, compte.id)),
        "delegation": nouvelle,
    }
    if nouvelle:
        fait["mandant_id"] = aide.id
        _prevenir(session, aide, compte, background_tasks)
    return fait


def _prevenir(
    session: Session, aide: Utilisateur, aidant: Utilisateur, background_tasks: BackgroundTasks
) -> None:
    """La cloche et le courriel, qu'aucune préférence ne coupe : quelqu'un lit à sa place."""
    from app.utils.email import send_email

    nom = nom_affiche(aidant.prenom, aidant.nom)
    sonner_systeme(
        session,
        "compte",
        destinataire_id=aide.id,
        type="system",
        titre="Une personne peut lire le site à votre place",
        corps=f"{nom} a indiqué vous aider, et le conseil syndical a validé son compte. "
        "Vous pouvez y mettre fin dans vos délégations.",
        lien=LIEN,
    )
    if not aide.email:
        return
    contexte = contexte_passkey(session, aide)
    contexte["aidant"] = {"affiche": nom}
    background_tasks.add_task(
        send_email, code="delegation_ouverte_avis", to=aide.email, context=contexte
    )


__all__ = ["rattacher_l_aide"]
