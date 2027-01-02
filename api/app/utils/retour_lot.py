"""Un locataire rend un lot à son bailleur ; le bailleur, prioritaire, le donne ou le retire (#4055).

## La demande (25/12/2026)

« Si ces lots n'ont pas été transmis au locataire (par exemple parking) alors permettre au
locataire de redonner ce lot au propriétaire bailleur. » Le fichier du syndic rattache
d'office un locataire à TOUT ce que possède son copropriétaire
(`rattachement_locataire.rattacher_d_office`) : l'appartement qu'il loue, et le parking que le
bailleur a pu garder.

## La règle, décidée par Philippe le 25/12/2026

- **Effet immédiat**, avec un motif et un commentaire facultatif, datés, lus des deux parties.
- Un lot se loue par un BAIL, ou par le seul LIEN `locataire`. Les deux se rendent du même
  geste : `lots_loues` les réunit.
- **Le seul logement ne se rend pas, ni le dernier lot** : le locataire mettrait fin à son bail
  d'habitation, et perdrait ses accès, d'un clic. Son départ reste au bailleur ou au conseil.
- **Le bailleur est prioritaire** : le lot qu'il réattribue après un retour ne se rend plus
  (`deja_rendus`) ; le locataire peut encore commenter. Un lot rendu ou retiré ne revient pas
  de lui-même : `rattachement_locataire.lots_proposes` l'écarte (`lots_ecartes`).
- **Averti** : chaque copropriétaire inscrit du lot, sinon le gestionnaire du site.

La fin d'un BAIL reste écrite une fois, `routers/bailleur/baux.terminer` ; ici, celle d'un lien.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Optional

from sqlmodel import Session, col, select

from app.models.bailleur import GesteBail, LocationBail, NatureGeste
from app.models.copropriete import Lot, NatureLot
from app.models.core import StatutBail, TypeLien, UserLot, Utilisateur
from app.utils.acces_bail import baux_en_cours_du_locataire, rendre_au_bailleur
from app.utils.bailleur_du_lot import coproprietaires_inscrits, lot_sans_bail
from app.utils.cloche import sonner_systeme
from app.utils.designation_lot import nature_du_lot
from app.utils.historique_bail import Parole, tracer
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.noms import nom_affiche
from app.utils.recuperer import precharger
from app.utils.types_acces import TYPES_ACCES
from app.utils.valeurs import valeur

DERNIER_LOT = (
    "C'est votre seul lot : pour votre départ, voyez avec votre propriétaire ou le conseil syndical"
)
SEUL_LOGEMENT = (
    "C'est votre seul logement : pour votre départ, voyez avec votre propriétaire ou le conseil "
    "syndical"
)
REATTRIBUE = (
    "Ce lot vous a été réattribué après que vous l'avez rendu : voyez avec votre propriétaire"
)

#: Où le bailleur, puis le conseil, lisent le motif : les Archives de leurs baux.
LIEN_BAILLEUR = "/mon-lot/location/archives"
LIEN_CONSEIL = "/espace-cs/baux/archives"

#: Ce qui rend ou retire un lot. Tout autre geste sans bail se lit à part (`gestes_sans_bail`).
RETOURS = (NatureGeste.rendu_par_locataire, NatureGeste.retire)


def lots_loues(session: Session, user_id: int) -> dict[int, Optional[LocationBail]]:
    """Ce que ce compte loue : chaque lot, et son bail en cours — `None` s'il n'y en a pas."""
    loues: dict[int, Optional[LocationBail]] = {
        lien.lot_id: None
        for lien in liens_actifs_de(session, user_id)
        if valeur(lien.type_lien) == TypeLien.locataire.value
    }
    return loues | {b.lot_id: b for b in baux_en_cours_du_locataire(session, user_id)}


def _lots_du_geste(session: Session, user_id: int, *natures: NatureGeste) -> set[int]:
    return set(
        session.exec(
            select(GesteBail.lot_id).where(
                GesteBail.locataire_id == user_id,
                GesteBail.geste.in_([n.value for n in natures]),  # type: ignore[attr-defined]
            )
        ).all()
    )


def deja_rendus(session: Session, user_id: int) -> set[int]:
    """Les lots que ce compte a déjà rendus : s'il les loue encore, on les lui a redonnés."""
    return _lots_du_geste(session, user_id, NatureGeste.rendu_par_locataire)


