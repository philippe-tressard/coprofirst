"""Le bailleur d'un lot loué : son SEUL copropriétaire inscrit, ou personne (#3778).

## Pourquoi

Le conseil syndical enregistre le locataire qui vient d'emménager — c'est lui qui
change le nom sur la platine Vigik ; le propriétaire ne le fait jamais. Souvent, ce
propriétaire n'a pas de compte : le bail se rattache alors au lot seul
(`LocationBail.bailleur_id` vide, arbitré le 20/12/2026), et le copropriétaire le
**reprend** le jour où il est rattaché à ce lot.

## La règle, écrite une fois

Le bailleur est le copropriétaire (lien actif de nature copropriétaire,
`TYPES_COPROPRIETAIRES`, compte ouvert) du lot — s'il est **seul**. Deux
copropriétaires inscrits (une indivision, un couple), et le bail reste sans bailleur :
on ne choisit pas qui reçoit les badges en retour. Un bail sans bailleur est un état
de repos valide ; ses badges, à la fin du bail, reviennent au lot sans porteur, comme
ceux d'un propriétaire sans compte (`rattachement_locataire.rendre_acces_declares`).

La reprise est un BALAYAGE, rejouable sans effet : elle passe à la validation d'un
compte (`auto_match_pour_utilisateur`) et à la résolution des imports, les gestes qui
rattachent un copropriétaire à ses lots (`apres_rattachement.suivre`).

L'inverse est `liberer_les_baux` : le lien d'un copropriétaire retiré, ses baux en cours sur ce
lot n'ont plus de bailleur. Chaque geste qui retire un lien l'appelle, une fois les liens refaits.
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session, select

from app.models.bailleur import NatureGeste
from app.models.core import LocationBail, StatutBail, TypeLien, UserLot, Utilisateur
from app.utils.historique_bail import SansBail, tracer
from app.utils.journal_securite import journaliser_securite
from app.utils.lots_rattaches import lien_compte_lot
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES
from app.utils.valeurs import valeur


def coproprietaires_des_lots(session: Session, lot_ids) -> dict[int, set[int]]:
    """Les copropriétaires inscrits et ouverts de ces lots, lus d'UNE requête.

    Aucun : le conseil décide des badges du bail (`appartenance.conseil_decide_des_acces`,
    #3934). Un seul : c'est le bailleur. Plusieurs : on ne choisit pas pour eux.
    """
    inscrits: dict[int, set[int]] = {lot_id: set() for lot_id in lot_ids}
    if not inscrits:
        return inscrits
    for ul, _compte in session.exec(
        select(UserLot, Utilisateur)
        .join(Utilisateur, Utilisateur.id == UserLot.user_id)
        .where(
            UserLot.lot_id.in_(list(inscrits)),  # type: ignore[attr-defined]
            UserLot.actif == True,  # noqa: E712
            Utilisateur.actif == True,  # noqa: E712
        )
    ).all():
        if valeur(ul.type_lien) in TYPES_COPROPRIETAIRES:
            inscrits[ul.lot_id].add(ul.user_id)
    return inscrits


def coproprietaires_inscrits(session: Session, lot_id: int) -> set[int]:
    """Les copropriétaires inscrits et ouverts de ce lot (`coproprietaires_des_lots`)."""
    return coproprietaires_des_lots(session, [lot_id])[lot_id]


def bailleur_du_lot(session: Session, lot_id: int) -> Optional[int]:
    """L'identifiant du SEUL copropriétaire inscrit et ouvert de ce lot, ou `None`."""
    ids = coproprietaires_inscrits(session, lot_id)
    return next(iter(ids)) if len(ids) == 1 else None


def lot_sans_bail(session: Session, lot_id: int, locataire_id: int) -> SansBail:
    """Ce lot, loué sans bail par ce compte, tel que l'historique l'écrit — la seule porte (#4485).

    Son bailleur est un repère, pas un choix : à plusieurs copropriétaires inscrits, l'un d'eux y
    est nommé et chacun lit le geste (`retour_lot.gestes_sans_bail`). Sans lui, aucun ne le lirait.
    """
    return SansBail(
        lot_id, min(coproprietaires_inscrits(session, lot_id), default=None), locataire_id
    )


def etranger_au_lot(session: Session, compte_id: int, lot_id: int | None) -> bool:
    """Le lot a ses copropriétaires inscrits, et ce compte n'en est pas, ni leur gestionnaire : le
    fichier d'où vient son nom parle d'un autre lot, ou d'avant. Sans inscrit, on ne sait pas."""
    if not lot_id or not coproprietaires_inscrits(session, lot_id) - {compte_id}:
        return False
    lien = lien_compte_lot(session, compte_id, lot_id)
    return not (lien and lien.actif) or valeur(lien.type_lien) == TypeLien.locataire.value


def adopter_baux_sans_bailleur(session: Session) -> int:
    """Chaque bail en cours sans bailleur reçoit le seul copropriétaire inscrit de son lot.

    Rend le nombre de baux repris. Ne committe pas.
    """
    repris = 0
    for bail in session.exec(
        select(LocationBail).where(
            LocationBail.bailleur_id.is_(None),  # type: ignore[union-attr]
            LocationBail.statut != StatutBail.termine,
        )
    ).all():
        bailleur = bailleur_du_lot(session, bail.lot_id)
        if bailleur is None:
            continue
        bail.bailleur_id = bailleur
        session.add(bail)
        tracer(session, bail, NatureGeste.bailleur_inscrit, bailleur)
        #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
        journaliser_securite("bail_repris", cible_id=bailleur, detail=f"bail {bail.id}")
        repris += 1
    return repris


def liberer_les_baux(
    session: Session, compte_id: int, lot_id: int, acteur_id: Optional[int] = None
) -> int:
    """Ce compte n'est plus copropriétaire de ce lot : ses baux en cours n'y ont plus de bailleur.

    Rien si un lien de copropriétaire lui reste : l'appelant défait et refait un lien quand son
    titre change. Rend le nombre de baux libérés ; `adopter_baux_sans_bailleur`, que l'appelant
    joue ensuite, les donne au seul copropriétaire inscrit. Ne committe pas.
    """
    session.flush()
    lien = lien_compte_lot(session, compte_id, lot_id)
    if lien and lien.actif and valeur(lien.type_lien) in TYPES_COPROPRIETAIRES:
        return 0
    baux = session.exec(
        select(LocationBail).where(
            LocationBail.lot_id == lot_id,
            LocationBail.bailleur_id == compte_id,
            LocationBail.statut != StatutBail.termine,
        )
    ).all()
    for bail in baux:
        tracer(session, bail, NatureGeste.bailleur_retire, acteur_id)
        bail.bailleur_id = None
        session.add(bail)
        #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
        journaliser_securite(
            "bail_sans_bailleur", acteur_id=acteur_id, cible_id=compte_id, detail=f"bail {bail.id}"
        )
    return len(baux)


__all__ = [
    "adopter_baux_sans_bailleur",
    "bailleur_du_lot",
    "coproprietaires_des_lots",
    "coproprietaires_inscrits",
    "liberer_les_baux",
    "lot_sans_bail",
]
