"""Un badge passe d'une main à l'autre autour d'un BAIL — le parc, la fin, le remplacement (#3958).

## La demande (23/12/2026)

> « En main : c'est un locataire, inscrit ou pas. Les locataires non inscrits n'apparaissent
>   pas, faire figurer ceux de Baux. Quand un locataire est renouvelé, faire les mises à jour. »

- **Le parc** (« Badges & TC » de l'Espace CS) consigne le locataire du bail du lot, qu'il ait un
  compte ou non : le badge porte le BAIL (`bail_id`), qui sait son nom. Décidé le même jour :
  sur tout lot, copropriétaire inscrit ou non — l'écran Baux garde, lui, l'arbitrage n° 98.
- **La fin du bail** rend aussi les badges « chez le locataire » du lot qu'aucun bail n'a
  remis (l'import, la déclaration) : ils restaient au nom du locataire parti.
- **Le badge d'un lot suit le bail de CE lot** (#3968), quel que soit le bail par lequel la
  personne l'a reçu : la télécommande du parking, remise avec le logement, part avec le parking
  et reste si seul le logement est quitté.
- **Une ligne d'import** corrigée ou rattachée suit la même règle : `suivre_la_main` (#4169).
- **Le remplacement** (le conseil saisit un arrivant sur un lot loué) passe au nouveau les
  badges que l'ancien avait en main. Un badge perdu ne suit pas.

Ce module décide QUI et QUAND ; l'écriture et sa trace restent à `utils/acces_bail`
(`remettre`, `rendre_au_bailleur`) : chaque retour et chaque remise garde son auteur.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import Lot
from app.models.core import StatutAcces, Utilisateur
from app.utils.acces_bail import hors_bail_du_lot, remettre, rendre_au_bailleur
from app.utils.acces_gestes import noter_modifie
from app.utils.baux_en_cours import clause_en_place, en_attente
from app.utils.locataire_du_bail import meme_locataire, saisis_au_nom_de
from app.utils.lots_rattaches import est_au_lot, loue_le_lot
from app.utils.recuperer import ou_404
from app.utils.types_acces import TYPES_ACCES, TypeAcces
from app.utils.valeurs import valeur


def motif_non_transferable(
    cle: str, o, bail, nature_bail: str, nature_lot: Optional[str]
) -> Optional[str]:
    """Pourquoi ce badge ne peut pas partir avec ce bail — `None` s'il le peut.

    `nature_lot` : celle du lot du badge, vide sans lot. 🔴 Écrite DEUX fois jusqu'au
    23/09/2026 (#1194) — la liste et le transfert —, et elles divergeaient ; le parc la lit
    aussi depuis #3958.
    """
    if o.statut != StatutAcces.actif:
        return "Accès inactif"
    #  « Chez le locataire » SANS bail, sur le lot de ce bail : remis avant que le bail
    #  existe (l'import, la déclaration du locataire). Il se remet et se reprend ici (#3955).
    if o.chez_locataire and o.bail_id != bail.id and not hors_bail_du_lot(o, bail):
        return "Déjà affecté à un autre bail"
    if cle == "vigik":
        if nature_bail != "appartement":
            return "Vigik non autorisé pour un bail parking/cave"
        if nature_lot is not None and nature_lot != "appartement":
            return "Vigik uniquement issu d'un lot appartement"
    return None


def exiger_transferable(cle: str, o, bail, nature_bail: str, nature_lot: Optional[str]) -> None:
    """400 si ce badge ne peut pas partir avec ce bail, avec sa raison."""
    motif = motif_non_transferable(cle, o, bail, nature_bail, nature_lot)
    if motif:
        raise HTTPException(400, motif)


def exiger_bail_ouvert(session: Session, bail: LocationBail) -> None:
    """On ne remet rien au locataire d'un bail terminé, ni à celui qui n'est pas entré — 400."""
    if bail.statut == StatutBail.termine:
        raise HTTPException(400, "Bail terminé — impossible de transférer des accès")
    if en_attente(session, bail):
        raise HTTPException(400, "Ce locataire attend le départ du précédent : pas encore d'accès")


# ── Le parc : le conseil consigne qui a l'objet en main ─────────────────────


def exiger_locataire_seul(
    bail_id: Optional[int], porteur_id: Optional[int], prestataire_id: Optional[int], personne
) -> None:
    """Une saisie qui met le badge en main du locataire ET de quelqu'un d'autre — 422."""
    if bail_id and (porteur_id or prestataire_id or personne):
        raise HTTPException(422, "Le locataire du bail a le badge en main : personne d'autre")


def reprendre_au_locataire(
    session: Session, type_acces: TypeAcces, objet, bail_id: Optional[int], acteur: Utilisateur
) -> None:
    """Le badge quitte le locataire qui l'a, si la saisie en désigne un autre ou personne (`0`).

    `None` ne change rien. À appeler AVANT le report des autres champs, qui disent ensuite
    en quelles mains il passe. Ne committe pas.
    """
    if bail_id is None or (objet.bail_id and objet.bail_id == bail_id):
        return
    if objet.bail_id:
        bail = ou_404(session, LocationBail, objet.bail_id, "Bail")
        rendre_au_bailleur(session, bail, {type_acces.cle: [objet.id]}, acteur.id)
    elif objet.chez_locataire and not bail_id:
        objet.chez_locataire = False
        objet.user_id = None


def _deja_chez_lui(objet, bail: LocationBail) -> bool:
    """Le locataire de ce bail a DÉJÀ ce badge de son lot, remis avant que le bail existe ?

    L'import et la déclaration le posent sans bail, à son nom ou à celui de personne.
    """
    if objet.bail_id is not None or objet.lot_id != bail.lot_id:
        return False
    if objet.user_id is None:
        return bool(objet.chez_locataire)
    return objet.user_id == bail.locataire_id


def confier_au_locataire(
    session: Session, type_acces: TypeAcces, objet, bail_id: Optional[int], acteur: Utilisateur
) -> Optional[LocationBail]:
    """Le locataire de ce bail a le badge en main, inscrit ou non. Rend son bail, ou `None`.

    À appeler APRÈS le lot et le statut, que les gardes lisent. Ne committe pas.
    """
    if not bail_id or objet.bail_id == bail_id:
        return None
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    exiger_bail_ouvert(session, bail)
    if objet.lot_id != bail.lot_id:
        raise HTTPException(422, "Ce locataire n'est pas celui du lot du badge")
    if _deja_chez_lui(objet, bail):
        #  Rien ne change de main : le bail l'adopte (`acces_bail.adopter_declares`), sans
        #  remise à tracer ni refus — corriger son statut reste possible, badge perdu compris.
        objet.chez_locataire, objet.bail_id = True, bail.id
        objet.user_id = bail.locataire_id
        session.add(objet)
        return bail
    nature = valeur(ou_404(session, Lot, bail.lot_id, "Lot").type)
    exiger_transferable(type_acces.cle, objet, bail, nature, nature)
    remettre(session, type_acces.cle, objet, bail, acteur.id)
    session.add(objet)
    return bail


# ── La fin d'un bail, et son remplacement ───────────────────────────────────


def rendre_a_la_fin(
    session: Session, bail: LocationBail, acteur_id: Optional[int]
) -> list[tuple[str, object]]:
    """Le locataire part : TOUS les badges qu'il avait reviennent, ceux d'avant le bail compris.

    Un badge « chez le locataire » sans bail est le sien s'il est à son nom, ou à celui de
    personne. Au nom d'un AUTRE compte (le conjoint, un parent), on n'y touche pas.
    Celui qu'il tient d'un autre de SES baux (la télécommande du parking, remise avec le
    logement) revient aussi, au nom de `acteur_id` : ce bail-là continue, son historique doit
    dire qui l'a repris (#3968). Le bail d'une AUTRE personne garde ce qu'il a confié.
    Un bail DÉJÀ terminé ne reprend rien, un bail en attente (#4132) non plus : ce badge est
    au locataire en place. Ne committe pas.
    """
    if bail.statut == StatutBail.termine or en_attente(session, bail):
        return rendre_au_bailleur(session, bail)
    rendus = []
    for t in TYPES_ACCES.values():
        for o in session.exec(
            select(t.modele).where(
                t.modele.lot_id == bail.lot_id,
                t.modele.chez_locataire == True,  # noqa: E712
                t.modele.bail_id.is_distinct_from(bail.id),  # type: ignore[union-attr]
            )
        ).all():
            if hors_bail_du_lot(o, bail):
                if o.user_id in (None, bail.locataire_id):
                    o.bail_id = bail.id
                    session.add(o)
                continue
            autre = ou_404(session, LocationBail, o.bail_id, "Bail")
            if meme_locataire(session, autre, bail):
                rendus += rendre_au_bailleur(session, autre, {t.cle: [o.id]}, acteur_id)
    session.flush()
    return rendus + rendre_au_bailleur(session, bail)


def _son_bail_sur(
    session: Session, bail: LocationBail, lot_id: Optional[int]
) -> Optional[LocationBail]:
    """Le bail en place sur ce lot, s'il est au locataire de `bail`."""
    en_place = select(LocationBail).where(LocationBail.lot_id == lot_id, clause_en_place())
    return next((b for b in session.exec(en_place).all() if meme_locataire(session, bail, b)), None)


def laisser_a_son_autre_bail(
    session: Session,
    rendus: list[tuple[str, object]],
    ancien: LocationBail,
    acteur: Optional[Utilisateur],
) -> None:
    """Le badge d'un AUTRE lot, remis par ce bail, reste à l'ancien locataire s'il loue encore ce lot.

    La télécommande d'un parking loué à part, remise avec le logement : elle passe à son bail
    du parking. S'il ne loue pas ce lot, elle est revenue au bailleur. Ne committe pas.
    """
    for cle, objet in rendus:
        if objet.statut == StatutAcces.perdu or objet.lot_id in (None, ancien.lot_id):
            continue
        bail = _son_bail_sur(session, ancien, objet.lot_id)
        if bail:
            remettre(session, cle, objet, bail, acteur.id if acteur else None)
            noter_modifie(objet, acteur)
            session.add(objet)


def passer_au_suivant(
    session: Session,
    rendus: list[tuple[str, object]],
    bail: LocationBail,
    acteur: Optional[Utilisateur],
) -> None:
    """Les badges que l'ancien locataire avait en main passent au nouveau (décidé le 23/12/2026).

    Un badge perdu n'est chez personne : il ne suit pas. Celui que `laisser_a_son_autre_bail`
    vient de laisser à son locataire non plus. L'appelant ne donne que les badges qui doivent
    suivre ce bail : ceux de son lot, ou tous si c'est la même personne. Ne committe pas.
    """
    for cle, objet in rendus:
        if objet.statut == StatutAcces.perdu or objet.chez_locataire:
            continue
        remettre(session, cle, objet, bail, acteur.id if acteur else None)
        noter_modifie(objet, acteur)
        session.add(objet)


# ── Une ligne d'import corrigée ou rattachée (#4169) ─────────────────────────


def suivre_la_main(
    session: Session,
    cle: str,
    objet,
    imp,
    locataire_id: Optional[int],
    acteur_id: Optional[int],
) -> bool:
    """La ligne `imp` met ce badge à son lot, en main de ce locataire (vide : on ignore qui) si
    elle le dit « chez le locataire ». Le bail qui l'avait remis le compte-t-il encore ?

    - Un autre l'a, ou le propriétaire : il est rendu — et la réponse est `True`.
    - Son locataire le garde, au même lot ou à celui du bail : rien ne bouge.
    - Son locataire le garde à un AUTRE lot : c'est son bail de ce lot-là qui le compte, ou, s'il y
      est sans bail, sa seule déclaration. S'il n'y est pas (la télécommande d'un parking, remise
      avec le logement), le bail le compte toujours — sans compte, on ne sait pas s'il y est :
      le badge est rendu, et la ligne dit seule où il est.

    L'appelant écrit ensuite le lot et la main. Ne committe pas.
    """
    bail = session.get(LocationBail, objet.bail_id) if objet.bail_id else None
    if bail is None:
        return False
    le_garde = imp.chez_locataire and _est_son_locataire(session, bail, locataire_id)
    if le_garde and imp.lot_id in (None, objet.lot_id, bail.lot_id):
        return False
    suivant = _son_bail_sur(session, bail, imp.lot_id) if le_garde else None
    if le_garde and locataire_id and not suivant:
        if not est_au_lot(session, locataire_id, imp.lot_id):
            return False
    rendre_au_bailleur(session, bail, {cle: [objet.id]}, acteur_id)
    if suivant:
        remettre(session, cle, objet, suivant, acteur_id)
    return not le_garde


def garde_sa_main(session: Session, objet, imp) -> bool:
    """Ce badge, déjà au lot de la ligne, est chez un locataire en place : la ligne `imp`, qui dit
    ce que savait le fichier, ne le lui reprend pas (#4176).

    En place : il loue ce lot, ou un bail le lui a remis. Le fichier peut seulement dire QUI est
    celui dont on ne sait que la remise, ou que le bail ne connaît que de nom.
    """
    if not (objet.chez_locataire and objet.lot_id and objet.lot_id == imp.lot_id):
        return False
    nomme = imp.user_locataire_id if imp.chez_locataire else None
    if objet.bail_id:
        bail = ou_404(session, LocationBail, objet.bail_id, "Bail")
        return bool(objet.user_id or not nomme) or not _est_son_locataire(session, bail, nomme)
    if objet.user_id:
        return loue_le_lot(session, objet.user_id, objet.lot_id)
    return not nomme


def suit_au_lot(session: Session, objet, lot_id: Optional[int]) -> bool:
    """On ne corrige que le lot de ce badge « chez le locataire » : l'est-il encore à ce lot-là ?

    Oui si celui qui l'a y est — son compte, ou le nom que porte son bail. Sans compte ni bail, le
    fichier parlait du locataire du bon lot : c'est celui-là.
    """
    if not lot_id:
        return False
    if objet.user_id:
        return est_au_lot(session, objet.user_id, lot_id)
    bail = session.get(LocationBail, objet.bail_id) if objet.bail_id else None
    return bail is None or _son_bail_sur(session, bail, lot_id) is not None


def _est_son_locataire(session: Session, bail: LocationBail, compte_id: Optional[int]) -> bool:
    """Ce compte est-il le locataire de ce bail — ou répond-il au nom qu'on y a saisi ?"""
    if bail.locataire_id or not compte_id:
        return compte_id == bail.locataire_id
    return bool(saisis_au_nom_de(session.get(Utilisateur, compte_id), [bail]))


__all__ = [
    "confier_au_locataire",
    "exiger_bail_ouvert",
    "exiger_locataire_seul",
    "exiger_transferable",
    "garde_sa_main",
    "laisser_a_son_autre_bail",
    "motif_non_transferable",
    "passer_au_suivant",
    "rendre_a_la_fin",
    "reprendre_au_locataire",
    "suit_au_lot",
    "suivre_la_main",
]