def lots_ecartes(session: Session, user_id: int) -> set[int]:
    """Rendus par ce locataire ou retirés par le bailleur : rien ne les lui redonne d'office."""
    return _lots_du_geste(session, user_id, *RETOURS)


def refus_de_rendre(
    lot_id: int, loues: Collection[int], rendus: set[int], logements: set[int]
) -> Optional[str]:
    """PURE. Pourquoi ce lot loué ne se rend pas — `None` s'il se rend."""
    if lot_id in rendus:
        return REATTRIBUE
    if logements == {lot_id}:
        return SEUL_LOGEMENT
    if len(loues) < 2:
        return DERNIER_LOT
    return None


def retours_possibles(
    session: Session, user_id: int
) -> dict[int, tuple[Optional[LocationBail], Optional[str]]]:
    """Chaque lot que ce compte loue : son bail en cours, et pourquoi il ne se rend pas.

    L'écran qui l'offre et la porte qui le refuse (`auth/appartenance.exiger_lot_a_rendre`)
    lisent cette seule réponse."""
    loues, rendus = lots_loues(session, user_id), deja_rendus(session, user_id)
    logements = {
        lot.id
        for lot in precharger(session, Lot, set(loues))
        if nature_du_lot(lot) == NatureLot.logement
    }
    return {
        lot_id: (bail, refus_de_rendre(lot_id, loues, rendus, logements))
        for lot_id, bail in sorted(loues.items())
    }


def locataires_sans_bail(session: Session, lot_ids: list[int]) -> list[tuple[int, Utilisateur]]:
    """Les comptes rattachés à ces lots comme locataires, sans bail en cours à leur nom."""
    if not lot_ids:
        return []
    sous_bail = set(
        session.exec(
            select(LocationBail.lot_id, LocationBail.locataire_id).where(
                LocationBail.lot_id.in_(lot_ids),  # type: ignore[attr-defined]
                LocationBail.statut != StatutBail.termine,
            )
        ).all()
    )
    return [
        (lien.lot_id, compte)
        for lien, compte in session.exec(
            select(UserLot, Utilisateur)
            .join(Utilisateur, Utilisateur.id == UserLot.user_id)
            .where(
                UserLot.lot_id.in_(lot_ids),  # type: ignore[attr-defined]
                UserLot.type_lien == TypeLien.locataire,
                UserLot.actif == True,  # noqa: E712
            )
            .order_by(UserLot.lot_id, Utilisateur.id)
        ).all()
        if (lien.lot_id, compte.id) not in sous_bail
    ]


def defaire_le_lien(
    session: Session,
    locataire_id: int,
    lot_id: int,
    geste: NatureGeste,
    acteur_id: int,
    parole: Parole,
) -> None:
    """Le lot loué sans bail n'est plus à ce locataire : ses badges reviennent, le geste se trace.

    Un badge de CE lot qu'un autre de ses baux lui a remis (la télécommande, avec le logement)
    revient aussi : il suit le lot (#3968). Ne committe pas.
    """
    from app.utils.rattachement_locataire import delier_locataire, rendre_acces_declares

    for bail in baux_en_cours_du_locataire(session, locataire_id):
        for t in TYPES_ACCES.values():
            du_lot = session.exec(
                select(t.modele.id).where(t.modele.bail_id == bail.id, t.modele.lot_id == lot_id)
            ).all()
            if du_lot:
                rendre_au_bailleur(session, bail, {t.cle: list(du_lot)}, acteur_id)
    rendre_acces_declares(session, locataire_id, lot_id)
    delier_locataire(session, locataire_id, lot_id)
    concerne = lot_sans_bail(session, lot_id, locataire_id)
    tracer(session, concerne, geste, acteur_id, parole=parole)


def avertir_du_retour(session: Session, lot: Lot, locataire: Utilisateur) -> None:
    """La cloche de chaque copropriétaire inscrit du lot, sinon du gestionnaire du site."""
    from app.utils.rattachement_bailleur import prevenir_gestionnaire

    qui = nom_affiche(locataire.prenom, locataire.nom)
    titre = "Un locataire a rendu un lot"
    inscrits = coproprietaires_inscrits(session, lot.id)
    for proprietaire_id in sorted(inscrits):
        sonner_systeme(
            session,
            "lot_rendu",
            destinataire_id=proprietaire_id,
            type="system",
            titre=titre,
            corps=f"{qui} vous a rendu le lot {lot.numero}, badges compris. "
            "Le motif est dans l'historique.",
            lien=LIEN_BAILLEUR,
        )
    if not inscrits:
        prevenir_gestionnaire(
            session,
            titre,
            f"{qui} a rendu le lot {lot.numero}, badges compris ; son propriétaire n'a pas de "
            "compte. Le motif est dans l'historique.",
            lien=LIEN_CONSEIL,
        )


def gestes_sans_bail(
    session: Session,
    *,
    lot_ids: Optional[list[int]] = None,
    lecteur_id: Optional[int] = None,
    locataire_id: Optional[int] = None,
    retours: bool = True,
) -> list[GesteBail]:
    """Ce qui s'est fait sur des lots loués sans bail, le plus récent d'abord.

    `retours` : les lots rendus ou retirés ; faux, TOUT le reste — ce que le conseil y a décidé
    (`utils/second_locataire`, #4485) et toute nature à venir : aucune ligne n'est sans lecteur.

    Sans filtre, tout (le conseil). `lot_ids` : ceux d'un copropriétaire, et seulement les
    gestes faits quand lui, ou un copropriétaire ACTUEL du même lot, en était le bailleur —
    l'acheteur d'un lot ne lit pas ce qui s'est passé chez son vendeur. `lecteur_id` : ce
    copropriétaire, qui ne lit rien d'avant la vente par laquelle il est entré
    (`ventes.lu_depuis`, #4129).
    """
    rend = col(GesteBail.geste).in_([n.value for n in RETOURS])
    q = select(GesteBail).where(
        GesteBail.bail_id.is_(None),  # type: ignore[union-attr]
        rend if retours else ~rend,
    )
    if lot_ids is not None:
        q = q.where(GesteBail.lot_id.in_(lot_ids))  # type: ignore[attr-defined]
    if locataire_id is not None:
        q = q.where(GesteBail.locataire_id == locataire_id)
    lus = session.exec(q.order_by(GesteBail.le.desc(), GesteBail.id.desc())).all()  # type: ignore[union-attr,attr-defined]
    if lot_ids is None:
        return list(lus)
    from app.utils.bailleur_du_lot import coproprietaires_des_lots
    from app.utils.ventes import lu_depuis

    inscrits = coproprietaires_des_lots(session, {g.lot_id for g in lus})
    bornes = {i: lu_depuis(session, lecteur_id, i) for i in inscrits}

    def lit(g: GesteBail) -> bool:
        rien_avant, siens_avant = bornes[g.lot_id]
        if g.bailleur_id not in inscrits[g.lot_id] or (rien_avant and g.le < rien_avant):
            return False
        return siens_avant is None or g.le >= siens_avant or g.bailleur_id == lecteur_id

    return [g for g in lus if lit(g)]


__all__ = [
    "avertir_du_retour",
    "defaire_le_lien",
    "deja_rendus",
    "gestes_sans_bail",
    "locataires_sans_bail",
    "lots_ecartes",
    "lots_loues",
    "refus_de_rendre",
]
